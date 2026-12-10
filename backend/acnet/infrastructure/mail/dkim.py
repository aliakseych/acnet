"""DKIM signing (relaxed/relaxed, rsa-sha256) for outbound messages."""

from __future__ import annotations

import dkim

SIGNED_HEADERS = [
    b"from",
    b"to",
    b"subject",
    b"date",
    b"message-id",
    b"mime-version",
    b"content-type",
    b"content-transfer-encoding",
]


def sign_message(raw: bytes, *, domain: str, selector: str, private_key_pem: bytes) -> bytes:
    """Prepend a DKIM-Signature header. `raw` must use CRLF line endings (email.policy.SMTP)."""
    signature = dkim.sign(
        raw,
        selector.encode("ascii"),
        domain.encode("ascii"),
        private_key_pem,
        include_headers=SIGNED_HEADERS,
        canonicalize=(b"relaxed", b"relaxed"),
    )
    return signature + raw
