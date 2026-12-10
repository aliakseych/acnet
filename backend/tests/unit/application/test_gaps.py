from __future__ import annotations

import dataclasses

import pytest

from acnet.application.domains import AddCustomDomain, CheckCustomDomain, DecideCustomDomain
from acnet.application.institutions import RejectInstitution, SetInstitutionDomain
from acnet.application.mailboxes import (
    DecideMailbox,
    DecideTransfer,
    RequestMailbox,
    RespondTransfer,
    ResolveRecipient,
)
from acnet.application.outbound import DecideOutbound, SubmitOutbound
from acnet.application.ports import UploadedFile, VerifiedIdentity
from acnet.application.users import UpdateProfile, VerifyUser
from acnet.domain.custom_domain import CustomDomainStatus
from acnet.domain.errors import AlreadyDecided, Forbidden, InvalidState, NoAdminConfigured, ValidationFailed
from acnet.domain.institution import InstitutionStatus
from acnet.domain.mailbox import MailboxStatus
from acnet.domain.names import Name
from acnet.domain.outbound import OutboundStatus
from acnet.domain.transfer import TransferStatus
from tests.unit.application.conftest import ADMIN_2_ID, ADMIN_ID, ROOT, World


async def _verify(world: World, tg: int) -> None:
    await VerifyUser(world.deps)(tg, provider="emis", login="l", password="p")


async def _approved_institution(world: World, slug: str = "school7") -> str:
    await _verify(world, 1)
    inst = next(iter(world.store.institutions.items.values()))
    await SetInstitutionDomain(world.deps)(ADMIN_ID, inst.id, slug)
    return inst.id


async def _custom_active(world: World, tg: int, local: str):
    mb = (await RequestMailbox(world.deps)(tg, kind="custom", local_part=local)).mailbox
    return await DecideMailbox(world.deps)(ADMIN_ID, mb.id, approve=True)


async def _upload(name: str, size: int) -> UploadedFile:
    async def chunks():
        yield b""

    return UploadedFile(name=name, size=size, chunks=chunks())


async def _active_domain(world: World, tg: int, domain: str, scope: str, admin: int = ADMIN_ID):
    record = await AddCustomDomain(world.deps)(tg, domain=domain, scope=scope)
    await CheckCustomDomain(world.deps)(tg, record.id)
    return await DecideCustomDomain(world.deps)(admin, record.id, approve=True)


# 1. Custom-domain routing


async def test_resolve_routes_institution_custom_domain_to_institution_mailbox(world: World):
    await _approved_institution(world)
    await _custom_active(world, 1, "info")
    record = await _active_domain(world, 1, "mail.school.org", "institution")
    assert record.status is CustomDomainStatus.ACTIVE

    found = await ResolveRecipient(world.deps)("INFO@mail.school.org")
    assert found is not None
    assert found.owner_telegram_id == 1
    assert found.mailbox is not None and found.mailbox.address == f"info@school7.{ROOT}"
    assert await ResolveRecipient(world.deps)("nobody@mail.school.org") is None


async def test_resolve_ignores_pending_custom_domain(world: World):
    await _approved_institution(world)
    await _custom_active(world, 1, "info")
    record = await AddCustomDomain(world.deps)(1, domain="mail.school.org", scope="institution")
    await CheckCustomDomain(world.deps)(1, record.id)
    assert await ResolveRecipient(world.deps)("info@mail.school.org") is None


async def test_resolve_routes_personal_custom_domain_to_owner(world: World):
    await _verify(world, 1)
    await _active_domain(world, 1, "me.example.org", "personal")
    found = await ResolveRecipient(world.deps)("anything@me.example.org")
    assert found is not None
    assert found.owner_telegram_id == 1
    assert found.mailbox is None


async def test_resolve_rejected_personal_domain_is_unrouted(world: World):
    await _verify(world, 1)
    record = await AddCustomDomain(world.deps)(1, domain="no.example.org", scope="personal")
    await CheckCustomDomain(world.deps)(1, record.id)
    await DecideCustomDomain(world.deps)(ADMIN_ID, record.id, approve=False)
    assert await ResolveRecipient(world.deps)("x@no.example.org") is None


# 2. Admin fan-out and first-decision-wins


