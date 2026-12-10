"""Ports (frozen contract). Infrastructure implements these; application depends only on them."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Protocol


class InvalidCredentials(Exception):
    """Provider rejected login/password."""


class ProviderUnavailable(Exception):
    """Provider unreachable or returned an unexpected response."""


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    provider: str  # "emis" | "kundalik" | "hemis"
    external_user_id: str
    first_name: str
    last_name: str
    institution_external_id: str
    institution_name: str
    role: str | None = None  # "student" | "teacher" | ... when the provider says


class IdentityProvider(Protocol):
    id: str

    async def verify(self, login: str, password: str, *, extra: dict[str, str] | None = None) -> VerifiedIdentity:
        """Log in, read the profile (getme), return identity. Never persist or log credentials."""


@dataclass(frozen=True, slots=True)
class OutgoingFile:
    name: str
    url: str  # Bot API file link, fetched at send time
    size: int


@dataclass(frozen=True, slots=True)
class OutgoingMail:
    sender: str  # full address
    sender_name: str
    to: Sequence[str]
    subject: str
    body: str
    files: Sequence[OutgoingFile] = field(default_factory=tuple)


class MailSender(Protocol):
    async def send(self, mail: OutgoingMail) -> None:
        """Deliver directly to recipient MX with DKIM. Raises MailDeliveryError."""


class MailDeliveryError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class DnsCheck:
    mx_ok: bool
    txt_ok: bool


class DnsVerifier(Protocol):
    async def check(self, domain: str, *, token: str) -> DnsCheck:
        """MX must point to config mx host; TXT `_acnet.<domain>` must equal `acnet-verify=<token>`."""


@dataclass(frozen=True, slots=True)
class UploadedFile:
    name: str
    size: int
    chunks: AsyncIterator[bytes]


@dataclass(frozen=True, slots=True)
class RelayedFile:
    name: str
    size: int
    file_id: str


@dataclass(frozen=True, slots=True)
class Button:
    text: str
    callback_data: str | None = None
    url: str | None = None


class Notifier(Protocol):
    """Telegram side effects used by use cases. Text is already localized by the caller."""

    async def send(self, chat_id: int, text: str, buttons: Sequence[Sequence[Button]] = ()) -> None: ...

    async def relay_file(self, chat_id: int, file: UploadedFile, caption: str | None = None) -> RelayedFile:
        """Stream bytes to sendDocument without reading/storing them; return Telegram file_id."""

    async def send_document_bytes(self, chat_id: int, name: str, data: bytes, caption: str | None = None) -> None: ...

    async def file_url(self, file_id: str) -> str: ...

    async def send_document_by_id(self, chat_id: int, file_id: str, caption: str | None = None) -> None:
        """Re-send an already relayed Telegram file by file_id (no download, no parsing)."""


class Translator(Protocol):
    def __call__(self, locale: str, key: str, /, **params: object) -> str: ...
