"""Inbound SMTP (aiosmtpd). Accepts only known recipients; parses but never executes content."""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import parseaddr
from html.parser import HTMLParser

from aiosmtpd.controller import Controller

log = logging.getLogger(__name__)

ResolveRecipient = Callable[[str], Awaitable[int | None]]
Deliver = Callable[[int, "ParsedInbound"], Awaitable[None]]

DEFAULT_ATTACHMENT_NAME = "attachment"


@dataclass(slots=True)
class ParsedInbound:
    sender: str
    to: str
    subject: str
    text: str
    attachments: list[tuple[str, bytes]] = field(default_factory=list)


class InboundHandler:
    def __init__(self, *, resolve_recipient: ResolveRecipient, deliver: Deliver, max_bytes: int) -> None:
        self._resolve = resolve_recipient
        self._deliver = deliver
        self.max_bytes = max_bytes

    async def handle_RCPT(self, server, session, envelope, address, rcpt_options):  # noqa: N802 (aiosmtpd hook)
        if await self._resolve(address) is None:
            return "550 5.1.1 Recipient address rejected: user unknown"
        envelope.rcpt_tos.append(address)
        return "250 2.1.5 OK"

    async def handle_DATA(self, server, session, envelope):  # noqa: N802 (aiosmtpd hook)
        if len(envelope.content) > self.max_bytes:
            return "552 5.3.4 Message size exceeds fixed limit"
        parsed_by_address: dict[str, ParsedInbound] = {}
        for address in envelope.rcpt_tos:
            chat_id = await self._resolve(address)
            if chat_id is None:
                # Mailbox disappeared between RCPT and DATA: skip it, keep the others.
                continue
            if address not in parsed_by_address:
                parsed_by_address[address] = parse_message(envelope.content, to=address, fallback_sender=envelope.mail_from)
            try:
                await self._deliver(chat_id, parsed_by_address[address])
            except Exception:
                # Temporary failure: the sender retries later instead of losing the letter.
                log.exception("inbound delivery failed")
                return "451 4.3.0 Temporary failure, try again later"
        return "250 2.0.0 OK"


def parse_message(raw: bytes, *, to: str, fallback_sender: str = "") -> ParsedInbound:
    msg: EmailMessage = BytesParser(policy=policy.default).parsebytes(raw)
    plain: str | None = None
    html: str | None = None
    attachments: list[tuple[str, bytes]] = []

    for part in msg.walk():
        if part.is_multipart():
            continue
        if part.get_filename() or part.get_content_disposition() == "attachment":
            attachments.append((part.get_filename() or DEFAULT_ATTACHMENT_NAME, part.get_payload(decode=True) or b""))
            continue
        content_type = part.get_content_type()
        if content_type == "text/plain" and plain is None:
            plain = part.get_content()
        elif content_type == "text/html" and html is None:
            html = part.get_content()

    text = plain if plain is not None else _html_to_text(html or "")
    sender = parseaddr(str(msg.get("From", "")))[1] or fallback_sender
    return ParsedInbound(
        sender=sender,
        to=to,
        subject=str(msg.get("Subject", "")),
        text=text,
        attachments=attachments,
    )


class _TextExtractor(HTMLParser):
    _SKIP = frozenset({"script", "style"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


_WHITESPACE = re.compile(r"[ \t]+")


def _html_to_text(html: str) -> str:
    extractor = _TextExtractor()
    extractor.feed(html)
    extractor.close()
    lines = (_WHITESPACE.sub(" ", line).strip() for line in "".join(extractor.parts).splitlines())
    return "\n".join(line for line in lines if line)


def create_smtp_controller(handler: InboundHandler, host: str, port: int, hostname: str) -> Controller:
    """`host`/`port` is the listen address; `hostname` is the name announced in the SMTP banner."""
    return Controller(
        handler,
        hostname=host,
        port=port,
        server_hostname=hostname,
        data_size_limit=handler.max_bytes,
    )
