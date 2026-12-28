from __future__ import annotations

import smtplib
from email.message import EmailMessage

from profile_ai.config import Settings


def send_email(settings: Settings, to_email: str, subject: str, body: str) -> tuple[bool, str]:
    if not settings.smtp_host:
        return False, "SMTP is not configured."
    if not settings.smtp_username and not settings.smtp_from:
        return False, "SMTP_USERNAME or SMTP_FROM is required."

    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_username or ""
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
        return True, "Email sent."
    except Exception as exc:
        return False, f"Email could not be sent: {exc}"
