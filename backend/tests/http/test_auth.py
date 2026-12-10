from __future__ import annotations

import time

from tests.http.conftest import BOT_TOKEN, USER_ID, Harness, init_data


async def test_missing_authorization_is_rejected(harness: Harness):
    async with harness.client() as client:
        response = await client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_forged_init_data_is_rejected(harness: Harness):
    forged = init_data(USER_ID, token="999:OTHER-TOKEN")
    async with harness.client() as client:
        response = await client.get("/api/v1/me", headers={"Authorization": f"tma {forged}"})
    assert response.status_code == 401


async def test_stale_init_data_is_rejected(harness: Harness):
    stale = init_data(USER_ID, auth_date=int(time.time()) - 2 * 86400, token=BOT_TOKEN)
    async with harness.client() as client:
        response = await client.get("/api/v1/me", headers={"Authorization": f"tma {stale}"})
    assert response.status_code == 401


async def test_valid_init_data_creates_user_with_telegram_locale(harness: Harness):
    async with harness.client() as client:
        response = await client.get("/api/v1/me", headers=harness.auth())
    assert response.status_code == 200
    body = response.json()
    assert body["locale"] == "ru"
    assert body["verified"] is False
    assert body["institution"] is None
