from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from acnet.domain.errors import AlreadyDecided, InvalidState, ValidationFailed

DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class DomainScope(StrEnum):
    INSTITUTION = "institution"
    PERSONAL = "personal"


class CustomDomainStatus(StrEnum):
    PENDING_DNS = "pending_dns"
    PENDING_ADMIN = "pending_admin"
    ACTIVE = "active"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class DnsRecord:
    type: str
    name: str
    value: str


def normalize_domain(raw: str, *, root_domain: str) -> str:
    value = raw.strip().lower().rstrip(".")
    if not DOMAIN_RE.match(value) or value == root_domain or value.endswith("." + root_domain):
        raise ValidationFailed("invalid custom domain", code="invalid_domain")
    return value


def dns_records(domain: str, token: str, *, mx_host: str) -> tuple[DnsRecord, ...]:
    return (
        DnsRecord(type="MX", name=domain, value=f"10 {mx_host}"),
        DnsRecord(type="TXT", name=f"_acnet.{domain}", value=f"acnet-verify={token}"),
    )


@dataclass(frozen=True, slots=True)
class CustomDomain:
    id: str
    owner_id: str
    domain: str
    scope: DomainScope
    token: str
    created_at: datetime
    status: CustomDomainStatus = CustomDomainStatus.PENDING_DNS
    institution_id: str | None = None

    def dns_checked(self, *, passed: bool) -> CustomDomain:
        """Rule 8: DNS passing moves to pending_admin; otherwise the user stays in pending_dns."""
        if self.status is not CustomDomainStatus.PENDING_DNS:
            raise InvalidState("domain is not waiting for DNS", code="domain_not_pending_dns")
        return replace(self, status=CustomDomainStatus.PENDING_ADMIN) if passed else self

    def admin_decide(self, approve: bool) -> CustomDomain:
        if self.status in (CustomDomainStatus.ACTIVE, CustomDomainStatus.REJECTED):
            raise AlreadyDecided("domain already decided", code="already_decided")
        if self.status is not CustomDomainStatus.PENDING_ADMIN:
            raise InvalidState("domain is not awaiting admin", code="domain_not_pending_admin")
        return replace(self, status=CustomDomainStatus.ACTIVE if approve else CustomDomainStatus.REJECTED)

    def records(self, *, mx_host: str) -> tuple[DnsRecord, ...]:
        return dns_records(self.domain, self.token, mx_host=mx_host)
