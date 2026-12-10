"""Admin and owner decision handling for inline buttons and the set-domain prompt.

Callback data scheme: `<entity>:<action>:<id>`. Decisions are final: an already-decided
object answers with `admin.already_decided` and the original message is left as is.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from acnet.domain.errors import AlreadyDecided, Conflict, DomainError, Forbidden, ValidationFailed
from acnet.infrastructure.i18n import JsonTranslator
from acnet.interfaces.bot.commands import locale_for

if TYPE_CHECKING:
    from acnet.container import Container

ENTITIES = frozenset({"inst", "mbx", "trf", "out", "dom"})


@dataclass(frozen=True)
class Outcome:
    ok: bool
    key: str
    domain: str | None = None


@dataclass(frozen=True)
class PendingItem:
    entity: str
    object_id: str
    title: str


class SetDomainState(StatesGroup):
    slug = State()


def parse_callback(data: str | None) -> tuple[str, str, str] | None:
    if not data:
        return None
    parts = data.split(":", 2)
    if len(parts) != 3 or parts[0] not in ENTITIES:
        return None
    return parts[0], parts[1], parts[2]


Call = Callable[["Container", int, str], Awaitable[object]]

_OWNER_ACTIONS: dict[tuple[str, str], tuple[Call, str]] = {
    ("trf", "accept"): (lambda c, u, i: c.respond_transfer(u, i, True), "decision.accepted"),
    ("trf", "decline"): (lambda c, u, i: c.respond_transfer(u, i, False), "decision.declined"),
}

_ADMIN_ACTIONS: dict[tuple[str, str], tuple[Call, str]] = {
    ("inst", "reject"): (lambda c, a, i: c.reject_institution(a, i), "decision.rejected"),
    ("mbx", "approve"): (lambda c, a, i: c.decide_mailbox(a, i, True), "decision.approved"),
    ("mbx", "deny"): (lambda c, a, i: c.decide_mailbox(a, i, False), "decision.denied"),
    ("trf", "approve"): (lambda c, a, i: c.decide_transfer(a, i, True), "decision.approved"),
    ("trf", "deny"): (lambda c, a, i: c.decide_transfer(a, i, False), "decision.denied"),
    ("out", "approve"): (lambda c, a, i: c.decide_outbound(a, i, True), "decision.approved"),
    ("out", "deny"): (lambda c, a, i: c.decide_outbound(a, i, False), "decision.denied"),
    ("dom", "approve"): (lambda c, a, i: c.decide_custom_domain(a, i, True), "decision.approved"),
    ("dom", "deny"): (lambda c, a, i: c.decide_custom_domain(a, i, False), "decision.denied"),
}


async def _run(awaitable: Awaitable[object], ok_key: str) -> Outcome:
    try:
        await awaitable
    except AlreadyDecided:
        return Outcome(False, "admin.already_decided")
    except Forbidden:
        return Outcome(False, "admin.forbidden")
    except DomainError:
        return Outcome(False, "admin.error")
    return Outcome(True, ok_key)


async def apply_decision(container: Container, actor_id: int, entity: str, action: str, obj_id: str) -> Outcome:
    if (owner := _OWNER_ACTIONS.get((entity, action))) is not None:
        call, ok_key = owner
        return await _run(call(container, actor_id, obj_id), ok_key)
    admin = _ADMIN_ACTIONS.get((entity, action))
    if admin is None:
        return Outcome(False, "admin.error")
    if actor_id not in container.admin_ids:
        return Outcome(False, "admin.forbidden")
    call, ok_key = admin
    return await _run(call(container, actor_id, obj_id), ok_key)


async def set_domain(container: Container, actor_id: int, institution_id: str, slug: str) -> Outcome:
    if actor_id not in container.admin_ids:
        return Outcome(False, "admin.forbidden")
    try:
        institution = await container.set_institution_domain(actor_id, institution_id, slug)
    except ValidationFailed:
        return Outcome(False, "admin.invalid_slug")
    except Conflict:
        return Outcome(False, "admin.slug_taken")
    except DomainError:
        return Outcome(False, "admin.error")
    return Outcome(True, "decision.domain_set", domain=institution.domain)


def render_pending(translator: JsonTranslator, locale: str, items: list[PendingItem]) -> str:
    if not items:
        return translator(locale, "admin.pending_empty")
    lines = [translator(locale, "admin.pending_header")]
    lines += [
        translator(locale, "admin.pending_item", kind=item.entity, title=item.title, id=item.object_id)
        for item in items
    ]
    return "\n".join(lines)


def _decided_text(translator: JsonTranslator, locale: str, decision_key: str, name: str, base: str) -> str:
    line = translator(locale, "decision.by", decision=translator(locale, decision_key), name=name)
    return f"{base}\n\n{line}"


def build_admin_router(container: Container) -> Router:
    router = Router(name="admin")
    t = container.translator

    @router.callback_query(lambda c: parse_callback(c.data) is not None)
    async def on_decision(callback: CallbackQuery, state: FSMContext) -> None:
        parsed = parse_callback(callback.data)
        assert parsed is not None
        entity, action, obj_id = parsed
        actor = callback.from_user
        locale = await locale_for(container, actor.id, actor.language_code)

        if (entity, action) == ("inst", "setdomain"):
            if actor.id not in container.admin_ids:
                await callback.answer(t(locale, "admin.forbidden"), show_alert=True)
                return
            message = callback.message
            if isinstance(message, Message):
                await state.set_state(SetDomainState.slug)
                await state.update_data(
                    institution_id=obj_id,
                    chat_id=message.chat.id,
                    message_id=message.message_id,
                    original_text=message.text or "",
                )
                await message.answer(t(locale, "admin.ask_slug"))
            await callback.answer()
            return

        outcome = await apply_decision(container, actor.id, entity, action, obj_id)
        if not outcome.ok:
            await callback.answer(t(locale, outcome.key), show_alert=True)
            return
        await callback.answer()
        if isinstance(callback.message, Message):
            await callback.message.edit_text(
                _decided_text(t, locale, outcome.key, actor.full_name, callback.message.text or "")
            )

    @router.message(SetDomainState.slug)
    async def on_slug(message: Message, state: FSMContext) -> None:
        assert message.from_user is not None
        locale = await locale_for(container, message.from_user.id, message.from_user.language_code)
        data = await state.get_data()
        outcome = await set_domain(container, message.from_user.id, data["institution_id"], (message.text or "").strip())
        if not outcome.ok:
            if outcome.key == "admin.forbidden":
                await state.clear()
            await message.answer(t(locale, outcome.key))
            return
        await state.clear()
        await message.answer(t(locale, "admin.domain_set", domain=outcome.domain))
        await message.bot.edit_message_text(
            chat_id=data["chat_id"],
            message_id=data["message_id"],
            text=_decided_text(t, locale, outcome.key, message.from_user.full_name, data["original_text"]),
        )

    @router.message(Command("pending"))
    async def on_pending(message: Message) -> None:
        assert message.from_user is not None
        locale = await locale_for(container, message.from_user.id, message.from_user.language_code)
        if message.from_user.id not in container.admin_ids:
            await message.answer(t(locale, "admin.forbidden"))
            return
        items = await container.list_pending()
        await message.answer(render_pending(t, locale, items))

    return router
