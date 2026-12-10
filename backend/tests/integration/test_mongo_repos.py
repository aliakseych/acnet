"""Mongo repositories against a real server. Skipped unless MONGO_URL is set."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError

from acnet.domain.custom_domain import CustomDomain, CustomDomainStatus, DomainScope
from acnet.domain.mailbox import Mailbox, MailboxKind, MailboxStatus
from acnet.infrastructure.mongo.repos import MongoStore

MONGO_URL = os.environ.get("MONGO_URL")

pytestmark = pytest.mark.skipif(not MONGO_URL, reason="MONGO_URL not set")

NOW = datetime(2025, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
async def store() -> AsyncIterator[MongoStore]:
    client = AsyncMongoClient(MONGO_URL)
    name = f"acnet_test_{uuid.uuid4().hex[:12]}"
    try:
        db_store = MongoStore(client[name])
        await db_store.ensure_indexes()
        yield db_store
    finally:
        await client.drop_database(name)
        await client.close()


def _mailbox(mid: str, *, institution: str = "inst-1", domain: str | None = "school7.acnet.uz",
             status: MailboxStatus = MailboxStatus.ACTIVE, local: str = "info") -> Mailbox:
    return Mailbox(
        id=mid,
        owner_id=f"user-{mid}",
        institution_id=institution,
        local_part=local,
        kind=MailboxKind.CUSTOM,
        status=status,
        created_at=NOW,
        domain=domain,
    )


def _domain(did: str, domain: str, status: CustomDomainStatus = CustomDomainStatus.PENDING_DNS) -> CustomDomain:
    return CustomDomain(
        id=did,
        owner_id="user-1",
        domain=domain,
        scope=DomainScope.PERSONAL,
        token="tok",
        created_at=NOW,
        status=status,
        institution_id=None,
    )


async def test_mailbox_round_trip(store: MongoStore):
    await store.mailboxes.save(_mailbox("mb-1"))
    found = await store.mailboxes.find_by_address("info", "school7.acnet.uz")
    assert found is not None and found.id == "mb-1"


async def test_duplicate_active_address_is_rejected(store: MongoStore):
    await store.mailboxes.save(_mailbox("mb-1", institution="inst-1"))
    with pytest.raises(DuplicateKeyError):
        await store.mailboxes.save(_mailbox("mb-2", institution="inst-2"))


async def test_duplicate_open_local_part_per_institution_is_rejected(store: MongoStore):
    await store.mailboxes.save(_mailbox("mb-1", domain=None, status=MailboxStatus.PENDING_DOMAIN))
    with pytest.raises(DuplicateKeyError):
        await store.mailboxes.save(_mailbox("mb-2", domain=None, status=MailboxStatus.PENDING_ADMIN))


async def test_denied_mailbox_does_not_block_its_local_part(store: MongoStore):
    await store.mailboxes.save(_mailbox("mb-1", domain=None, status=MailboxStatus.DENIED))
    await store.mailboxes.save(_mailbox("mb-2", domain=None, status=MailboxStatus.PENDING_ADMIN))
    assert (await store.mailboxes.find_open("inst-1", "info")).id == "mb-2"


async def test_duplicate_open_custom_domain_is_rejected(store: MongoStore):
    await store.custom_domains.save(_domain("cd-1", "mail.example.org"))
    with pytest.raises(DuplicateKeyError):
        await store.custom_domains.save(_domain("cd-2", "mail.example.org", CustomDomainStatus.PENDING_ADMIN))


async def test_rejected_custom_domain_can_be_requested_again(store: MongoStore):
    await store.custom_domains.save(_domain("cd-1", "mail.example.org", CustomDomainStatus.REJECTED))
    await store.custom_domains.save(_domain("cd-2", "mail.example.org"))
    found = await store.custom_domains.find_open_by_domain("mail.example.org")
    assert found is not None and found.id == "cd-2"
