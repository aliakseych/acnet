"""Outbound fan-out: the first admin receives the bytes, every other admin gets the same Telegram file_id."""

from __future__ import annotations

import pytest

from acnet.application.institutions import SetInstitutionDomain
from acnet.application.mailboxes import RequestMailbox
from acnet.application.outbound import SubmitOutbound
from acnet.application.ports import UploadedFile
from acnet.application.users import VerifyUser
from acnet.domain.mailbox import MailboxKind
from tests.unit.application.conftest import ADMIN_2_ID, ADMIN_ID, World


@pytest.fixture
def two_admins() -> World:
    return World(admin_ids=(ADMIN_ID, ADMIN_2_ID))


async def _chunks(data: bytes):
    yield data


async def _ready_mailbox(world: World):
    await VerifyUser(world.deps)(1, provider="emis", login="ali", password="pw", hemis_university=None)
    user = await world.store.users.get_by_telegram_id(1)
    await SetInstitutionDomain(world.deps)(ADMIN_ID, user.institution_id, "school7")
    result = await RequestMailbox(world.deps)(1, kind=MailboxKind.PERSONAL, local_part=None, message=None)
    return result.mailbox


async def test_second_admin_gets_send_document_by_id_for_every_file(two_admins: World):
    world = two_admins
    mailbox = await _ready_mailbox(world)
    files = [
        UploadedFile(name="a.pdf", size=3, chunks=_chunks(b"aaa")),
        UploadedFile(name="b.pdf", size=3, chunks=_chunks(b"bbb")),
    ]

    request = await SubmitOutbound(world.deps)(
        1, mailbox_id=mailbox.id, to="x@example.com", subject="s", body="b", files=files
    )

    assert [f.file_id for f in request.files] == ["fid-a.pdf", "fid-b.pdf"]
    by_id = [(chat, file_id) for chat, file_id, *_ in world.notifier.by_id]
    assert by_id == [(ADMIN_2_ID, "fid-a.pdf"), (ADMIN_2_ID, "fid-b.pdf")]
