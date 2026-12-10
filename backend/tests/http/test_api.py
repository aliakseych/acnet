from __future__ import annotations

from tests.http.conftest import ADMIN_ID, Harness, identity

VERIFY = {"provider": "emis", "login": "ali", "password": "pw"}


async def _verified(harness: Harness, client, user_id: int = 42) -> dict:
    response = await client.post("/api/v1/verify", json=VERIFY, headers=harness.auth(user_id))
    assert response.status_code == 200, response.text
    return response.json()


async def _open_institution(harness: Harness, client, user_id: int = 42, slug: str = "school7") -> None:
    me = (await client.get("/api/v1/me", headers=harness.auth(user_id))).json()
    await harness.container.set_institution_domain(ADMIN_ID, me["institution"]["id"], slug)


async def test_verify_links_institution_and_reports_status(harness: Harness):
    async with harness.client() as client:
        body = await _verified(harness, client)
    assert body["verified"] is True
    assert body["institution"]["name"] == "School 7"
    assert body["institution"]["status"] == "pending"


async def test_wrong_password_is_422_with_code(harness: Harness):
    async with harness.client() as client:
        response = await client.post(
            "/api/v1/verify",
            json={**VERIFY, "password": "wrong"},
            headers=harness.auth(),
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_credentials"


async def test_personal_mailbox_is_created_active_on_institution_domain(harness: Harness):
    async with harness.client() as client:
        await _verified(harness, client)
        await _open_institution(harness, client)
        response = await client.post(
            "/api/v1/mailboxes", json={"kind": "personal"}, headers=harness.auth()
        )
        assert response.status_code == 200, response.text
        mailbox = response.json()["mailbox"]
        assert mailbox["address"] == "ali.karimov@school7.acnet.uz"
        assert mailbox["status"] == "active"

        listed = (await client.get("/api/v1/mailboxes", headers=harness.auth())).json()
    assert [m["id"] for m in listed] == [mailbox["id"]]


async def test_taken_address_opens_transfer_for_current_owner(harness: Harness):
    async with harness.client() as client:
        await _verified(harness, client, user_id=42)
        await _open_institution(harness, client, user_id=42)
        await client.post("/api/v1/mailboxes", json={"kind": "personal"}, headers=harness.auth(42))

        harness.provider.identity = identity(external="ext-2")
        await _verified(harness, client, user_id=43)
        response = await client.post(
            "/api/v1/mailboxes", json={"kind": "personal"}, headers=harness.auth(43)
        )
        assert response.status_code == 200, response.text
        transfer = response.json()["transfer"]
        assert transfer["status"] == "pending"
        assert transfer["direction"] == "outgoing"

        owner_view = (await client.get("/api/v1/transfers", headers=harness.auth(42))).json()
    assert [t["id"] for t in owner_view] == [transfer["id"]]
    assert owner_view[0]["direction"] == "incoming"


async def test_outbound_streams_files_to_first_admin_and_lists_request(harness: Harness):
    async with harness.client() as client:
        await _verified(harness, client)
        await _open_institution(harness, client)
        mailbox = (
            await client.post("/api/v1/mailboxes", json={"kind": "personal"}, headers=harness.auth())
        ).json()["mailbox"]

        response = await client.post(
            "/api/v1/outbound",
            data={"mailbox_id": mailbox["id"], "to": "dean@example.com", "subject": "Hi", "body": "Body"},
            files=[("files", ("report.pdf", b"%PDF-1.4 fake", "application/pdf"))],
            headers=harness.auth(),
        )
        assert response.status_code == 200, response.text
        body = response.json()
        listed = (await client.get("/api/v1/outbound", headers=harness.auth())).json()

    assert body["status"] == "pending"
    assert body["files"] == [{"name": "report.pdf", "size": len(b"%PDF-1.4 fake")}]
    assert harness.notifier.relayed == [(ADMIN_ID, "report.pdf", len(b"%PDF-1.4 fake"))]
    assert [item["id"] for item in listed] == [body["id"]]


async def test_domain_add_then_check_moves_to_admin_review(harness: Harness):
    async with harness.client() as client:
        await _verified(harness, client)
        created = await client.post(
            "/api/v1/domains",
            json={"domain": "example.edu.uz", "scope": "personal"},
            headers=harness.auth(),
        )
        assert created.status_code == 200, created.text
        domain = created.json()
        assert {record["type"] for record in domain["records"]} == {"MX", "TXT"}

        checked = await client.post(f"/api/v1/domains/{domain['id']}/check", headers=harness.auth())
    assert checked.status_code == 200, checked.text
    assert checked.json()["status"] == "pending_admin"
