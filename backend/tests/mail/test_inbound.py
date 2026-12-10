from __future__ import annotations

import socket
from email.message import EmailMessage

import aiosmtplib
import pytest

from acnet.interfaces.smtp.handler import InboundHandler, ParsedInbound, create_smtp_controller

MAX_BYTES = 2_000


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _message(sender="teacher@example.edu", subject="Hi", text="Plain body", html=None, attachment=None) -> bytes:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "ali@school1.acnet.uz"
    msg["Subject"] = subject
    msg.set_content(text)
    if html is not None:
        msg.add_alternative(html, subtype="html")
    if attachment is not None:
        name, data = attachment
        msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return msg.as_bytes()


class Recorder:
    def __init__(self, known: set[str]) -> None:
        self.known = known
        self.delivered: list[tuple[int, ParsedInbound]] = []

    async def resolve(self, address: str) -> int | None:
        return 42 if address in self.known else None

    async def deliver(self, chat_id: int, parsed: ParsedInbound) -> None:
        self.delivered.append((chat_id, parsed))


@pytest.fixture
async def smtp_server():
    recorder = Recorder({"ali@school1.acnet.uz"})
    handler = InboundHandler(
        resolve_recipient=recorder.resolve,
        deliver=recorder.deliver,
        max_bytes=MAX_BYTES,
    )
    port = _free_port()
    controller = create_smtp_controller(handler, host="127.0.0.1", port=port, hostname="mx.acnet.uz")
    controller.start()
    try:
        yield recorder, port
    finally:
        controller.stop()


async def _send(port: int, recipient: str, data: bytes):
    return await aiosmtplib.send(
        data,
        hostname="127.0.0.1",
        port=port,
        sender="teacher@example.edu",
        recipients=[recipient],
    )


async def test_unknown_recipient_is_rejected_with_550(smtp_server) -> None:
    recorder, port = smtp_server
    with pytest.raises(aiosmtplib.SMTPRecipientsRefused) as exc:
        await _send(port, "nobody@school1.acnet.uz", _message())
    assert [r.code for r in exc.value.recipients] == [550]
    assert recorder.delivered == []


async def test_oversized_message_is_refused_with_552(smtp_server) -> None:
    recorder, port = smtp_server
    big = _message(text="x" * (MAX_BYTES * 2))
    with pytest.raises(aiosmtplib.SMTPResponseException) as exc:
        await _send(port, "ali@school1.acnet.uz", big)
    assert exc.value.code == 552
    assert recorder.delivered == []


async def test_plain_text_message_is_parsed_and_delivered(smtp_server) -> None:
    recorder, port = smtp_server

    await _send(port, "ali@school1.acnet.uz", _message(subject="Grades", text="Your grades"))

    assert len(recorder.delivered) == 1
    chat_id, parsed = recorder.delivered[0]
    assert chat_id == 42
    assert parsed.sender == "teacher@example.edu"
    assert parsed.to == "ali@school1.acnet.uz"
    assert parsed.subject == "Grades"
    assert parsed.text.strip() == "Your grades"
    assert parsed.attachments == []


async def test_html_only_body_is_stripped_to_text(smtp_server) -> None:
    recorder, port = smtp_server
    msg = EmailMessage()
    msg["From"] = "teacher@example.edu"
    msg["To"] = "ali@school1.acnet.uz"
    msg["Subject"] = "Html"
    msg.set_content("<p>Hello <b>there</b></p><script>alert(1)</script>", subtype="html")

    await _send(port, "ali@school1.acnet.uz", msg.as_bytes())

    parsed = recorder.delivered[0][1]
    assert "Hello there" in parsed.text
    assert "<b>" not in parsed.text
    assert "alert" not in parsed.text


async def test_attachment_bytes_are_extracted_untouched(smtp_server) -> None:
    recorder, port = smtp_server
    payload = b"MZ\x90\x00 not really an exe"

    await _send(port, "ali@school1.acnet.uz", _message(attachment=("run.exe", payload)))

    parsed = recorder.delivered[0][1]
    assert parsed.attachments == [("run.exe", payload)]
