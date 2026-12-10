from __future__ import annotations

import email
from email import policy

import aiosmtplib
import httpx
import pytest

from acnet.application.ports import MailDeliveryError, OutgoingFile, OutgoingMail
from acnet.infrastructure.mail import direct as direct_module
from acnet.infrastructure.mail.direct import DirectMxSender

from tests.mail.fakes import FakeResolver, mx as _mx

SELECTOR = "acnet"
DKIM_DOMAIN = "acnet.uz"
FILE_URL = "https://api.telegram.test/file/bot/doc.pdf"


def _mail(files=()) -> OutgoingMail:
    return OutgoingMail(
        sender="ali@school1.acnet.uz",
        sender_name="Ali",
        to=["teacher@example.edu"],
        subject="Hi",
        body="Body text",
        files=tuple(files),
    )


def _client(payload: bytes) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == FILE_URL
        return httpx.Response(200, content=payload)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_sends_to_mx_in_priority_order_and_falls_back(monkeypatch, rsa_key_pem: bytes) -> None:
    resolver = FakeResolver(
        {("example.edu", "MX"): [_mx("mx2.example.edu.", 20), _mx("mx1.example.edu.", 10)]}
    )
    attempts: list[str] = []
    delivered: list[bytes] = []

    async def fake_send(message, *, hostname, recipients, sender, **kwargs):
        attempts.append(hostname)
        if hostname == "mx1.example.edu":
            raise aiosmtplib.SMTPConnectError("refused")
        delivered.append(message)
        assert sender == "ali@school1.acnet.uz"
        assert recipients == ["teacher@example.edu"]

    monkeypatch.setattr(direct_module.aiosmtplib, "send", fake_send)
    sender = DirectMxSender(
        resolver=resolver,
        http=_client(b"PDF"),
        dkim_selector=SELECTOR,
        dkim_domain=DKIM_DOMAIN,
        dkim_private_key_pem=rsa_key_pem,
        helo_hostname="mx.acnet.uz",
        max_bytes=1_000,
    )

    await sender.send(_mail())

    assert attempts == ["mx1.example.edu", "mx2.example.edu"]
    parsed = email.message_from_bytes(delivered[0], policy=policy.default)
    assert parsed.get("DKIM-Signature") is not None


async def test_all_mx_failing_raises_delivery_error(monkeypatch, rsa_key_pem: bytes) -> None:
    resolver = FakeResolver({("example.edu", "MX"): [_mx("mx1.example.edu.", 10)]})

    async def fake_send(message, **kwargs):
        raise aiosmtplib.SMTPTimeoutError("timeout")

    monkeypatch.setattr(direct_module.aiosmtplib, "send", fake_send)
    sender = DirectMxSender(
        resolver=resolver,
        http=_client(b""),
        dkim_selector=SELECTOR,
        dkim_domain=DKIM_DOMAIN,
        dkim_private_key_pem=rsa_key_pem,
        helo_hostname="mx.acnet.uz",
        max_bytes=1_000,
    )

    with pytest.raises(MailDeliveryError):
        await sender.send(_mail())


async def test_attachment_is_fetched_and_embedded(monkeypatch, rsa_key_pem: bytes) -> None:
    resolver = FakeResolver({("example.edu", "MX"): [_mx("mx1.example.edu.", 10)]})
    delivered: list[bytes] = []

    async def fake_send(message, **kwargs):
        delivered.append(message)

    monkeypatch.setattr(direct_module.aiosmtplib, "send", fake_send)
    sender = DirectMxSender(
        resolver=resolver,
        http=_client(b"%PDF-1.4"),
        dkim_selector=SELECTOR,
        dkim_domain=DKIM_DOMAIN,
        dkim_private_key_pem=rsa_key_pem,
        helo_hostname="mx.acnet.uz",
        max_bytes=1_000,
    )

    await sender.send(_mail([OutgoingFile(name="doc.pdf", url=FILE_URL, size=8)]))

    parsed = email.message_from_bytes(delivered[0], policy=policy.default)
    attachments = list(parsed.iter_attachments())
    assert [a.get_content() for a in attachments] == [b"%PDF-1.4"]


async def test_oversized_attachment_is_refused_without_sending(monkeypatch, rsa_key_pem: bytes) -> None:
    resolver = FakeResolver({("example.edu", "MX"): [_mx("mx1.example.edu.", 10)]})
    sent: list[bytes] = []

    async def fake_send(message, **kwargs):
        sent.append(message)

    monkeypatch.setattr(direct_module.aiosmtplib, "send", fake_send)
    sender = DirectMxSender(
        resolver=resolver,
        http=_client(b"x" * 50),
        dkim_selector=SELECTOR,
        dkim_domain=DKIM_DOMAIN,
        dkim_private_key_pem=rsa_key_pem,
        helo_hostname="mx.acnet.uz",
        max_bytes=10,
    )

    with pytest.raises(MailDeliveryError):
        await sender.send(_mail([OutgoingFile(name="big.bin", url=FILE_URL, size=50)]))
    assert sent == []
