from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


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
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required.")
    return value


def optional(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


def get_settings() -> Settings:
    return Settings(
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
        qdrant_url=required("QDRANT_URL"),
        qdrant_api_key=optional("QDRANT_API_KEY"),
        qdrant_collection=os.getenv("QDRANT_COLLECTION", "profile_documents").strip(),
        embed_model=os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5").strip(),
        app_url=os.getenv("APP_URL", "").strip(),
        smtp_host=optional("SMTP_HOST"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_username=optional("SMTP_USERNAME"),
        smtp_password=optional("SMTP_PASSWORD"),
        smtp_from=optional("SMTP_FROM"),
        smtp_use_tls=os.getenv("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"},
        profile_link_secret=os.getenv("PROFILE_LINK_SECRET", "").strip(),
    )
