# Medical Application API Documentation

This backend is built on **FastAPI** providing RESTful interfaces for frontend developers. It implements AI-driven processing of health parameters, data management patterns, and interactive capabilities for users (`patients`) and providers (`doctors`). Base URL prefix depends on your environment, generally `http://localhost:8000/api/v1`.

## Core Domains

### 👩‍⚕️ Doctor Subsystem
_Manages doctor schedules, interactions with patients._

#### 1. List Doctor's Patients
- **Endpoint**: `/doctors/{doctor_uuid}/patients`
- **Method**: `GET`
- **Description**: Retrieves a list of patients who have interactions associated with a specific `doctor_uuid`.
- **Response**: `DoctorPatientsResponse`
    - Returns a JSON collection of `PatientResponse` summarizing individual details of managed users.


### 🤒 Patient Subsystem
_Handles patient profile, tracking, score assessments, and progression metrics._

#### 1. Get Health Score
- **Endpoint**: `/patients/{patient_uuid}/health-score`
- **Method**: `GET`
- **Description**: Retrieve the most recent computed overall health score, along with its component metrics, timestamp (`calculated_at`), and `trend` progression.
- **Response**: `HealthScoreResponse`
    - Contains `overall_score`, `trend`, `component_scores`, `version`, `calculated_at`.

#### 2. Get Risk Assessment
- **Endpoint**: `/patients/{patient_uuid}/risk-assessment`
- **Method**: `GET`
- **Description**: Returns the latest categorical analysis concerning calculated risks tied to a user. Includes urgency tagging.
- **Response**: `RiskAssessmentResponse`
    - Contains numerical metrics, categorization limits, `overall_risk`, `urgency` tier, and `recommendations` map.

### 🔬 Optical & Medical Assessments
_Endpoints geared towards ingesting, parsing or computing details originating from unstructured medical documentation._

#### 1. Complete Blood Count (CBC) Extraction
- **Endpoint**: `/cbc/extract`
- **Method**: `POST`
- **Payload**: `multipart/form-data` -> `file: UploadFile`
- **Description**: Extracts structured Complete Blood Count parameters from report images (PNG, WEBP, JPG) or documents (PDF, DOCX).
- **Accepted MIME Types**: `image/jpeg`, `image/png`, `application/pdf`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document` (*DOCX*).
- **Response**: `CBCExtractionResponse`
    - Expect an object formatted containing keys for parameters like `Hemoglobin`, `WBC Count`, mapping to a structure holding `value`, `unit`, `reference_range`, and `flag` items.
    
#### 2. Doctor Credential OCR
- **Endpoint**: `/ocr/doctor-credentials`
- **Method**: `POST`
- **Payload**: `multipart/form-data` -> `file: UploadFile`
- **Description**: Scans provided visual artifacts asserting provider credentialing to automate application/verification extraction.
- **Response**: `DoctorCredentialOCR` (Implementation specific)


### 🎀 Specific Diagnosis Support (Breast Cancer AI)

#### 1. Create Assessment
- **Endpoint**: `/breast-cancer/assess`
- **Method**: `POST`
- **Description**: Initiates a predictive or observational calculation for breast cancer risk models based on provided patient parameters/factors.
- **Response**: `BreastCancerAssessmentResponse`

#### 2. Retrieve Specific Assessment
- **Endpoint**: `/breast-cancer/assess/{patient_uuid}`
- **Method**: `GET`
- **Description**: Obtains any preceding Breast Cancer Risk models available for the denoted user context.
- **Response**: `BreastCancerAssessmentResponse`

### 💬 Document Chat & AI Interaction
_Provides end-to-end interface for querying uploaded medical documents or consulting the local LLM agent._

#### 1. Patient Interaction (Direct AI Agent)
- **Endpoint**: `/chat/patient/{patient_uuid}`
- **Method**: `POST`
- **Description**: Interact natively with the Patient's conversational AI assistant to discuss their medical records inside the system.
- **Response**: `PatientChatResponse`

#### 2. Upload Document (Patient Context)
- **Endpoint**: `/chat/patient/{patient_uuid}/upload`
- **Method**: `POST`
- **Payload**: `multipart/form-data` -> `file: UploadFile`
- **Description**: Upload structured or unstructured reports connected securely to the specified `patient_uuid`, initiating background tracking and semantic RAG indexing. 
- **Response**: `DocumentUploadResponse`

#### 3. View Patient Interaction History
- **Endpoint**: `/chat/patient/{patient_uuid}/history`
- **Method**: `GET`
- **Description**: Renders array of historical conversation sequences mapped to the patient assistant logic.
- **Response**: `ConversationHistoryResponse`

#### 4. View Patient Attached Documents
- **Endpoint**: `/chat/patient/{patient_uuid}/documents`
- **Method**: `GET`
- **Description**: Retrieve list of indexed medical records belonging to the patient usable in queries.
- **Response**: `DocumentListResponse`

#### 5. Track Document Indexing Status
- **Endpoint**: `/chat/documents/{document_id}/status`
- **Method**: `GET`
- **Description**: If a document was recently uploaded, UI should poll this endpoint to determine when extraction and RAG indexing terminates (whether failed or successful). 
- **Response**: `DocumentStatusResponse`

#### 6. Doctor Chat Access (Overall assistant)
- **Endpoint**: `/chat/doctor/{doctor_uuid}`
- **Method**: `POST`
- **Description**: Native conversational node available for practitioners providing more sophisticated domain consultation.
- **Response**: `DoctorChatResponse`

#### 7. Doctor Chat Access (Patient scoped)
- **Endpoint**: `/chat/doctor/{doctor_uuid}/patient/{patient_uuid}`
- **Method**: `POST`
- **Description**: Equivalent to standard practitioner chat, however enforces specific bounds utilizing the context parameters defined strictly internally by `patient_uuid`.
- **Response**: `DoctorChatResponse`

#### 8. Doctor File Upload
- **Endpoint**: `/chat/doctor/{doctor_uuid}/upload`
- **Method**: `POST`
- **Payload**: `multipart/form-data` -> `file: UploadFile`
- **Description**: Attach files (like peer consultations or provider specific forms) bound uniquely inside the doctor's document bounds.
- **Response**: `DocumentUploadResponse`

---

## Technical Considerations for Frontend

### Security & Error Handling
All API responses failing valid configuration return standard HTTP codes `400` / `404` / `500` utilizing a top-level error signature inside the response JSON map:
```json
{
  "detail": "Descriptive message"
}
```

### Supported Document Processors
Uploading to `/upload` endpoints parses items dynamically:
- **Optical (Images)**: Directly processes standard Web Images (JPEG, JPG, WEBP, PNG) analyzing data visually via multi-modal AI capabilities. Note that Camera artifacts / glare are corrected programmatically when able.
- **Complex PDFs / Office Arrays**: PDF streams scale natively per page, while `.docx` text formats extract embedded structures directly. Ensure frontend enforces valid input validations correlating to API allowed boundaries before transmission natively.
