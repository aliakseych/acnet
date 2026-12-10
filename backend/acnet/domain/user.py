from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from acnet.domain.names import Name


@dataclass(frozen=True, slots=True)
class User:
    id: str
    telegram_id: int
    created_at: datetime
    locale: str = "uz"
    verified: bool = False
    provider: str | None = None
    external_user_id: str | None = None
    original_name: Name | None = None
    display_name: Name | None = None
    institution_id: str | None = None

    def verify(
        self,
        *,
        provider: str,
        external_user_id: str,
        original_name: Name,
        institution_id: str,
    ) -> User:
        """Store provider identity. Display name defaults to the original name on first verification."""
        display = self.display_name if self.verified and self.display_name else original_name
        return replace(
            self,
            verified=True,
            provider=provider,
            external_user_id=external_user_id,
            original_name=original_name,
            display_name=display,
            institution_id=institution_id,
        )

    def with_display_name(self, name: Name) -> User:
        return replace(self, display_name=name)

    def with_locale(self, locale: str) -> User:
        return replace(self, locale=locale)

    @property
    def name_unchanged(self) -> bool:
        return self.display_name is not None and self.display_name == self.original_name
