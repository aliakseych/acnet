from __future__ import annotations

import pytest

from acnet.domain.errors import AlreadyDecided, Conflict, Forbidden, NotFound, ValidationFailed
from acnet.interfaces.bot.admin import PendingItem, apply_decision, parse_callback, render_pending, set_domain
from tests.bot.conftest import ADMIN_ID, Recorder, make_container

OWNER_ID = 555


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ("inst:setdomain:i1", ("inst", "setdomain", "i1")),
        ("mbx:approve:m1", ("mbx", "approve", "m1")),
        ("trf:accept:t1", ("trf", "accept", "t1")),
        ("out:deny:o1", ("out", "deny", "o1")),
        ("dom:approve:d1", ("dom", "approve", "d1")),
        ("lang:set:ru", None),
        ("garbage", None),
        (None, None),
    ],
)
def test_parse_callback(data, expected):
    assert parse_callback(data) == expected


async def test_admin_approves_mailbox_and_gets_decision_key(container):
    outcome = await apply_decision(container, ADMIN_ID, "mbx", "approve", "m1")
    assert outcome.ok and outcome.key == "decision.approved"
    assert container.decide_mailbox.calls == [((ADMIN_ID, "m1", True), {})]


async def test_admin_denies_mailbox(container):
    outcome = await apply_decision(container, ADMIN_ID, "mbx", "deny", "m1")
    assert outcome.key == "decision.denied"
    assert container.decide_mailbox.calls == [((ADMIN_ID, "m1", False), {})]


async def test_non_admin_cannot_decide_mailbox(container):
    outcome = await apply_decision(container, OWNER_ID, "mbx", "approve", "m1")
    assert not outcome.ok and outcome.key == "admin.forbidden"
    assert container.decide_mailbox.calls == []


async def test_owner_accepts_transfer_without_being_admin(container):
    outcome = await apply_decision(container, OWNER_ID, "trf", "accept", "t1")
    assert outcome.ok and outcome.key == "decision.accepted"
    assert container.respond_transfer.calls == [((OWNER_ID, "t1", True), {})]


async def test_owner_declines_transfer(container):
    outcome = await apply_decision(container, OWNER_ID, "trf", "decline", "t1")
    assert outcome.key == "decision.declined"
    assert container.respond_transfer.calls == [((OWNER_ID, "t1", False), {})]


async def test_non_owner_transfer_response_is_forbidden(container):
    container.respond_transfer = Recorder(error=Forbidden("not owner", code="forbidden"))
    outcome = await apply_decision(container, OWNER_ID, "trf", "accept", "t1")
    assert outcome.key == "admin.forbidden"


async def test_admin_approves_and_denies_transfer(container):
    assert (await apply_decision(container, ADMIN_ID, "trf", "approve", "t1")).key == "decision.approved"
    assert (await apply_decision(container, ADMIN_ID, "trf", "deny", "t1")).key == "decision.denied"
    assert container.decide_transfer.calls == [
        ((ADMIN_ID, "t1", True), {}),
        ((ADMIN_ID, "t1", False), {}),
    ]


async def test_admin_only_actions_reject_owner_for_transfer_admin_side(container):
    outcome = await apply_decision(container, OWNER_ID, "trf", "approve", "t1")
    assert outcome.key == "admin.forbidden"


async def test_reject_institution_and_outbound_and_domain(container):
    assert (await apply_decision(container, ADMIN_ID, "inst", "reject", "i1")).key == "decision.rejected"
    assert (await apply_decision(container, ADMIN_ID, "out", "approve", "o1")).key == "decision.approved"
    assert (await apply_decision(container, ADMIN_ID, "out", "deny", "o1")).key == "decision.denied"
    assert (await apply_decision(container, ADMIN_ID, "dom", "deny", "d1")).key == "decision.denied"
    assert container.reject_institution.calls == [((ADMIN_ID, "i1"), {})]
    assert container.decide_outbound.calls[0] == ((ADMIN_ID, "o1", True), {})
    assert container.decide_custom_domain.calls[0] == ((ADMIN_ID, "d1", False), {})


async def test_already_decided_is_reported_not_raised(container):
    container.decide_mailbox = Recorder(error=AlreadyDecided("done"))
    outcome = await apply_decision(container, ADMIN_ID, "mbx", "approve", "m1")
    assert not outcome.ok and outcome.key == "admin.already_decided"


async def test_not_found_is_reported_as_generic_error(container):
    container.decide_outbound = Recorder(error=NotFound("nope"))
    outcome = await apply_decision(container, ADMIN_ID, "out", "approve", "missing")
    assert not outcome.ok and outcome.key == "admin.error"


async def test_unknown_action_is_rejected(container):
    outcome = await apply_decision(container, ADMIN_ID, "mbx", "explode", "m1")
    assert not outcome.ok and outcome.key == "admin.error"


async def test_set_domain_success_returns_domain(container):
    class Inst:
        domain = "200maktab.acnet.uz"

    container.set_institution_domain = Recorder(result=Inst())
    outcome = await set_domain(container, ADMIN_ID, "i1", "200maktab")
    assert outcome.ok and outcome.domain == "200maktab.acnet.uz"
    assert container.set_institution_domain.calls == [((ADMIN_ID, "i1", "200maktab"), {})]


async def test_set_domain_invalid_slug(container):
    container.set_institution_domain = Recorder(error=ValidationFailed("bad slug", code="invalid_slug"))
    outcome = await set_domain(container, ADMIN_ID, "i1", "WWW")
    assert not outcome.ok and outcome.key == "admin.invalid_slug"


async def test_set_domain_taken(container):
    container.set_institution_domain = Recorder(error=Conflict("taken", code="domain_taken"))
    outcome = await set_domain(container, ADMIN_ID, "i1", "taken")
    assert not outcome.ok and outcome.key == "admin.slug_taken"


async def test_set_domain_forbidden_for_non_admin(container):
    outcome = await set_domain(container, OWNER_ID, "i1", "school")
    assert not outcome.ok and outcome.key == "admin.forbidden"
    assert container.set_institution_domain.calls == []


def test_render_pending_lists_items_or_empty_text(translator):
    assert render_pending(translator, "uz", []) == translator("uz", "admin.pending_empty")
    text = render_pending(translator, "en", [PendingItem(entity="mbx", object_id="m1", title="a@b.test")])
    assert "a@b.test" in text and "m1" in text
