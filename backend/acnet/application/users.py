"""Use cases: identity verification (rule 1) and profile updates."""

from __future__ import annotations

from acnet.application.context import Deps, Notify, new_id
from acnet.domain.errors import NotFound, ValidationFailed
from acnet.domain.institution import Institution
from acnet.domain.names import Name
from acnet.domain.user import User


class VerifyUser:
    def __init__(self, deps: Deps) -> None:
        self._d = deps
        self._notify = Notify(deps)

    async def __call__(
        self,
        telegram_id: int,
        *,
        provider: str,
        login: str,
        password: str,
        hemis_university: str | None = None,
    ) -> User:
        """Credentials pass straight to the provider and are never stored or logged."""
        adapter = self._d.identity_providers.get(provider)
        if adapter is None:
            raise ValidationFailed("unknown provider", code="unknown_provider")
        if provider == "hemis" and not (hemis_university or "").strip():
            raise ValidationFailed("hemis university required", code="hemis_university_required")
        extra = {"university": hemis_university} if hemis_university else None
        identity = await adapter.verify(login, password, extra=extra)

        institution = await self._d.institutions.find_by_external(
            identity.provider, identity.institution_external_id
        )
        if institution is None:
            institution = Institution(
                id=new_id(),
                provider=identity.provider,
                external_id=identity.institution_external_id,
                name=identity.institution_name,
                created_at=self._d.now(),
            )
            await self._d.institutions.save(institution)
            await self._notify.admins(
                "admin.new_institution",
                buttons=[[("btn.set_domain", f"inst:setdomain:{institution.id}"), ("btn.reject", f"inst:reject:{institution.id}")]],
                institution_name=institution.name,
                provider=identity.provider,
                institution_id=institution.id,
            )

        user = await self._d.users.get_by_telegram_id(telegram_id)
        if user is None:
            user = User(id=new_id(), telegram_id=telegram_id, created_at=self._d.now())
        user = user.verify(
            provider=identity.provider,
            external_user_id=identity.external_user_id,
            original_name=Name(first=identity.first_name, last=identity.last_name),
            institution_id=institution.id,
        )
        await self._d.users.save(user)
        return user


class UpdateProfile:
    def __init__(self, deps: Deps) -> None:
        self._d = deps

    async def __call__(
        self,
        telegram_id: int,
        *,
        display_name: Name | None = None,
        locale: str | None = None,
    ) -> User:
        user = await self._d.users.get_by_telegram_id(telegram_id)
        if user is None:
            raise NotFound("user not found")
        if locale is not None:
            if locale not in self._d.languages:
                raise ValidationFailed("unsupported locale", code="invalid_locale")
            user = user.with_locale(locale)
        if display_name is not None:
            user = user.with_display_name(display_name)
        await self._d.users.save(user)
        return user
