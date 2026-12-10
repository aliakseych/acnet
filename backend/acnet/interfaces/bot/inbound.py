"""Relays inbound mail to the recipient's Telegram chat in their locale."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from acnet.interfaces.smtp.handler import ParsedInbound

if TYPE_CHECKING:
    from acnet.container import Container

TEXT_LIMIT = 4000
SUBJECT_LIMIT = 200

Deliver = Callable[[int, ParsedInbound], Awaitable[None]]


def format_inbound(translate, locale: str, mail: ParsedInbound) -> str:
    if not mail.text.strip():
        body = translate(locale, "inbound.empty_body")
    elif len(mail.text) > TEXT_LIMIT:
        body = mail.text[:TEXT_LIMIT] + "\n\n" + translate(locale, "inbound.truncated", limit=TEXT_LIMIT)
    else:
        body = mail.text
    subject = mail.subject[:SUBJECT_LIMIT] or translate(locale, "inbound.no_subject")
    return translate(locale, "inbound.message", sender=mail.sender, to=mail.to, subject=subject, text=body)


def make_deliver(container: Container) -> Deliver:
    async def deliver(chat_id: int, mail: ParsedInbound) -> None:
        user = await container.store.users.get_by_telegram_id(chat_id)
        locale = user.locale if user is not None else container.config.default_language
        await container.notifier.send(chat_id, format_inbound(container.translator, locale, mail))
        for name, data in mail.attachments:
            await container.notifier.send_document_bytes(chat_id, name, data)

    return deliver
