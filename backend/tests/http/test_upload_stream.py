"""POST /api/v1/outbound streams multipart files to the relay without touching temp files."""

from __future__ import annotations

import tempfile
from dataclasses import replace

from acnet.config import Settings
from acnet.container import build_container
from acnet.infrastructure.memory import MemoryStore
from acnet.interfaces.http.app import create_app
from tests.http.conftest import ADMIN_ID, BOT_TOKEN, FakeDns, Harness, ROOT, WEBHOOK_SECRET, translate

VERIFY = {"provider": "emis", "login": "ali", "password": "pw"}
BOUNDARY = "acnetBoundary"


def _build(*, limit: int | None = None, admin_ids: tuple[int, ...] = (ADMIN_ID,)) -> Harness:
    h = Harness()
    settings = Settings(
        _env_file=None,
        bot_token=BOT_TOKEN,
        webhook_secret=WEBHOOK_SECRET,
        ADMIN_IDS=",".join(str(a) for a in admin_ids),
        legal_dir=ROOT / "legal",
        config_path=ROOT / "config" / "botconfig.json",
    )
    config = h.config.model_copy(deep=True)
    if limit is not None:
        config.limits.outbound_max_bytes = limit
    h.settings = settings
    h.container = build_container(
        settings, config, MemoryStore(), h.notifier, translate, {"emis": h.provider}, h.mail, FakeDns()
    )
    h.app = create_app(h.container, dispatcher=h.dispatcher, bot=None)
    return h


def _multipart(parts: list[tuple[str, bytes, str | None]]) -> bytes:
    out = b""
    for name, data, filename in parts:
        disposition = f'form-data; name="{name}"'
        if filename is not None:
            disposition += f'; filename="{filename}"'
        out += f"--{BOUNDARY}\r\nContent-Disposition: {disposition}\r\n".encode()
        if filename is not None:
            out += b"Content-Type: application/octet-stream\r\n"
        out += b"\r\n" + data + b"\r\n"
    return out + f"--{BOUNDARY}--\r\n".encode()


def _text_fields(mailbox_id: str) -> list[tuple[str, bytes, str | None]]:
    return [
        ("mailbox_id", mailbox_id.encode(), None),
        ("to", b"dean@example.com", None),
        ("subject", b"Report", None),
        ("body", b"Body", None),
    ]


def _post(client, h: Harness, body: bytes):
    return client.post(
        "/api/v1/outbound",
        content=body,
        headers={**h.auth(), "Content-Type": f"multipart/form-data; boundary={BOUNDARY}"},
    )


async def _mailbox(h: Harness, client) -> str:
    assert (await client.post("/api/v1/verify", json=VERIFY, headers=h.auth())).status_code == 200
    me = (await client.get("/api/v1/me", headers=h.auth())).json()
    await h.container.set_institution_domain(ADMIN_ID, me["institution"]["id"], "school7")
    response = await client.post("/api/v1/mailboxes", json={"kind": "personal"}, headers=h.auth())
    return response.json()["mailbox"]["id"]


async def test_large_file_streams_in_chunks_without_temp_files(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("upload was spooled to a temporary file")

    monkeypatch.setattr(tempfile, "SpooledTemporaryFile", forbidden)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", forbidden)
    monkeypatch.setattr(tempfile, "mkstemp", forbidden)

    h = _build()
    chunk_counts: list[int] = []
    relay = h.notifier.relay_file

    async def counting_relay(chat_id, file, caption=None):
        counter = {"n": 0}

        async def tap():
            async for piece in file.chunks:
                counter["n"] += 1
                yield piece

        result = await relay(chat_id, replace(file, chunks=tap()), caption)
        chunk_counts.append(counter["n"])
        return result

    h.notifier.relay_file = counting_relay
    payload = b"x" * 3_000_000
    async with h.client() as client:
        mailbox_id = await _mailbox(h, client)
        body = _multipart(_text_fields(mailbox_id) + [("files", payload, "big.bin")])
        response = await _post(client, h, body)

    assert response.status_code == 200, response.text
    assert h.notifier.relayed == [(ADMIN_ID, "big.bin", len(payload))]
    assert chunk_counts[0] > 1


async def test_file_before_text_fields_is_rejected_422():
    h = _build()
    async with h.client() as client:
        mailbox_id = await _mailbox(h, client)
        body = _multipart([("files", b"data", "a.pdf")] + _text_fields(mailbox_id))
        response = await _post(client, h, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "invalid_multipart"
    assert h.notifier.relayed == []


async def test_size_limit_hit_mid_stream_aborts_without_storing_and_alerts_admins():
    h = _build(limit=1_000_000)
    async with h.client() as client:
        mailbox_id = await _mailbox(h, client)
        body = _multipart(_text_fields(mailbox_id) + [("files", b"y" * 1_500_000, "huge.bin")])
        response = await _post(client, h, body)

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "file_too_large"
    assert await h.container.store.outbound.list_pending() == []
    assert any(chat == ADMIN_ID and text == "admin.outbound_aborted" for chat, text, _ in h.notifier.sent)
