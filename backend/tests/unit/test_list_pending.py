"""Container.list_pending: one admin work item per pending entity type."""

from __future__ import annotations

from acnet.application.ports import VerifiedIdentity
from acnet.domain.mailbox import MailboxKind
from tests.http.conftest import ADMIN_ID, Harness, identity


async def test_list_pending_returns_one_item_for_each_pending_type():
    h = Harness()
    c = h.container

    # Institution school-7 is verified and approved; user 43 joins it, so transfers and mailboxes stay on it.
    h.provider.identity = identity(external="ext-1")
    await c.verify_user(42, provider="emis", login="ali", password="pw", hemis_university=None)
    user = await c.store.users.get_by_telegram_id(42)
    await c.set_institution_domain(ADMIN_ID, user.institution_id, "school7")
    owned = (await c.request_mailbox(42, kind=MailboxKind.PERSONAL, local_part=None, message=None)).mailbox

    await c.request_mailbox(42, kind=MailboxKind.CUSTOM, local_part="counselor", message=None)

    h.provider.identity = identity(external="ext-2")
    await c.verify_user(43, provider="emis", login="ali2", password="pw", hemis_university=None)
    transfer = (await c.request_mailbox(43, kind=MailboxKind.PERSONAL, local_part=None, message=None)).transfer

    h.provider.identity = VerifiedIdentity(
        provider="emis",
        external_user_id="ext-3",
        first_name="Dilshod",
        last_name="Ergashev",
        institution_external_id="school-9",
        institution_name="School 9",
    )
    await c.verify_user(44, provider="emis", login="dil", password="pw", hemis_university=None)

    await c.submit_outbound(42, mailbox_id=owned.id, to="dean@example.com", subject="Hi", body="b")

    domain = await c.add_custom_domain(42, domain="example.edu.uz", scope="personal")
    await c.check_custom_domain(42, domain.id)

    items = await c.list_pending()

    assert transfer is not None
    assert sorted(item.entity for item in items) == ["dom", "inst", "mbx", "out", "trf"]
