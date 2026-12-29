"""Groq LLM for the Healthcare Enquiry Assistant.

Only the LLM is used for classification and for drafting replies.
There is no template fallback and no rule-based reply. If Groq
is unavailable or there is no key, the request fails with a
clear error instead of returning a fake reply.

The LLM is given the clinic passages to ground its reply, so it
does not invent prices, bed counts, doctors, or timings. An
escalated enquiry is always marked for human review and is
never sent automatically.
"""

from __future__ import annotations

import json
import os

from classifier import Category, Classification, build_classification

GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")


def _get_client(client=None):
    if client is not None:
        return client
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Groq API key is not set. Set GROQ_API_KEY in .env.")
    from groq import Groq

    return Groq(api_key=api_key)


def classify_with_llm(message: str, client=None) -> Classification:
    """Classify an enquiry with the LLM only.

    The LLM returns JSON with category, confidence, escalate,
    and matched_signals. That JSON is validated by the
    Classification model in classifier.py.
    """
    groq_client = _get_client(client)
    system = (
        "You classify patient enquiries for CityCare Hospital, Pune. "
        "Return only JSON, no other text, with these fields: "
        "category (one of appointment, pricing, services, complaint, clinical_sensitive), "
        "confidence (a number from 0 to 1), "
        "escalate (true or false), "
        "matched_signals (a list of short strings explaining why). "
        "Use clinical_sensitive and escalate true for symptoms, diagnosis, "
        "pregnancy, medicine, test results, chest pain, breathing difficulty, "
        "bleeding, seizure, fainting, or any serious symptom. "
        "Use complaint for refunds, being charged twice, rude behaviour, or a bad experience. "
        "Otherwise use appointment for booking a doctor, pricing for price or bill, "
        "and services for bed availability, timings, departments, or facilities."
    )
    completion = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": message},
        ],
        temperature=0.0,
        max_tokens=300,
        response_format={"type": "json_object"},
    )
    data = json.loads(completion.choices[0].message.content.strip())
    return build_classification(
        Category(data["category"]),
        float(data["confidence"]),
        bool(data["escalate"]),
        list(data.get("matched_signals", [])),
    )


def draft_reply(message: str, category: str, escalate: bool, passages: list[dict], client=None) -> dict:
    """Draft a reply with the LLM only. No template fallback.

    Returns {"draft": str, "source": "groq", "escalate": bool}.
    Raises RuntimeError if Groq is unavailable.
    """
    groq_client = _get_client(client)
    context = "\n\n".join(
        f"[{p['source']}] {p['text']}" for p in passages[:3]
    )
    if not context:
        context = "No clinic document matched this enquiry."
    system = (
        "You are a helpful assistant for CityCare Hospital, Pune. "
        "Answer only from the clinic information given. "
        "Do not invent prices, bed counts, doctors, or timings. "
        "If the information is not in the clinic information, say the team will confirm it. "
        "Keep the reply short, polite, and in plain language. "
        "If the enquiry is clinical or sensitive, say a doctor or the clinical team will review it."
    )
    user = (
        f"Enquiry category: {category}. Escalate to a human: {escalate}.\n"
        f"Patient enquiry: {message}\n\n"
        f"Clinic information:\n{context}"
    )
    completion = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
        max_tokens=300,
    )
    draft = completion.choices[0].message.content.strip()
    return {"draft": draft, "source": "groq", "escalate": escalate}
