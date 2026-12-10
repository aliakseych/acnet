from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pytest

from acnet.application.ports import (
    DnsCheck,
    InvalidCredentials,
    MailDeliveryError,
    RelayedFile,
    UploadedFile,
    VerifiedIdentity,
)
from acnet.config import Settings, load_bot_config
from acnet.container import build_container
from acnet.infrastructure.memory import MemoryStore
from acnet.interfaces.http.app import create_app

ROOT = Path(__file__).resolve().parents[3]
BOT_TOKEN = "123:TEST-TOKEN"
WEBHOOK_SECRET = "hook-secret"
ADMIN_ID = 900
USER_ID = 42


@dataclass
class FakeNotifier:
    sent: list = field(default_factory=list)
    relayed: list = field(default_factory=list)
    by_id: list = field(default_factory=list)

    async def send(self, chat_id, text, buttons=()):
        self.sent.append((chat_id, text, buttons))

    async def relay_file(self, chat_id, file: UploadedFile, caption=None) -> RelayedFile:
        received = 0
        async for chunk in file.chunks:
            received += len(chunk)
        self.relayed.append((chat_id, file.name, received))
        return RelayedFile(name=file.name, size=received, file_id=f"fid-{file.name}")

    async def send_document_bytes(self, chat_id, name, data, caption=None):
        self.sent.append((chat_id, name, ()))

    async def send_document_by_id(self, chat_id, file_id, caption=None):
        self.by_id.append((chat_id, file_id))

    async def file_url(self, file_id):
        return f"https://files/{file_id}"


def identity(external: str = "ext-1", first: str = "Ali", last: str = "Karimov") -> VerifiedIdentity:
    return VerifiedIdentity(
        provider="emis",
        external_user_id=external,
        first_name=first,
        last_name=last,
        institution_external_id="school-7",
        institution_name="School 7",
    )


@dataclass
class FakeProvider:
    id: str = "emis"
    identity: VerifiedIdentity = field(default_factory=identity)

    async def verify(self, login, password, *, extra=None):
        if password == "wrong":
            raise InvalidCredentials()
        return self.identity


@dataclass
class FakeDns:
    result: DnsCheck = field(default_factory=lambda: DnsCheck(mx_ok=True, txt_ok=True))

    async def check(self, domain: str, *, token: str) -> DnsCheck:
        return self.result


@dataclass
class FakeMail:
    sent: list = field(default_factory=list)

    async def send(self, mail) -> None:
        if not mail.to:
            raise MailDeliveryError("no recipients")
        self.sent.append(mail)


@dataclass
class FakeDispatcher:
    fed: list = field(default_factory=list)

    async def feed_update(self, bot, update, **kwargs):
        self.fed.append(update.update_id)


def translate(locale: str, key: str, /, **params: object) -> str:
    return key


def init_data(user_id: int = USER_ID, *, auth_date: int | None = None, token: str = BOT_TOKEN) -> str:
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAE",
        "user": json.dumps({"id": user_id, "first_name": "Ali", "language_code": "ru"}, separators=(",", ":")),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


class Harness:
    def __init__(self) -> None:
        self.settings = Settings(
            bot_token=BOT_TOKEN,
            webhook_secret=WEBHOOK_SECRET,
            ADMIN_IDS=str(ADMIN_ID),
            legal_dir=ROOT / "legal",
            config_path=ROOT / "config" / "botconfig.json",
        )
        self.config = load_bot_config(self.settings.config_path)
        self.notifier = FakeNotifier()
        self.provider = FakeProvider()
        self.mail = FakeMail()
        self.dispatcher = FakeDispatcher()
        self.container = build_container(
            self.settings,
            self.config,
            MemoryStore(),
            self.notifier,
            translate,
            {"emis": self.provider},
            self.mail,
            FakeDns(),
        )
        self.app = create_app(self.container, dispatcher=self.dispatcher, bot=None)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://test")

    @staticmethod
    def auth(user_id: int = USER_ID, **kwargs) -> dict[str, str]:
        return {"Authorization": f"tma {init_data(user_id, **kwargs)}"}


@pytest.fixture
def harness() -> Harness:
    return Harness()
