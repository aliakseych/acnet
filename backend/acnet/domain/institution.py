from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from acnet.domain.errors import InvalidState


class InstitutionStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class Institution:
    id: str
    provider: str
    external_id: str
    name: str
    created_at: datetime
    status: InstitutionStatus = InstitutionStatus.PENDING
    domain: str | None = None

    @property
    def is_active(self) -> bool:
        return self.status is InstitutionStatus.ACTIVE

    def set_domain(self, slug: str, root_domain: str) -> Institution:
        """Rule 2: pending institution gets `<slug>.<root>` and becomes active."""
        if self.status is not InstitutionStatus.PENDING:
            raise InvalidState("institution is not pending", code="institution_not_pending")
        return replace(self, status=InstitutionStatus.ACTIVE, domain=f"{slug}.{root_domain}")

    def reject(self) -> Institution:
        if self.status is not InstitutionStatus.PENDING:
            raise InvalidState("institution is not pending", code="institution_not_pending")
        return replace(self, status=InstitutionStatus.REJECTED)
