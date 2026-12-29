# Patient Flow — CityCare Hospital, Pune (Demo)

Demo document for a fictional clinic. No real patient data.
The assistant retrieves from this document and drafts a reply for
human approval. It never confirms a bed, slot, or clinical decision.

## Patient flow overview
Patient flow at CityCare Hospital: enquiry, registration at the front
desk, triage by the duty nurse, OPD consultation or emergency care,
diagnostics if ordered, admission if the doctor advises it, treatment,
discharge planning, and follow-up. Average OPD registration to doctor
consultation target is 30 minutes when an appointment is booked in advance.

## Registration and triage
Registration needs a government ID, phone number, and referral note if
any. Triage categories: emergency red, urgent yellow, routine green.
Chest pain, breathing difficulty, heavy bleeding, or stroke symptoms
are red category, go straight to emergency, and must be escalated to
a doctor immediately. The assistant must never triage a patient itself.

## OPD to admission flow
If the OPD doctor advises admission, the front desk checks bed
availability, explains estimated cost and insurance process, takes
consent from the patient or family, and creates an admission request.
Admission is confirmed only by the duty manager after a bed is allotted.

## Patient flow delays and escalation
If OPD waiting time crosses 60 minutes, the front desk informs waiting
patients, offers rescheduling, and alerts the OPD coordinator. If
emergency waiting crosses 10 minutes for a red category patient,
escalate to the emergency in-charge immediately.
