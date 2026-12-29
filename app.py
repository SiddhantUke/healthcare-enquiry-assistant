
"""Streamlit app for the Healthcare Enquiry Assistant.

This is the same service as the FastAPI version, with the same
modules doing the work: the Groq LLM classifies and drafts,
BM25 retrieves clinic passages, and SQLite stores enquiries,
beds, and patients with a human approval inbox.

Only the LLM classifies and drafts. There is no template
fallback. If Groq is unavailable or no key is set, the app
shows a clear error instead of inventing a reply.

On Streamlit Cloud, put the key in the app secrets as:
GROQ_API_KEY = "your key"
"""

from __future__ import annotations

import os

import streamlit as st

# Streamlit Cloud secrets live in st.secrets, not in the
# environment. Copy them into the environment before the
# LLM module is imported, so it can find the key.
try:
    if "GROQ_API_KEY" in st.secrets:
        os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
    if "GROQ_MODEL" in st.secrets:
        os.environ["GROQ_MODEL"] = st.secrets["GROQ_MODEL"]
except Exception:
    pass

import beds
import enquiries
import llm
import patients
from retriever import Retriever

st.set_page_config(page_title="Healthcare Enquiry Assistant", layout="wide")

# Make sure the SQLite tables and seed data exist.
beds.init_db()
patients.init_patients()
enquiries.init_enquiries()
retriever = Retriever()

st.title("Healthcare Enquiry Assistant")
st.write("CityCare Hospital, Pune — Ask a question, the LLM drafts a reply, a human approves it.")

# Service status, from the same data the API health check uses.
health_cols = st.columns(4)
health_cols[0].metric("Documents", len({p["source"] for p in retriever.passages}))
health_cols[1].metric("Passages", len(retriever.passages))
health_cols[2].metric("Beds available", beds.available_count())
health_cols[3].metric("Patients stored", len(patients.list_patients()))
if not os.environ.get("GROQ_API_KEY"):
    st.warning("Groq API key is not set. Add GROQ_API_KEY in Streamlit secrets, or in .env for local runs.")

tab_enquiry, tab_inbox, tab_beds = st.tabs(["Ask an enquiry", "Approval inbox", "Live beds"])

with tab_enquiry:
    st.subheader("Ask an enquiry")
    with st.form("enquiry_form"):
        name = st.text_input("Your name", value="", placeholder="Enter your name")
        message = st.text_area("Message", value="", placeholder="What is your enquiry?")
        channel = st.selectbox("Channel", ["website", "phone", "walk_in", "whatsapp"])
        consent = st.checkbox("I consent to being contacted about this enquiry", value=True)
        submitted = st.form_submit_button("Send enquiry")

    if submitted:
        if not name.strip() or not message.strip():
            st.error("Enter a name and a message.")
        else:
            with st.spinner("The LLM is reading the clinic documents…"):
                try:
                    classification = llm.classify_with_llm(message)
                    results = retriever.retrieve(message, k=3)
                    draft = llm.draft_reply(
                        message,
                        classification.category.value,
                        classification.escalate,
                        results,
                    )
                except Exception as exc:
                    st.error(f"LLM failed: {exc}")
                    st.stop()
            sources = [r["source"] for r in results]
            saved = enquiries.add_enquiry(
                name, message, channel, consent,
                classification, sources, draft["draft"], draft["source"],
            )
            st.success(f"Enquiry #{saved['id']} saved as pending — it needs human approval.")
            st.write(f"**Draft source:** {draft['source']} — Groq LLM (openai/gpt-oss-20b)")
            st.write(f"**Category:** {classification.category.value} · confidence {classification.confidence} · assigned to {classification.assigned_to}")
            st.write(f"**Sources:** {', '.join(sources)}")
            st.write("**Draft reply:**")
            st.write(draft["draft"])

with tab_inbox:
    st.subheader("Approval inbox")
    reviewer = st.text_input("Reviewer name", value="Siddhant")
    if st.button("Refresh inbox"):
        st.rerun()
    items = enquiries.list_enquiries()
    if not items:
        st.write("No enquiries yet. Send one from the first tab.")
    for item in items:
        with st.container(border=True):
            st.write(f"**#{item['id']} {item['name']}** — {item['category']} · confidence {item['confidence']} · {item['status']}")
            st.write(item["message"])
            st.write(f"**Draft:** {item['draft_reply']}")
            st.write(f"Source: {item['draft_source']} · Sources: {', '.join(item['sources'])} · Assigned to: {item['assigned_to']}")
            if item["status"] == "pending":
                col_approve, col_reject = st.columns(2)
                if col_approve.button("Approve", key=f"approve-{item['id']}"):
                    if not reviewer.strip():
                        st.error("Enter a reviewer name first.")
                    else:
                        enquiries.review_enquiry(item["id"], "approved", reviewer)
                        st.rerun()
                if col_reject.button("Reject", key=f"reject-{item['id']}"):
                    if not reviewer.strip():
                        st.error("Enter a reviewer name first.")
                    else:
                        enquiries.review_enquiry(item["id"], "rejected", reviewer)
                        st.rerun()
            else:
                st.write(f"Reviewed by {item['reviewer'] or '—'}" + (f" on {item['reviewed_at']}" if item.get("reviewed_at") else ""))

with tab_beds:
    st.subheader("Live beds")
    if st.button("Refresh beds"):
        st.rerun()
    bed_rows = beds.list_beds()
    st.write(f"{beds.available_count()} of {len(bed_rows)} beds available")
    st.table(bed_rows)
