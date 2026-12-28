from __future__ import annotations

import urllib.parse
import re

import streamlit as st

from profile_ai.agent import ProfileAgent, create_profile_id
from profile_ai.chunking import split_text
from profile_ai.config import get_settings
from profile_ai.email_service import send_email
from profile_ai.infrastructure import VectorStore
from profile_ai.profile_display import extract_profile_sections, skill_groups, summarize_text
from profile_ai.resume_parser import parse_resume


st.set_page_config(
    page_title="Profile AI Agent",
    page_icon=":material/person:",
    layout="wide",
)

for key, default in {
    "profile_id": "",
    "resume_text": "",
    "profile_name": "",
    "profile_email": "",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

try:
    settings = get_settings()
except Exception as exc:
    st.error(str(exc))
    st.stop()


@st.cache_resource
def build_services():
    store = VectorStore(settings)
    agent = ProfileAgent(settings, store)
    return store, agent


try:
    store, agent = build_services()
except Exception as exc:
    st.error(f"Could not initialize the configured services: {exc}")
    st.stop()


shared_profile = st.query_params.get("profile")
if shared_profile:
    pid = str(shared_profile)
    metadata = store.get_profile_metadata(pid)
    if not metadata:
        st.error("Profile not found.")
        st.stop()

    st.title(metadata.get("name") or "Candidate profile")
    st.caption("Profile shared with HR")
    resume_text = metadata.get("resume_text", "")
    sections = extract_profile_sections(resume_text)

    st.subheader("Ask about this profile")
    question = st.text_input(
        "Question",
        placeholder="What roles has this candidate worked in?",
        label_visibility="collapsed",
    )
    if st.button("Ask", type="primary", icon=":material/send:", width="stretch"):
        if not question.strip():
            st.warning("Enter a question.")
        elif not settings.groq_api_key:
            st.error("GROQ_API_KEY is not configured.")
        else:
            with st.spinner("Searching the resume and generating an answer..."):
                answer = agent.ask(pid, question)
            st.success(answer)

    with st.container(border=True):
        st.markdown("### Candidate")
        st.markdown(f"**Email:** {metadata.get('email') or 'Not provided'}")

    if sections["summary"]:
        st.subheader("Professional summary")
        st.write(summarize_text(sections["summary"], 900))
    elif resume_text:
        st.subheader("Professional summary")
        st.write(summarize_text(resume_text, 900))

    if sections["skills"]:
        st.subheader("Skills")
        groups = skill_groups(sections["skills"])
        for group_name, skills in groups.items():
            if skills:
                st.markdown(f"**{group_name}:** " + ", ".join(skills[:20]))

    if sections["experience"]:
        st.subheader("Experience")
        experience = summarize_text(sections["experience"], 2200)
        for paragraph in re.split(r"(?<=\.)\s+(?=[A-Z][A-Za-z ]+\s\|)|(?=Senior Software Engineer\s?\|)|(?=Software Engineer\s?\|)", experience):
            paragraph = paragraph.strip(" •")
            if paragraph:
                st.markdown(f"- {paragraph}")

    if not (sections["summary"] or sections["skills"] or sections["experience"]) and resume_text:
        st.subheader("Resume")
        st.text(summarize_text(resume_text, 3000))
    st.stop()

st.title("Profile AI Agent")
st.caption("Upload a resume and create a profile link to share with HR.")

tab_create, tab_share = st.tabs(["Create profile", "Share profile"])

with tab_create:
    st.subheader("Create or update profile")
    name = st.text_input("Full name")
    email = st.text_input("Email", placeholder="candidate@example.com")
    upload = st.file_uploader(
        "Upload resume",
        type=["pdf", "docx", "txt", "md"],
        help="PDF, DOCX, TXT, or Markdown",
    )
    if st.button(
        "Build or update profile",
        type="primary",
        icon=":material/upload_file:",
        width="stretch",
    ):
        if not name.strip():
            st.error("Enter a name.")
        elif not email.strip() or "@" not in email:
            st.error("Enter a valid email address.")
        elif not upload:
            st.error("Upload a resume.")
        else:
            try:
                text = parse_resume(upload.name, upload.getvalue())
                if not text.strip():
                    st.error("No readable text was found in the resume.")
                else:
                    pid = create_profile_id(name, email)
                    chunks = split_text(text)
                    count = store.replace_profile(pid, name.strip(), email.strip().lower(), chunks)
                    st.session_state.profile_id = pid
                    st.session_state.resume_text = text
                    st.session_state.profile_name = name.strip()
                    st.session_state.profile_email = email.strip().lower()
                    st.success(f"Profile saved and indexed ({count} text chunks).")
            except Exception as exc:
                st.error(f"Could not process resume: {exc}")

    if st.session_state.resume_text:
        st.markdown("### Resume preview")
        st.text_area(
            "Extracted resume text",
            value=st.session_state.resume_text,
            height=260,
            label_visibility="collapsed",
        )

with tab_share:
    st.subheader("Share with HR")
    if not st.session_state.profile_id:
        st.info("Create or update a profile before sharing.")
    else:
        base_url = settings.app_url or getattr(st.context, "url", "") or "http://localhost:8501"
        profile_url = (
            f"{base_url.rstrip('/')}/?"
            + urllib.parse.urlencode({"profile": st.session_state.profile_id})
        )
        st.text_input("Profile URL", value=profile_url)
        st.caption("Anyone with this link can open the Profile view.")

        hr_email = st.text_input("HR email")
        subject = f"Profile: {st.session_state.profile_name or 'Candidate'}"
        body = (
            f"Please review {st.session_state.profile_name or 'the candidate'}'s profile:\n\n"
            f"{profile_url}\n\n"
        )
        if st.button("Prepare HR email", icon=":material/mail:"):
            if not hr_email.strip() or "@" not in hr_email:
                st.warning("Enter a valid HR email address.")
            else:
                sent, message = send_email(settings, hr_email.strip(), subject, body)
                if sent:
                    st.success(message)
                elif settings.smtp_host:
                    st.error(message)
                else:
                    mailto = (
                        "mailto:"
                        + urllib.parse.quote(hr_email.strip())
                        + "?subject="
                        + urllib.parse.quote(subject)
                        + "&body="
                        + urllib.parse.quote(body)
                    )
                    st.link_button("Open email client", mailto)
                    st.caption("SMTP is not configured, so no email was sent automatically.")
