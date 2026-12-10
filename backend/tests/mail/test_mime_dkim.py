from __future__ import annotations

import base64
import email
import subprocess
from email import policy
from email.message import EmailMessage

import dkim
import pytest

from acnet.application.ports import OutgoingMail, OutgoingFile
from acnet.infrastructure.mail.dkim import sign_message
from acnet.infrastructure.mail.mime import build_message

SELECTOR = "acnet"
DOMAIN = "school1.acnet.uz"
SENDER = f"ali.karimov@{DOMAIN}"


def _mail() -> OutgoingMail:
    return OutgoingMail(
        sender=SENDER,
        sender_name="Ali Karimov",
        to=["teacher@example.edu"],
        subject="Salom — тема",
        body="Hello, привет",
        files=(OutgoingFile(name="report.pdf", url="https://x", size=3),),
    )


def _public_txt(rsa_key_pem: bytes) -> str:
    pub = subprocess.run(
        ["openssl", "rsa", "-pubout", "-outform", "DER"],
        input=rsa_key_pem,
        check=True,
        capture_output=True,
    ).stdout
    return f"v=DKIM1; k=rsa; p={base64.b64encode(pub).decode()}"


def test_build_message_headers_body_and_attachment() -> None:
    msg = build_message(_mail(), attachments=[("report.pdf", b"%PDF")])

    assert isinstance(msg, EmailMessage)
    assert msg["From"].addresses[0].addr_spec == SENDER
    assert msg["From"].addresses[0].display_name == "Ali Karimov"
    assert msg["To"].addresses[0].addr_spec == "teacher@example.edu"
    assert msg["Subject"] == "Salom — тема"
    assert msg["Message-ID"].endswith(f"@{DOMAIN}>")
    assert msg["Date"] is not None

    parsed = email.message_from_bytes(msg.as_bytes(policy=policy.SMTP), policy=policy.default)
    assert "Hello, привет" in parsed.get_body(preferencelist=("plain",)).get_content()
    attachments = [p for p in parsed.iter_attachments()]
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "report.pdf"
    assert attachments[0].get_content() == b"%PDF"


def test_build_message_without_attachments_is_plain_text() -> None:
    msg = build_message(_mail(), attachments=[])
    parsed = email.message_from_bytes(msg.as_bytes(policy=policy.SMTP), policy=policy.default)
    assert list(parsed.iter_attachments()) == []


async def test_dkim_signature_verifies(rsa_key_pem: bytes) -> None:
    raw = build_message(_mail(), attachments=[("report.pdf", b"%PDF")]).as_bytes(policy=policy.SMTP)

    signed = sign_message(raw, domain=DOMAIN, selector=SELECTOR, private_key_pem=rsa_key_pem)

    assert signed.startswith(b"DKIM-Signature:")
    txt = _public_txt(rsa_key_pem).encode()
    ok = dkim.verify(signed, dnsfunc=lambda name, **_: txt if name == f"{SELECTOR}._domainkey.{DOMAIN}.".encode() else None)


def test_dkim_signature_breaks_when_body_is_tampered(rsa_key_pem: bytes) -> None:
    raw = build_message(_mail(), attachments=[]).as_bytes(policy=policy.SMTP)
    signed = sign_message(raw, domain=DOMAIN, selector=SELECTOR, private_key_pem=rsa_key_pem)
    tampered = signed.replace(b"Hello", b"Howdy")

    txt = _public_txt(rsa_key_pem).encode()
    ok = dkim.verify(tampered, dnsfunc=lambda name, **_: txt)
    assert ok is False
