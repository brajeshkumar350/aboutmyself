from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


def secret_value(name: str, default: str = "") -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        import streamlit as st

        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return default


@dataclass(frozen=True)
class Settings:
    groq_api_key: str
    groq_model: str
    qdrant_url: str
    qdrant_api_key: str | None
    qdrant_collection: str
    embed_model: str
    app_url: str
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_from: str | None
    smtp_use_tls: bool
    profile_link_secret: str


def required(name: str) -> str:
    value = secret_value(name)
    if not value:
        raise RuntimeError(f"{name} is required.")
    return value


def optional(name: str) -> str | None:
    value = secret_value(name)
    return value or None


def get_settings() -> Settings:
    return Settings(
        groq_api_key=secret_value("GROQ_API_KEY"),
        groq_model=secret_value("GROQ_MODEL", "llama-3.3-70b-versatile"),
        qdrant_url=required("QDRANT_URL"),
        qdrant_api_key=optional("QDRANT_API_KEY"),
        qdrant_collection=secret_value("QDRANT_COLLECTION", "profile_documents"),
        embed_model=secret_value("EMBED_MODEL", "BAAI/bge-small-en-v1.5"),
        app_url=secret_value("APP_URL"),
        smtp_host=optional("SMTP_HOST"),
        smtp_port=int(secret_value("SMTP_PORT", "587")),
        smtp_username=optional("SMTP_USERNAME"),
        smtp_password=optional("SMTP_PASSWORD"),
        smtp_from=optional("SMTP_FROM"),
        smtp_use_tls=secret_value("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"},
        profile_link_secret=secret_value("PROFILE_LINK_SECRET"),
    )