@pytest.fixture
def two_admins() -> World:
    return World(admin_ids=(ADMIN_ID, ADMIN_2_ID))


async def _outbound_ready(world: World):
    await _approved_institution(world)
    return await _custom_active(world, 1, "info")


async def test_outbound_relays_file_once_and_announces_to_every_admin(two_admins: World):
    world = two_admins
    mb = await _outbound_ready(world)
    seen: list[dict] = []

    def recording(locale, key, /, **params):
        seen.append({"key": key, **params})
        return key

    world.deps = dataclasses.replace(world.deps, translate=recording)
    f = await _upload("a.pdf", 10)
    req = await SubmitOutbound(world.deps)(1, mailbox_id=mb.id, to="x@example.com", subject="s", body="b", files=[f])

    assert world.notifier.relayed == [(ADMIN_ID, "a.pdf")]
    announced = {chat for chat, text, _ in world.notifier.sent if text == "admin.outbound_request"}
    assert announced == {ADMIN_ID, ADMIN_2_ID}
    request_params = [p for p in seen if p["key"] == "admin.outbound_request"]
    assert request_params and all(p["file_ids"] == "fid-a.pdf" for p in request_params)
    assert req.files[0].file_id == "fid-a.pdf"


async def test_second_admin_decision_reports_already_decided(two_admins: World):
    world = two_admins
    mb = await _outbound_ready(world)
    req = await SubmitOutbound(world.deps)(1, mailbox_id=mb.id, to="x@example.com", subject="s", body="b")
    done = await DecideOutbound(world.deps)(ADMIN_2_ID, req.id, approve=True)
    assert done.status is OutboundStatus.SENT
    with pytest.raises(AlreadyDecided):
        await DecideOutbound(world.deps)(ADMIN_ID, req.id, approve=False)
    with pytest.raises(AlreadyDecided):
        await DecideOutbound(world.deps)(ADMIN_ID, req.id, approve=True)
    assert len(world.mail.sent) == 1


async def test_deny_then_approve_is_already_decided(two_admins: World):
    world = two_admins
    mb = await _outbound_ready(world)
    req = await SubmitOutbound(world.deps)(1, mailbox_id=mb.id, to="x@example.com", subject="s", body="b")
    await DecideOutbound(world.deps)(ADMIN_ID, req.id, approve=False)
    with pytest.raises(AlreadyDecided):
        await DecideOutbound(world.deps)(ADMIN_2_ID, req.id, approve=True)
    assert world.mail.sent == []


async def test_second_mailbox_decision_is_already_decided(two_admins: World):
    world = two_admins
    await _approved_institution(world)
    mb = (await RequestMailbox(world.deps)(1, kind="custom", local_part="team")).mailbox
    await DecideMailbox(world.deps)(ADMIN_2_ID, mb.id, approve=True)
    with pytest.raises(AlreadyDecided):
        await DecideMailbox(world.deps)(ADMIN_ID, mb.id, approve=False)


async def test_second_transfer_decision_is_already_decided(two_admins: World):
    world = two_admins
    await _approved_institution(world)
    await _custom_active(world, 1, "team")
    await VerifyUser(world.deps)(2, provider="emis", login="l", password="p")
    transfer = (await RequestMailbox(world.deps)(2, kind="custom", local_part="team")).transfer
    await RespondTransfer(world.deps)(1, transfer.id, accept=True)
    await DecideTransfer(world.deps)(ADMIN_2_ID, transfer.id, approve=True)
    with pytest.raises(AlreadyDecided):
        await DecideTransfer(world.deps)(ADMIN_ID, transfer.id, approve=False)


# 3. Typed no-admin error


async def test_outbound_without_admin_raises_typed_error():
    world = World()
    await _approved_institution(world)
    mb = await _custom_active(world, 1, "info")
    world.deps = dataclasses.replace(world.deps, admin_ids=())
    with pytest.raises(NoAdminConfigured) as exc:
        await SubmitOutbound(world.deps)(1, mailbox_id=mb.id, to="x@example.com", subject="s", body="b")
    assert exc.value.code == "no_admin_configured"
    assert world.notifier.relayed == []


# 4. HEMIS university validation


