"""MIME construction for outbound mail."""

from __future__ import annotations

import mimetypes
from collections.abc import Sequence
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from acnet.application.ports import OutgoingMail


def build_message(mail: OutgoingMail, attachments: Sequence[tuple[str, bytes]]) -> EmailMessage:
    """Plain-text letter with the given (name, bytes) attachments. Attachment bytes are opaque."""
    domain = mail.sender.rsplit("@", 1)[1]
    msg = EmailMessage()
    msg["From"] = formataddr((mail.sender_name, mail.sender))
    msg["To"] = ", ".join(mail.to)
    msg["Subject"] = mail.subject
    msg["Date"] = formatdate(localtime=False, usegmt=True)
    msg["Message-ID"] = make_msgid(domain=domain)
    msg.set_content(mail.body, charset="utf-8")

    for name, data in attachments:
        ctype, _ = mimetypes.guess_type(name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return msg
