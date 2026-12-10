"""Use cases: admin decisions on institutions (rule 2)."""

from __future__ import annotations

from acnet.application.context import Deps, Notify, require_admin
from acnet.domain.errors import Conflict, NotFound
from acnet.domain.institution import Institution
from acnet.domain.mailbox import MailboxStatus
from acnet.domain.names import validate_slug


class SetInstitutionDomain:
    def __init__(self, deps: Deps) -> None:
        self._d = deps
        self._notify = Notify(deps)

    async def __call__(self, admin_telegram_id: int, institution_id: str, slug: str) -> Institution:
        require_admin(self._d, admin_telegram_id)
        clean = validate_slug(slug, self._d.reserved_slugs)
        institution = await self._get(institution_id)
        domain = f"{clean}.{self._d.root_domain}"
        if await self._d.institutions.find_by_domain(domain) is not None:
            raise Conflict("domain already taken", code="domain_taken")
        institution = institution.set_domain(clean, self._d.root_domain)
        await self._d.institutions.save(institution)

        # Mailboxes waiting for the institution domain (rule 3) activate with it.
        for mailbox in await self._d.mailboxes.list_by_institution(
            institution.id, MailboxStatus.PENDING_DOMAIN
        ):
            await self._d.mailboxes.save(mailbox.activate_on_domain(domain))

        for user in await self._d.users.list_by_institution(institution.id):
            await self._notify.user(user, user.telegram_id, "user.institution_active", domain=domain)
        return institution

    async def _get(self, institution_id: str) -> Institution:
        institution = await self._d.institutions.get(institution_id)
        if institution is None:
            raise NotFound("institution not found")
        return institution


class RejectInstitution:
    def __init__(self, deps: Deps) -> None:
        self._d = deps
        self._notify = Notify(deps)

    async def __call__(self, admin_telegram_id: int, institution_id: str) -> Institution:
        require_admin(self._d, admin_telegram_id)
        institution = await self._d.institutions.get(institution_id)
        if institution is None:
            raise NotFound("institution not found")
        institution = institution.reject()
        await self._d.institutions.save(institution)
        for user in await self._d.users.list_by_institution(institution.id):
            await self._notify.user(
                user, user.telegram_id, "user.institution_rejected", institution_name=institution.name
            )
        return institution
