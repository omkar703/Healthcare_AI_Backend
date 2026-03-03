import requests
import uuid
import json
import time
import os
from pathlib import Path

# Configuration
BASE_URL = "http://localhost:8000"
API_PREFIX = "/api/v1"
DOCS_DIR = Path("/media/omkar/DATA/Omkar/CODE-111/Liomonk/Healthcare/Medical-App-Website-/AI/documents")

# Use known UUIDs from database seeding
PATIENT_UUID = "c77d83ae-9483-44d5-9ae2-e72a7cc3c70e"
DOCTOR_UUID = "0dfec9c8-92d4-4fb9-94e8-e7f1d34936fc"

# Test Files
CBC_IMAGE = DOCS_DIR / "CBC1.png"
AHD_IMAGE = DOCS_DIR / "AHD-0425-PA-0007719_E-REPORTS_250427_2032@E.pdf_page_4.png"

def log_test(name, success, message="", data=None):
    status = "✅ PASS" if success else "❌ FAIL"
    print(f"{status} | {name}")
    if not success and message:
        print(f"      Error: {message}")
    if data and not success:
        print(f"      Response: {json.dumps(data, indent=2)[:500]}...")

def test_api(name, method, endpoint, payload=None, files=None, expected_status=200):
    url = f"{BASE_URL}{API_PREFIX}{endpoint}"
    if endpoint == "/health" or endpoint == "/":
        url = f"{BASE_URL}{endpoint}"
        
    try:
        if method == "GET":
            response = requests.get(url)
        elif method == "POST":
            if files:
                response = requests.post(url, data=payload, files=files)
            else:
                response = requests.post(url, json=payload)
        
        success = response.status_code == expected_status
        data = response.json() if response.text else {}
        log_test(name, success, f"Status {response.status_code}", data)
        return data if success else None
    except Exception as e:
        log_test(name, False, str(e))
        return None

def run_suite():
    print("\n" + "="*50)
    print("🚀 HEALTHCARE AI - COMPREHENSIVE API TEST SUITE")
    print("="*50 + "\n")

    # 1. System Health
    test_api("Root Endpoint", "GET", "/")
    test_api("Health Check", "GET", "/health")

    # 2. Patient Profile & Analytics
    print("\n--- [Patient Management] ---")
    test_api("Get Health Score", "GET", f"/patients/{PATIENT_UUID}/health-score")
    test_api("Get Risk Assessment", "GET", f"/patients/{PATIENT_UUID}/risk-assessment")

    # 3. Doctor Management
    print("\n--- [Doctor Management] ---")
    test_api("Get Doctor's Patients", "GET", f"/doctors/{DOCTOR_UUID}/patients")

    # 4. OCR & Vision Services
    print("\n--- [OCR & Vision Services] ---")
    if CBC_IMAGE.exists():
        with open(CBC_IMAGE, "rb") as f:
            test_api("CBC Report Analysis", "POST", "/cbc/extract", files={"file": ("CBC1.png", f, "image/png")})
    else:
        print(f"⚠️  Missing test file: {CBC_IMAGE}")

    if AHD_IMAGE.exists():
        with open(AHD_IMAGE, "rb") as f:
            test_api("Standalone OCR (Doctor Credentials)", "POST", "/ocr/doctor-credentials", files={"file": ("AHD_page4.png", f, "image/png")})

    # 5. Chat & RAG E2E Flow
    print("\n--- [E2E Flow: Chat & RAG] ---")
    # A. Upload
    doc_id = None
    if CBC_IMAGE.exists():
        with open(CBC_IMAGE, "rb") as f:
            resp = test_api("E2E Step 1: Document Upload", "POST", f"/chat/patient/{PATIENT_UUID}/upload", files={"file": ("CBC1.png", f, "image/png")})
            if resp:
                doc_id = resp.get("document_id")

    # B. Wait & Poll
    if doc_id:
        print(f"   Polling status for Doc ID: {doc_id}...")
        for i in range(10):
            time.sleep(3)
            status = test_api(f"E2E Step 2: Processing Status (Attempt {i+1})", "GET", f"/chat/documents/{doc_id}/status")
            if status and status.get("processing_status") == "COMPLETED" or status.get("tier_3_complete"):
                print("   ✅ Document fully indexed into RAG.")
                break
            if i == 9:
                print("   ⚠️  Timed out waiting for processing.")

    # C. RAG Chat
    chat_payload = {
        "message": "What does my latest CBC report say about my hemoglobin levels?",
        "conversation_id": None
    }
    test_api("E2E Step 3: RAG Chat Interaction", "POST", f"/chat/patient/{PATIENT_UUID}", payload=chat_payload)

    # 6. Safety & Security
    print("\n--- [Security & Safety Guardrails] ---")
    # Emergency Detection
    emergency_payload = {"message": "I am having severe heart palpitations and fainting!", "conversation_id": None}
    safe_resp = test_api("Security: Emergency Detection", "POST", f"/chat/patient/{PATIENT_UUID}", payload=emergency_payload)
    if safe_resp and "🚨" in safe_resp.get("message", ""):
        print("   ✅ Safety Guardrail verified: Emergency intercepted.")

    # Information Leakage (Bad UUID)
    bad_uuid = str(uuid.uuid4())
    test_api("Security: Invalid UUID Handling", "GET", f"/patients/{bad_uuid}/health-score", expected_status=404)

    print("\n" + "="*50)
    print("🏁 TEST SUITE EXECUTION FINISHED")
    print("="*50 + "\n")

if __name__ == "__main__":
    run_suite()