class _RecordingProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def verify(self, login, password, *, extra=None):
        self.calls += 1
        return VerifiedIdentity(
            provider="hemis",
            external_user_id="h-1",
            first_name="Ali",
            last_name="Karimov",
            institution_external_id="uni-1",
            institution_name="Uni",
        )


async def test_hemis_requires_university(world: World):
    provider = _RecordingProvider()
    world.deps = dataclasses.replace(world.deps, identity_providers={"hemis": provider})
    for university in (None, "", "   "):
        with pytest.raises(ValidationFailed) as exc:
            await VerifyUser(world.deps)(1, provider="hemis", login="l", password="p", hemis_university=university)
        assert exc.value.code == "hemis_university_required"
    assert provider.calls == 0


async def test_hemis_with_university_verifies(world: World):
    provider = _RecordingProvider()
    world.deps = dataclasses.replace(world.deps, identity_providers={"hemis": provider})
    user = await VerifyUser(world.deps)(1, provider="hemis", login="l", password="p", hemis_university="tuit")
    assert user.verified and provider.calls == 1


# 5. Owner decline, admin deny, display-name flow, pending_domain activation


async def test_owner_decline_closes_transfer_and_notifies_requester(world: World):
    await _approved_institution(world)
    owner_mb = await _custom_active(world, 1, "team")
    await VerifyUser(world.deps)(2, provider="emis", login="l", password="p")
    transfer = (await RequestMailbox(world.deps)(2, kind="custom", local_part="team")).transfer
    await RespondTransfer(world.deps)(1, transfer.id, accept=False)

    stored = world.store.transfers.items[transfer.id]
    assert stored.status is TransferStatus.DENIED
    assert any(text == "transfer.denied" for _, text, _ in world.notifier.sent)
    with pytest.raises(AlreadyDecided):
        await RespondTransfer(world.deps)(1, transfer.id, accept=True)
    with pytest.raises(AlreadyDecided):
        await DecideTransfer(world.deps)(ADMIN_ID, transfer.id, approve=True)
    assert world.store.mailboxes.items[owner_mb.id].owner_id == (await world.store.users.get_by_telegram_id(1)).id


async def test_admin_rejected_institution_blocks_mailbox_requests(world: World):
    await _verify(world, 1)
    inst = next(iter(world.store.institutions.items.values()))
    await RejectInstitution(world.deps)(ADMIN_ID, inst.id)
    assert world.store.institutions.items[inst.id].status is InstitutionStatus.REJECTED
    with pytest.raises(Forbidden) as exc:
        await RequestMailbox(world.deps)(1, kind="personal")
    assert exc.value.code == "institution_rejected"
    with pytest.raises(InvalidState):
        await SetInstitutionDomain(world.deps)(ADMIN_ID, inst.id, "school7")


async def test_display_name_change_goes_pending_admin_then_approved(world: World):
    await _approved_institution(world)
    await UpdateProfile(world.deps)(1, display_name=Name(first="Alisher", last="Karimov"))
    result = await RequestMailbox(world.deps)(1, kind="personal")
    assert result.mailbox.status is MailboxStatus.PENDING_ADMIN
    assert await ResolveRecipient(world.deps)(f"alisher.karimov@school7.{ROOT}") is None

    approved = await DecideMailbox(world.deps)(ADMIN_ID, result.mailbox.id, approve=True)
    assert approved.status is MailboxStatus.ACTIVE
    found = await ResolveRecipient(world.deps)(f"alisher.karimov@school7.{ROOT}")
    assert found is not None and found.owner_telegram_id == 1


async def test_personal_mailbox_pending_domain_activates_on_set_domain(world: World):
    await _verify(world, 1)
    inst = next(iter(world.store.institutions.items.values()))
    result = await RequestMailbox(world.deps)(1, kind="personal")
    assert result.mailbox.status is MailboxStatus.PENDING_DOMAIN
    assert result.mailbox.address is None
    assert await ResolveRecipient(world.deps)(f"ali.karimov@school7.{ROOT}") is None

    await SetInstitutionDomain(world.deps)(ADMIN_ID, inst.id, "school7")
    active = world.store.mailboxes.items[result.mailbox.id]
    assert active.status is MailboxStatus.ACTIVE
    assert active.address == f"ali.karimov@school7.{ROOT}"
