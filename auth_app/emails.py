"""Multipart account emails based on the supplied Academy designs."""

from email.mime.image import MIMEImage
from pathlib import Path
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

EMAILS = {
    "activation": ("activate", "Confirm your email"),
    "reset": ("confirm_password", "Reset your Password"),
}


def account_link(user, token, page):
    """Build the uid/token query expected by the original frontend."""
    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": token,
    })
    base = settings.FRONTEND_URL.rstrip("/")
    return f"{base}/pages/auth/{page}.html?{query}"


def logo_attachment():
    """Embed a PNG rendition of the supplied logo for email clients."""
    logo = MIMEImage((Path(__file__).parent / "assets/logo.png").read_bytes())
    logo.add_header("Content-ID", "<videoflix-logo>")
    logo.add_header("Content-Disposition", "inline", filename="logo.png")
    return logo


def send_account_email(user, token, kind):
    """Deliver both plain text and responsive HTML without external assets."""
    page, subject = EMAILS[kind]
    context = {"user": user, "link": account_link(user, token, page)}
    body = render_to_string(f"auth_app/{kind}.txt", context)
    html = render_to_string(f"auth_app/{kind}.html", context)
    message = EmailMultiAlternatives(subject, body, to=[user.email])
    message.attach_alternative(html, "text/html")
    message.mixed_subtype = "related"
    message.attach(logo_attachment())
    message.send()
