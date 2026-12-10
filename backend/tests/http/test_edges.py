from __future__ import annotations

from tests.http.conftest import ADMIN_ID, WEBHOOK_SECRET, Harness


async def test_webhook_rejects_missing_or_wrong_secret(harness: Harness):
    async with harness.client() as client:
        missing = await client.post("/api/v1/telegram/webhook", json={"update_id": 1})
        wrong = await client.post(
            "/api/v1/telegram/webhook",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": "nope"},
        )
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert harness.dispatcher.fed == []


async def test_webhook_feeds_update_to_dispatcher(harness: Harness):
    async with harness.client() as client:
        response = await client.post(
            "/api/v1/telegram/webhook",
            json={"update_id": 7},
            headers={"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET},
        )
    assert response.status_code == 200
    assert harness.dispatcher.fed == [7]


async def test_tls_ask_allows_only_known_active_hosts(harness: Harness):
    async with harness.client() as client:
        root = await client.get("/api/v1/internal/tls-ask", params={"domain": "acnet.uz"})
        unknown = await client.get("/api/v1/internal/tls-ask", params={"domain": "evil.example.com"})
        await client.post("/api/v1/verify", json={"provider": "emis", "login": "a", "password": "p"}, headers=harness.auth())
        me = (await client.get("/api/v1/me", headers=harness.auth())).json()
        await harness.container.set_institution_domain(ADMIN_ID, me["institution"]["id"], "school7")
        institution = await client.get("/api/v1/internal/tls-ask", params={"domain": "school7.acnet.uz"})
    assert root.status_code == 200
    assert unknown.status_code == 404
    assert institution.status_code == 200


async def test_config_is_public_and_legal_falls_back_to_default_language(harness: Harness):
    async with harness.client() as client:
        config = await client.get("/api/v1/config")
        legal = await client.get("/api/v1/legal/tos", params={"lang": "ru"})
        missing_doc = await client.get("/api/v1/legal/unknown")
    assert config.status_code == 200
    assert config.json()["brand"]["name"] == harness.config.brand.name
    assert legal.status_code == 200
    assert legal.json()["lang"] == "ru"
    assert legal.json()["markdown"].strip()
    assert missing_doc.status_code == 422
