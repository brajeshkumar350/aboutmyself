from __future__ import annotations

import json
import os
import urllib.parse

import streamlit as st

from profile_ai.agent import ProfileAgent, create_profile_id
from profile_ai.auth import verify_password
from profile_ai.chunking import split_text
from profile_ai.config import get_settings
from profile_ai.email_service import send_email
from profile_ai.infrastructure import VectorStore
from profile_ai.resume_parser import parse_resume
from profile_ai.sharing import create_profile_token, verify_profile_token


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
    "candidate": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


def configured_users() -> list[dict]:
    try:
        secrets_users = st.secrets.get("users")
        if secrets_users:
            return [dict(user) for user in secrets_users]
    except Exception:
        pass

    raw_users = os.getenv("USERS_JSON", "").strip()
    if raw_users:
        users = json.loads(raw_users)
        if isinstance(users, list):
            return users
    return []


try:
    settings = get_settings()
except Exception as exc:
    st.error(str(exc))
    st.stop()

if not settings.profile_link_secret:
    st.error("PROFILE_LINK_SECRET is required.")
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


def candidate_login():
    candidate = st.session_state.candidate
    if candidate:
        st.sidebar.success(f"Signed in: {candidate['email']}")
        if st.sidebar.button("Sign out", icon=":material/logout:"):
            st.session_state.candidate = None
            st.session_state.profile_id = ""
            st.rerun()
        return

    st.sidebar.subheader("Candidate sign in")
    email = st.sidebar.text_input("Email", key="candidate_login_email")
    password = st.sidebar.text_input("Password", type="password", key="candidate_login_password")
    if st.sidebar.button("Sign in", type="primary", width="stretch"):
        user = next(
            (
                user
                for user in configured_users()
                if str(user.get("email", "")).lower() == email.strip().lower()
            ),
            None,
        )
        if user and verify_password(password, str(user.get("password_hash", ""))):
            if str(user.get("role", "candidate")).lower() != "candidate":
                st.sidebar.error("Candidate access is required.")
            else:
                st.session_state.candidate = {
                    "email": str(user["email"]),
                    "role": "candidate",
                }
                st.rerun()
        else:
            st.sidebar.error("Invalid email or password.")


shared_profile = st.query_params.get("profile")
shared_token = st.query_params.get("token")
shared_profile_valid = False

if shared_profile:
    pid = str(shared_profile)
    token = str(shared_token or "")
    shared_profile_valid = verify_profile_token(settings.profile_link_secret, pid, token)
    if shared_profile_valid:
        metadata = store.get_profile_metadata(pid)
        if metadata:
            st.session_state.profile_id = pid
            st.session_state.profile_name = metadata.get("name", "")
            st.session_state.profile_email = metadata.get("email", "")
            st.session_state.resume_text = metadata.get("resume_text", "")
        else:
            shared_profile_valid = False

if shared_profile:
    if not shared_profile_valid:
        st.error("This profile link is invalid or incomplete.")
        st.stop()

    st.title("Ask about profile")
    st.subheader(st.session_state.profile_name or "Candidate profile")
    st.caption("Profile shared with HR")

    with st.container(border=True):
        st.markdown(f"**Name:** {st.session_state.profile_name or 'Not provided'}")
        st.markdown(f"**Email:** {st.session_state.profile_email or 'Not provided'}")
        if st.session_state.resume_text:
            with st.expander("Profile resume details", expanded=True):
                st.text(st.session_state.resume_text)

    question = st.text_input(
        "Ask a question about this profile",
        placeholder="What roles has this candidate worked in?",
    )
    if st.button("Ask", type="primary", icon=":material/send:", width="stretch"):
        if not question.strip():
            st.warning("Enter a question.")
        elif not settings.groq_api_key:
            st.error("GROQ_API_KEY is not configured.")
        else:
            with st.spinner("Searching the resume and generating an answer..."):
                answer = agent.ask(st.session_state.profile_id, question)
            st.markdown(answer)
    st.stop()

candidate_login()

candidate = st.session_state.candidate
if not candidate:
    st.info("Candidate sign in is required to create or manage profiles.")
    st.stop()

tab_create, tab_share = st.tabs(["Create profile", "Share profile"])

with tab_create:
    st.subheader("Create or replace profile")
    name = st.text_input("Full name")
    email = st.text_input(
        "Your email",
        value=candidate["email"],
        disabled=True,
    )
    upload = st.file_uploader(
        "Upload resume",
        type=["pdf", "docx", "txt", "md"],
        help="PDF, DOCX, TXT, or Markdown",
    )
    if st.button(
        "Build profile",
        type="primary",
        icon=":material/upload_file:",
        width="stretch",
    ):
        if not name.strip():
            st.error("Enter a name.")
        elif not upload:
            st.error("Upload a resume.")
        else:
            try:
                text = parse_resume(upload.name, upload.getvalue())
                if not text.strip():
                    st.error("No readable text was found in the resume.")
                else:
                    pid = create_profile_id(name, candidate["email"])
                    chunks = split_text(text)
                    count = store.replace_profile(pid, name.strip(), candidate["email"], chunks)
                    st.session_state.profile_id = pid
                    st.session_state.resume_text = text
                    st.session_state.profile_name = name.strip()
                    st.session_state.profile_email = candidate["email"]
                    st.success(f"Profile indexed successfully ({count} text chunks).")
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
        st.info("Create a profile before sharing.")
    else:
        base_url = settings.app_url or getattr(st.context, "url", "") or "http://localhost:8501"
        base_url = base_url.rstrip("/")
        token = create_profile_token(settings.profile_link_secret, st.session_state.profile_id)
        profile_url = (
            f"{base_url}/?"
            + urllib.parse.urlencode({"profile": st.session_state.profile_id, "token": token})
        )
        st.text_input("Private profile URL", value=profile_url)
        st.caption("This signed URL is required to open the profile.")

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
