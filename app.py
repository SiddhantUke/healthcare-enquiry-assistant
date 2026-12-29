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

For the staff email reminder on Streamlit Cloud, add these
to the same secrets:
STAFF_EMAIL = "siddhantuke18@gmail.com"
SMTP_USER = "siddhantuke18@gmail.com"
SMTP_PASSWORD = "your 16-character Gmail app password"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = "587"
"""

from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# Streamlit Cloud secrets live in st.secrets, not in the
# environment. Copy them into the environment before the
# LLM module is imported, so it can find the key. The email
# settings are copied the same way, so reminders.py can
# read them from the environment on Streamlit Cloud too.
try:
    if "GROQ_API_KEY" in st.secrets:
        os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
    if "GROQ_MODEL" in st.secrets:
        os.environ["GROQ_MODEL"] = st.secrets["GROQ_MODEL"]
    if "STAFF_EMAIL" in st.secrets:
        os.environ["STAFF_EMAIL"] = st.secrets["STAFF_EMAIL"]
    if "SMTP_USER" in st.secrets:
        os.environ["SMTP_USER"] = st.secrets["SMTP_USER"]
    if "SMTP_PASSWORD" in st.secrets:
        os.environ["SMTP_PASSWORD"] = st.secrets["SMTP_PASSWORD"]
    if "SMTP_HOST" in st.secrets:
        os.environ["SMTP_HOST"] = st.secrets["SMTP_HOST"]
    if "SMTP_PORT" in st.secrets:
        os.environ["SMTP_PORT"] = st.secrets["SMTP_PORT"]
except Exception:
    pass

import beds
import enquiries
import llm
import patients
import reminders
from retriever import Retriever

st.set_page_config(page_title="Healthcare Enquiry Assistant", layout="wide")

# DocuVerse dark theme — same DocuVerse palette, dark version.
# Background #1B3342 deep navy, cards #243A4A, text #EAF2F2 pale mint,
# labels #B7DAF4 sky blue, accents #A3BEB9 sage, #6B98AA steel blue,
# #41699B mid blue, #818A66 olive primary button, #2ECC71 emerald AI.
# Dark cards, 24px corners, soft shadow, pill buttons, bold white headings.
st.sidebar.title("✚ CityCare")
st.sidebar.write("Home · Find Doctors · Health Overview · Emergency · AI Assistant")
st.sidebar.markdown(
    "<span style='background:#2ECC71; color:white; padding:6px 12px; border-radius:999px; font-size:13px;'>✦ AI Assistant</span>",
    unsafe_allow_html=True,
)
st.sidebar.write("Trusted by 100,000+ Patients")

st.markdown(
    "<style>"
    # Dark theme, forced so text is always readable on dark navy.
    ".stApp { background: #1B3342 !important; }"
    "[data-testid='stSidebar'] { background: #142A38 !important; }"
    "[data-testid='stSidebar'] h1, [data-testid='stSidebar'] p { color: #EAF2F2 !important; }"
    "[data-testid='stHeader'] { background: #1B3342 !important; }"
    "h1, h2, h3 { color: #FFFFFF !important; }"
    "[data-testid='stMarkdownContainer'] p { color: #EAF2F2 !important; }"
    "[data-testid='stMarkdownContainer'] li { color: #EAF2F2 !important; }"
    "label, [data-testid='stWidgetLabel'] p { color: #B7DAF4 !important; }"
    "div[data-testid='stMetric'] { background: #243A4A !important; border: 1px solid #6B98AA;"
    " border-radius: 24px; padding: 16px; box-shadow: 0 4px 16px rgba(0,0,0,0.30); }"
    "div[data-testid='stMetric'] label { color: #B7DAF4 !important; font-weight: 600; }"
    "div[data-testid='stMetric'] div { color: #FFFFFF !important; }"
    "input, textarea, select { background: #243A4A !important; color: #FFFFFF !important;"
    " -webkit-text-fill-color: #FFFFFF !important; border: 1px solid #6B98AA !important; border-radius: 12px !important; }"
    "div[data-testid='stTextInput'] input, div[data-testid='stTextArea'] textarea { background: #243A4A !important; color: #FFFFFF !important; }"
    "div.stButton > button { background: #818A66 !important; color: white !important;"
    " border-radius: 999px; border: none; padding: 8px 22px; font-weight: 600; }"
    "div.stButton > button:hover { background: #2ECC71 !important; color: white !important; }"
    "div.stButton > button p { color: white !important; }"
    "button[data-testid='stTab'] { color: #A3BEB9 !important; }"
    "button[data-testid='stTab'][aria-selected='true'] { color: #FFFFFF !important; }"
    "div[data-testid='stExpander'] { background: #243A4A !important; border-radius: 24px; border: 1px solid #6B98AA; }"
    "div[data-testid='stExpander'] p { color: #EAF2F2 !important; }"
    "div[data-testid='stVerticalBlockBorderWrapper'] { background: #243A4A !important; border-radius: 24px; }"
    "div[data-testid='stVerticalBlockBorderWrapper'] p { color: #EAF2F2 !important; }"
    "</style>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div style='background:#243A4A; padding:14px 20px; border-radius:24px; display:flex; justify-content:space-between; align-items:center;'>"
    "<span style='color:#FFFFFF; font-size:22px; font-weight:800;'>✚ CityCare</span>"
    "<span style='color:#B7DAF4; font-size:14px;'>Home &nbsp;·&nbsp; Find Doctors &nbsp;·&nbsp; Health Overview &nbsp;·&nbsp; Emergency &nbsp;·&nbsp; AI Assistant</span>"
    "<span style='background:#818A66; color:white; padding:8px 18px; border-radius:999px; font-size:14px; font-weight:600;'>Book Appointment</span>"
    "</div>",
    unsafe_allow_html=True,
)
st.markdown(
    "<div style='padding:24px 4px 8px 4px;'>"
    "<h1 style='color:#FFFFFF; font-size:52px; line-height:1.05; margin:14px 0 8px 0;'>CITYCARE</h1>"
    "<h2 style='color:#FFFFFF; font-size:28px; margin:0;'>Your Health, Our Priority. Ask an enquiry in minutes.</h2>"
    "<p style='color:#B7DAF4; font-size:16px;'>AI-powered healthcare support — simple, human, and accessible. Ask a question, the LLM drafts a reply, a human approves it.</p>"
    "</div>",
    unsafe_allow_html=True,
)

# Make sure the SQLite tables and seed data exist.
beds.init_db()
patients.init_patients()
enquiries.init_enquiries()
reminders.init_reminders()
retriever = Retriever()

# Service status, from the same data the API health check uses.
health_cols = st.columns(4)
health_cols[0].metric("Documents", len({p["source"] for p in retriever.passages}))
health_cols[1].metric("Passages", len(retriever.passages))
health_cols[2].metric("Enquiries", len(enquiries.list_enquiries()))
health_cols[3].metric("Patients stored", len(patients.list_patients()))
if not os.environ.get("GROQ_API_KEY"):
    st.warning("Groq API key is not set. Add GROQ_API_KEY in Streamlit secrets, or in .env for local runs.")

tab_enquiry, tab_inbox, tab_database = st.tabs(["Ask an enquiry", "Approval inbox", "Database"])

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
            # Same document can give 2 passages, so show each file once.
            sources = list(dict.fromkeys(r["source"] for r in results))
            sources_text = ", ".join(sources) if sources else "No matching clinic document — escalated to the clinical team, so no document was used"
            saved = enquiries.add_enquiry(
                name, message, channel, consent,
                classification, sources, draft["draft"], draft["source"],
            )
            reminder = reminders.add_reminder(
                saved["id"], "review", classification.follow_up_due
            )
            email_result = reminders.send_staff_email(saved, reminder["id"])
            st.success(f"Enquiry #{saved['id']} saved as pending — it needs human approval.")
            if email_result["sent"]:
                st.success("Staff reminder email sent.")
            else:
                st.warning(f"Staff reminder email not sent: {email_result.get('reason', '')}")
            st.write(f"**Draft source:** {draft['source']} — Groq LLM (openai/gpt-oss-20b)")
            st.write(f"**Category:** {classification.category.value} · confidence {classification.confidence} · assigned to {classification.assigned_to}")
            st.write(f"**Sources:** {sources_text}")
            st.write("**Draft reply:** " + draft["draft"])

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
            st.write("Source: " + item["draft_source"] + " · Sources: " + (", ".join(item["sources"]) if item["sources"] else "No matching clinic document — escalated to the clinical team") + " · Assigned to: " + item["assigned_to"])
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

with tab_database:
    st.subheader("Database")
    st.write("Counts from clinic.db — what is stored, not a live view.")
    if st.button("Refresh database"):
        st.rerun()

    all_enquiries = enquiries.list_enquiries()
    pending_count = 0
    approved_count = 0
    rejected_count = 0
    for item in all_enquiries:
        if item["status"] == "pending":
            pending_count = pending_count + 1
        if item["status"] == "approved":
            approved_count = approved_count + 1
        if item["status"] == "rejected":
            rejected_count = rejected_count + 1

    all_reminders = reminders.list_reminders()
    queued_count = 0
    sent_count = 0
    failed_count = 0
    for item in all_reminders:
        if item["status"] == "queued":
            queued_count = queued_count + 1
        if item["status"] == "sent":
            sent_count = sent_count + 1
        if item["status"] == "failed":
            failed_count = failed_count + 1

    all_patients = patients.list_patients()
    all_beds = beds.list_beds()
    beds_available = 0
    beds_occupied = 0
    beds_cleaning = 0
    for bed in all_beds:
        if bed["status"] == "available":
            beds_available = beds_available + 1
        if bed["status"] == "occupied":
            beds_occupied = beds_occupied + 1
        if bed["status"] == "cleaning":
            beds_cleaning = beds_cleaning + 1

    st.markdown("### Patients")
    p_cols = st.columns(2)
    p_cols[0].metric("Patients stored", len(all_patients))
    p_cols[1].metric("Documents", len({p["source"] for p in retriever.passages}))

    st.markdown("### Enquiries")
    e_cols = st.columns(4)
    e_cols[0].metric("Total enquiries", len(all_enquiries))
    e_cols[1].metric("Pending", pending_count)
    e_cols[2].metric("Approved", approved_count)
    e_cols[3].metric("Rejected", rejected_count)
    st.caption(f"Total {len(all_enquiries)} = {pending_count} pending + {approved_count} approved + {rejected_count} rejected")

    st.markdown("### Reminders")
    r_cols = st.columns(3)
    r_cols[0].metric("Sent", sent_count)
    r_cols[1].metric("Queued", queued_count)
    r_cols[2].metric("Failed", failed_count)
    st.caption(f"Total {len(all_reminders)} = {sent_count} sent + {queued_count} queued + {failed_count} failed")

    st.markdown("### Beds")
    b_cols = st.columns(4)
    b_cols[0].metric("Total beds", len(all_beds))
    b_cols[1].metric("Available", beds_available)
    b_cols[2].metric("Occupied", beds_occupied)
    b_cols[3].metric("Cleaning", beds_cleaning)
    st.caption(f"Total {len(all_beds)} = {beds_available} available + {beds_occupied} occupied + {beds_cleaning} cleaning")

    st.divider()
    st.markdown("### Details")

    with st.expander("Patients", expanded=True):
        st.markdown("#### I am a doctor — show my patients")
        doctor_names = []
        for patient in all_patients:
            doctor = patient.get("doctor") or "—"
            if doctor not in doctor_names:
                doctor_names.append(doctor)
        doctor_names.sort()
        doctor_filter = st.selectbox("Select your name", ["All doctors"] + doctor_names, key="doctor_filter")
        if doctor_filter == "All doctors":
            filtered_patients = all_patients
        else:
            filtered_patients = []
            for patient in all_patients:
                if patient.get("doctor") == doctor_filter:
                    filtered_patients.append(patient)
        st.write(f"**{doctor_filter}: {len(filtered_patients)} patient(s)**")
        if not filtered_patients:
            st.write("No patients for this doctor yet.")
        else:
            patient_rows = []
            for patient in filtered_patients:
                contact = patient.get("contact") or ""
                if contact:
                    contact = contact[:2] + "XXXXXXXX"
                else:
                    contact = "—"
                patient_rows.append({
                    "ID": patient["id"],
                    "Name": patient["name"],
                    "Age group": patient.get("age_group") or "—",
                    "Contact": contact,
                    "Department": patient.get("department") or "—",
                    "Doctor": patient.get("doctor") or "—",
                    "Urgency": patient["urgency"],
                    "Bed": patient.get("bed_number") or "—",
                })
            st.caption(f"Showing all {len(patient_rows)} patients")
            st.dataframe(patient_rows, width="stretch", hide_index=True)

    with st.expander("Enquiries"):
        show_enquiries = st.slider("Enquiries to show", 1, 50, 10, key="enquiries_details_slider")
        min_confidence = st.slider("Minimum confidence for enquiries", 0.0, 1.0, 0.0, 0.05, key="enquiries_confidence_slider")
        if not all_enquiries:
            st.write("No enquiries yet.")
        else:
            enquiry_rows = []
            for item in all_enquiries:
                if item["confidence"] < min_confidence:
                    continue
                enquiry_rows.append({
                    "ID": item["id"],
                    "Name": item["name"],
                    "Category": item["category"],
                    "Confidence": item["confidence"],
                    "Status": item["status"],
                    "Assigned to": item["assigned_to"],
                    "Created": item["created_at"][:16].replace("T", " "),
                })
            st.caption(f"Showing {min(show_enquiries, len(enquiry_rows))} of {len(enquiry_rows)} enquiries at confidence {min_confidence} or more")
            st.dataframe(enquiry_rows[:show_enquiries], width="stretch", hide_index=True)

    with st.expander("Reminders"):
        show_reminders = st.slider("Reminders to show", 1, 50, 10, key="reminders_details_slider")
        if not all_reminders:
            st.write("No reminders yet.")
        else:
            reminder_rows = []
            for item in all_reminders:
                reminder_rows.append({
                    "ID": item["id"],
                    "Enquiry": item["enquiry_id"],
                    "Status": item["status"],
                    "Follow up by": (item.get("due_at") or "—")[:16].replace("T", " "),
                })
            st.caption(f"Showing {min(show_reminders, len(reminder_rows))} of {len(reminder_rows)} reminders")
            st.dataframe(reminder_rows[:show_reminders], width="stretch", hide_index=True)
