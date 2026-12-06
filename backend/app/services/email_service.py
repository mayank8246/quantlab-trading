"""Outgoing e-mail (optional). With no SMTP configured nothing is sent; in non-production the link is logged instead."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

log = logging.getLogger("quantlab.email")


def send_reset_link(to: str, link: str) -> bool:
    s = get_settings()
    if not (s.smtp_host and s.smtp_from):
        if s.env != "production":
            log.warning("PASSWORD RESET LINK for %s (no SMTP configured, development only): %s", to, link)
        else:
            log.error("Password reset requested but SMTP is not configured; no e-mail was sent.")
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Reset your QUANTLAB password", s.smtp_from, to
    msg.set_content(f"Use this link to choose a new password (valid for {s.reset_token_minutes} minutes):\n\n{link}\n\nIf you did not ask for this, ignore this e-mail; your password is unchanged.")
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as c:
            c.starttls()
            if s.smtp_user:
                c.login(s.smtp_user, s.smtp_password)
            c.send_message(msg)
        return True
    except Exception:  # never leak SMTP details to the caller; the endpoint answers identically either way
        log.exception("Could not send password reset e-mail")
        return False
