"""
CBC parameter extraction API endpoint.
Extracts CBC parameters from medical diagnostic report images or PDFs using AI.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, status
from pydantic import BaseModel
from typing import Optional, Dict, List
import base64
from pathlib import Path
import json
import io
import logging

logger = logging.getLogger(__name__)

from app.services.aws_bedrock import bedrock_service

router = APIRouter(prefix="/cbc", tags=["CBC"])

class ParameterData(BaseModel):
    value: Optional[float | str] = None
    unit: Optional[str] = ""
    reference_range: Optional[str] = None
    flag: Optional[str] = None

class CBCExtractionResponse(BaseModel):
    success: bool
    data: Dict[str, ParameterData]

@router.post("/extract", response_model=CBCExtractionResponse)
async def extract_cbc(
    file: UploadFile = File(...)
):
    """
    Extract structured CBC parameters from report image/PDF.
    
    Supports: JPG, JPEG, PNG, WEBP, PDF
    """
    try:
        # Validate file type
        allowed_types = [
            "image/jpeg", 
            "image/jpg", 
            "image/png", 
            "image/webp", 
            "application/pdf", 
            "application/octet-stream",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Supported: JPG, PNG, WEBP, PDF, DOCX. Got: {file.content_type}"
            )
        
        # Read file
        file_content = await file.read()
        
        # Determine MIME type (with fallback to file extension)
        mime_type = file.content_type
        if mime_type == "application/octet-stream" or not mime_type:
            # Fallback to file extension
            file_ext = Path(file.filename).suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".webp": "image/webp",
                ".pdf": "application/pdf",
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            }
            mime_type = mime_map.get(file_ext, "image/jpeg")
        elif mime_type == "image/jpg":
            mime_type = "image/jpeg"
            
        all_extracted_data = {}
        
        # 1. Handle DOCX (Text-based)
        if mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            try:
                import docx
                doc = docx.Document(io.BytesIO(file_content))
                full_text = []
                
                # Extract from paragraphs
                for para in doc.paragraphs:
                    if para.text.strip():
                        full_text.append(para.text)
                
                # Extract from tables
                for table in doc.tables:
                    for row in table.rows:
                        row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_text:
                            full_text.append(" | ".join(row_text))
                
                document_text = "\n".join(full_text)
                logger.info(f"Extracted DOCX text length: {len(document_text)}")
                logger.debug(f"Extracted DOCX content start: {document_text[:200]}")
                
                if not document_text.strip():
                    raise ValueError("No text could be extracted from the DOCX file.")
                
                # Extraction prompt for text
                ocr_prompt = get_cbc_prompt()
                
                # Call Claude Chat Completion for text
                messages = [{"role": "user", "content": f"Extract CBC data from this text:\n\n{document_text}\n\n{ocr_prompt}"}]
                ai_response = bedrock_service.chat_completion(messages=messages, temperature=0.0)
                logger.debug(f"Bedrock DOCX response: {ai_response}")
                
                # Parse JSON response
                if isinstance(ai_response, dict) and "content" in ai_response:
                    text_result = ai_response["content"][0]["text"]
                    # Extract JSON block
                    import re
                    json_match = re.search(r'(\{[\s\S]*\})', text_result)
                    if json_match:
                        all_extracted_data = json.loads(json_match.group(1))
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to process DOCX: {str(e)}")

        # 2. Handle PDF (Vision-based for better accuracy with tables)
        elif mime_type == "application/pdf":
            try:
                import pypdfium2 as pdfium
                from PIL import Image
                
                pdf = pdfium.PdfDocument(file_content)
                for i in range(len(pdf)):
                    page = pdf[i]
                    bitmap = page.render(scale=2.0)
                    img = bitmap.to_pil()
                    
                    # Convert to base64
                    buffered = io.BytesIO()
                    img.save(buffered, format="JPEG")
                    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
                    
                    # Call Claude Vision
                    result = bedrock_service.analyze_image(
                        image_base64=img_str,
                        prompt=get_cbc_prompt(),
                        mime_type="image/jpeg"
                    )
                    
                    try:
                        page_data = json.loads(result)
                        if isinstance(page_data, dict):
                            all_extracted_data.update(page_data)
                    except json.JSONDecodeError:
                        pass
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")

        # 3. Handle Images (Vision-based)
        else:
            img_b64 = base64.b64encode(file_content).decode('utf-8')
            result = bedrock_service.analyze_image(
                image_base64=img_b64,
                prompt=get_cbc_prompt(),
                mime_type=mime_type
            )
            try:
                all_extracted_data = json.loads(result)
            except json.JSONDecodeError:
                pass
                
        if not all_extracted_data:
            raise HTTPException(
                status_code=500,
                detail="AI extraction failed or no CBC parameters were found in the uploaded document."
            )
            
        return CBCExtractionResponse(
            success=True,
            data=all_extracted_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error extracting CBC data: {str(e)}"
        )

def get_cbc_prompt():
    return """Extract ONLY the following Complete Blood Count (CBC) parameters from this medical report.
Normalize parameter names to those listed below regardless of how they are written in the report. 
Handle common synonyms and abbreviations:
- "Hb", "HGB", "Hemoglobin Level" -> "Hemoglobin"
- "TLC", "Total Leukocyte Count", "WBC" -> "WBC Count"
- "Segmenters", "Polymorphs", "Neut", "Stabs" -> "Neutrophils (%)"
- "Lymphs", "LYM" -> "Lymphocytes (%)"
- "Mono", "MON" -> "Monocytes (%)"
- "Eos", "EOS" -> "Eosinophils (%)"
- "Baso", "BAS" -> "Basophils (%)"
- "PCV", "HCT", "Hematocrit", "Packed Cell Volume" -> "Hematocrit / PCV"
- "TRBC", "RBC", "Red Cell Count" -> "RBC Count"
- "PLT", "Platelets", "Total Platelets" -> "Platelet Count"

Do not hallucinate values. If a value is unreadable due to image noise or blur in a camera photo, omit that specific field or the entire parameter. 
Ensure you handle camera-captured photos which may have slight perspective distortion or shadows.

Strict Parameter Names to Extract:
- Hemoglobin
- RBC Count
- Hematocrit / PCV
- MCV
- MCH
- MCHC
- RDW
- WBC Count
- Neutrophils (%)
- Lymphocytes (%)
- Monocytes (%)
- Eosinophils (%)
- Basophils (%)
- Absolute Neutrophil Count
- Absolute Lymphocyte Count
- Absolute Monocyte Count
- Absolute Eosinophil Count
- Absolute Basophil Count
- Platelet Count
- MPV
- PDW
- PCT

Return the extraction as a structured JSON object where keys are the explicit parameter names above, and the value is an object containing:
- value: The numeric or text value.
- unit: The unit of measurement (if present, else "").
- reference_range: The reference normal range (if present).
- flag: High, Low, etc. (if explicitly marked or obviously out of range).

Return ONLY the JSON object, absolutely no explanatory text.
Example Format:
{
  "Hemoglobin": {
    "value": 12.0,
    "unit": "g/dL",
    "reference_range": "13.0 - 17.0",
    "flag": "Low"
  }
}"""
