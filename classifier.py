"""Classification models for the Healthcare Enquiry Assistant.

The categories and the structured output shape live here.
The actual classification is done by the LLM in llm.py, not by
keyword rules. The LLM returns a category, a confidence, and
whether to escalate, and this file validates that result.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    APPOINTMENT = "appointment"
    PRICING = "pricing"
    SERVICES = "services"
    COMPLAINT = "complaint"
    CLINICAL = "clinical_sensitive"


class Channel(str, Enum):
    WEBSITE = "website"
    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"
    EMAIL = "email"
    PHONE = "phone"
    WALK_IN = "walk_in"


class EnquiryInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    contact: str = Field(min_length=3, max_length=100)
    message: str = Field(min_length=2, max_length=2000)
    channel: Channel = Channel.WEBSITE
    consent: bool = False


class Classification(BaseModel):
    category: Category
    confidence: float = Field(ge=0.0, le=1.0)
    escalate: bool
    assigned_to: str
    follow_up_due: str
    matched_signals: list[str]


ASSIGNED_TO = {
    Category.APPOINTMENT: "front_desk",
    Category.PRICING: "front_desk",
    Category.SERVICES: "front_desk",
    Category.COMPLAINT: "patient_relations",
    Category.CLINICAL: "clinical_team",
}


def build_classification(category: Category, confidence: float, escalate: bool, matched_signals: list[str]) -> Classification:
    due = datetime.now(timezone.utc) + timedelta(hours=24 if escalate else 48)
    return Classification(
        category=category,
        confidence=round(confidence, 2),
        escalate=escalate,
        assigned_to=ASSIGNED_TO[category],
        follow_up_due=due.isoformat(),
        matched_signals=matched_signals,
    )
