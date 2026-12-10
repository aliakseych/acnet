"""Shared dependencies of use cases and the notification helper."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

from acnet.application.ports import (
    Button,
    DnsVerifier,
    IdentityProvider,
    MailSender,
    Notifier,
    Translator,
)
from acnet.application.repositories import (
    CustomDomainRepository,
    InstitutionRepository,
    MailboxRepository,
    OutboundRepository,
    TransferRepository,
    UserRepository,
)
from acnet.domain.errors import Forbidden, NotVerified
from acnet.domain.user import User


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Limits:
    custom_mailboxes_per_user: int = 5
    outbound_max_files: int = 10
    outbound_max_bytes: int = 20_000_000


@dataclass(frozen=True, slots=True)
class Deps:
    users: UserRepository
    institutions: InstitutionRepository
    mailboxes: MailboxRepository
    transfers: TransferRepository
    outbound: OutboundRepository
    custom_domains: CustomDomainRepository
    notifier: Notifier
    translate: Translator
    identity_providers: Mapping[str, IdentityProvider]
    dns: DnsVerifier
    mail: MailSender
    admin_ids: Sequence[int]
    reserved_slugs: frozenset[str]
    root_domain: str
    mx_host: str
    languages: frozenset[str]
    default_locale: str
    limits: Limits = field(default_factory=Limits)
    now: Callable[[], datetime] = utcnow


class Notify:
    """Sends localized Telegram messages. Buttons are `(i18n_key, callback_data)` pairs."""

    def __init__(self, deps: Deps) -> None:
        self._d = deps

    def _locale(self, user: User | None) -> str:
        return user.locale if user else self._d.default_locale

    def _buttons(
        self, locale: str, rows: Sequence[Sequence[tuple[str, str]]]
    ) -> list[list[Button]]:
        return [[Button(text=self._d.translate(locale, key), callback_data=data) for key, data in row] for row in rows]

    async def user(
        self,
        user: User | None,
        telegram_id: int,
        key: str,
        *,
        buttons: Sequence[Sequence[tuple[str, str]]] = (),
        **params: object,
    ) -> None:
        locale = self._locale(user)
        await self._d.notifier.send(
            telegram_id,
            self._d.translate(locale, key, **params),
            self._buttons(locale, buttons),
        )

    async def admins(
        self, key: str, *, buttons: Sequence[Sequence[tuple[str, str]]] = (), **params: object
    ) -> None:
        for admin_id in self._d.admin_ids:
            admin = await self._d.users.get_by_telegram_id(admin_id)
            await self.user(admin, admin_id, key, buttons=buttons, **params)


def require_admin(deps: Deps, telegram_id: int) -> None:
    if telegram_id not in deps.admin_ids:
        raise Forbidden("admin only", code="forbidden")


async def require_verified(deps: Deps, telegram_id: int) -> User:
    user = await deps.users.get_by_telegram_id(telegram_id)
    if user is None or not user.verified or user.institution_id is None:
        raise NotVerified("verification required")
    return user


__all__ = [
    "Deps",
    "Limits",
    "Notify",
    "new_id",
    "require_admin",
    "require_verified",
    "utcnow",
]
