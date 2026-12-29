"""Healthcare Enquiry Assistant — FastAPI application."""

import os

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

import beds
import enquiries
import llm
import patients
import reminders
from retriever import Retriever

load_dotenv()

app = FastAPI(title="Healthcare Enquiry Assistant")

GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
retriever = Retriever()
beds.init_db()
patients.init_patients()
enquiries.init_enquiries()
reminders.init_reminders()


class BedUpdate(BaseModel):
    bed_number: str
    ward: str
    bed_type: str
    status: str
    patient_name: str | None = None
    updated_by: str = "front_desk"


class PatientCreate(BaseModel):
    name: str
    age_group: str | None = None
    contact: str | None = None
    department: str | None = None
    doctor: str | None = None
    urgency: str = "medium"
    channel: str = "website"
    consent: bool = False
    bed_number: str | None = None


class ClassifyRequest(BaseModel):
    message: str


class ReviewRequest(BaseModel):
    reviewer: str


class EnquiryRequest(BaseModel):
    name: str
    message: str
    contact: str | None = None
    channel: str = "website"
    consent: bool = False


@app.get("/")
def root():
    index = Path(__file__).parent / "static" / "index.html"
    if index.exists():
        return FileResponse(index)
    return {
        "app": "Healthcare Enquiry Assistant",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model": GROQ_MODEL,
        "groq_key_present": bool(os.environ.get("GROQ_API_KEY")),
        "documents_loaded": len({p["source"] for p in retriever.passages}),
        "passages_loaded": len(retriever.passages),
        "beds_available": beds.available_count(),
        "patients_stored": len(patients.list_patients()),
    }


@app.get("/search")
def search(q: str = Query(..., min_length=2), k: int = 3):
    return {
        "query": q,
        "results": retriever.retrieve(q, k=k),
    }


@app.post("/classify")
def classify_message(request: ClassifyRequest):
    try:
        return llm.classify_with_llm(request.message)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM classification failed: {exc}")


@app.post("/enquiry")
def handle_enquiry(request: EnquiryRequest):
    try:
        classification = llm.classify_with_llm(request.message)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM classification failed: {exc}")
    results = retriever.retrieve(request.message, k=3)
    try:
        draft = llm.draft_reply(
            request.message,
            classification.category.value,
            classification.escalate,
            results,
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM drafting failed: {exc}")
    sources = [r["source"] for r in results]
    saved = enquiries.add_enquiry(
        request.name,
        request.message,
        request.channel,
        request.consent,
        classification,
        sources,
        draft["draft"],
        draft["source"],
    )
    reminder = reminders.add_reminder(
        saved["id"], "review", classification.follow_up_due
    )
    email_result = reminders.send_staff_email(saved, reminder["id"])
    return {
        "draft_source": "groq",
        "source_used": "Groq LLM (openai/gpt-oss-20b)",
        "used_llm": True,
        "enquiry_id": saved["id"],
        "status": saved["status"],
        "reminder_email_sent": email_result["sent"],
        "reminder_email_reason": email_result.get("reason", ""),
        "name": request.name,
        "message": request.message,
        "channel": request.channel,
        "classification": classification,
        "sources": sources,
        "draft_reply": draft["draft"],
        "needs_human_approval": True,
        "escalate": classification.escalate,
    }


@app.get("/beds")
def list_all_beds():
    return {"beds": beds.list_beds()}


@app.get("/beds/available")
def beds_available(bed_type: str | None = None):
    return {"bed_type": bed_type, "available": beds.available_count(bed_type)}


@app.post("/beds")
def update_bed(update: BedUpdate):
    return beds.upsert_bed(
        update.bed_number,
        update.ward,
        update.bed_type,
        update.status,
        update.patient_name,
        update.updated_by,
    )


@app.get("/patients")
def list_all_patients():
    return {"patients": patients.list_patients()}


@app.post("/patients")
def create_patient(new_patient: PatientCreate):
    return patients.add_patient(
        new_patient.name,
        age_group=new_patient.age_group,
        contact=new_patient.contact,
        department=new_patient.department,
        doctor=new_patient.doctor,
        urgency=new_patient.urgency,
        channel=new_patient.channel,
        consent=new_patient.consent,
        bed_number=new_patient.bed_number,
    )


@app.get("/inbox")
def list_inbox(status: str | None = None):
    return {"enquiries": enquiries.list_enquiries(status)}


@app.get("/reminders")
def list_all_reminders(status: str | None = None):
    return {"reminders": reminders.list_reminders(status)}


@app.post("/inbox/{enquiry_id}/approve")
def approve_enquiry(enquiry_id: int, request: ReviewRequest):
    result = enquiries.review_enquiry(enquiry_id, "approved", request.reviewer)
    if result is None:
        raise HTTPException(status_code=404, detail="Enquiry not found or already reviewed")
    return result


@app.post("/inbox/{enquiry_id}/reject")
def reject_enquiry(enquiry_id: int, request: ReviewRequest):
    result = enquiries.review_enquiry(enquiry_id, "rejected", request.reviewer)
    if result is None:
        raise HTTPException(status_code=404, detail="Enquiry not found or already reviewed")
    return result
