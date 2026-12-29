Healthcare Enquiry Assistant
A FastAPI service that handles patient enquiries for a clinic, with
the LLM doing the deciding and the drafting, and a human approving
every reply before it counts as sent.
Clinic content in data/clinic_docs/ is for CityCare Hospital, Pune.
Seeded bed and patient records are fictional. No real patient data
is used.
How an enquiry flows
POST /enquiry receives the patient's name, message, channel,
   and consent.
The Groq LLM (openai/gpt-oss-20b) classifies the message into
   appointment, pricing, services, complaint, or clinical_sensitive,
   with a confidence score and an escalation flag. The result is
   validated against a Pydantic model.
A BM25 retriever with a synonym map fetches the most relevant
   clinic passages (11 documents, 59 passages) so the LLM reads
   real clinic facts instead of guessing prices or timings.
The Groq LLM drafts the reply from those passages only.
The enquiry, its classification, sources, and draft are saved
   in SQLite with status pending.
A reviewer approves or rejects it in the approval inbox.
   Nothing is auto-sent, and every review is written to an
   audit log.
Only the LLM classifies and drafts. There is no template fallback
and no rule-based classifier. If Groq is unavailable or no API key
is set, the service returns HTTP 503 with a clear error instead of
inventing a reply. The retriever only supplies passages for the
LLM to read.
The /enquiry response shows the source at the top:
draft_source, source_used, and used_llm.
Endpoints
GET /health — status, model, whether the Groq key is present,
  documents and passages loaded, beds available, patients stored
GET /search?q=... — BM25 retrieval over the clinic documents
POST /classify — LLM classification of a message
POST /enquiry — classify, retrieve, LLM-draft, save as pending
GET /inbox — list enquiries, optionally ?status=pending
POST /inbox/{id}/approve — approve with {"reviewer": "name"}
POST /inbox/{id}/reject — reject with {"reviewer": "name"}
GET /beds, GET /beds/available, POST /beds — live bed
  records in SQLite; a bed's patient name clears when it becomes
  available
GET /patients, POST /patients — patient records in SQLite;
  contact details are stored only with consent, and records are
  staff-only, never auto-sent
Run it
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy .env.example to .env and put your Groq API key in .env.
Never commit .env.
uvicorn main:app --reload --port 8000
Open http://localhost:8000/docs and try POST /enquiry:
{"name": "Asha", "message": "What is the price of a full body checkup?", "channel": "website", "consent": true}
The response starts with "draft_source": "groq",
"source_used": "Groq LLM (openai/gpt-oss-20b)", and
"used_llm": true, and the enquiry appears as pending at
http://localhost:8000/inbox until a reviewer approves it.
Stack
FastAPI, Pydantic structured outputs, Groq
(openai/gpt-oss-20b), BM25 retrieval, SQLite.