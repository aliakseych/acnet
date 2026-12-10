"""In-memory repositories (tests and local dry runs). Same semantics as the Mongo implementations."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from acnet.domain.custom_domain import CustomDomain, CustomDomainStatus
from acnet.domain.institution import Institution, InstitutionStatus
from acnet.domain.mailbox import Mailbox, MailboxKind, MailboxStatus
from acnet.domain.outbound import OutboundRequest, OutboundStatus
from acnet.domain.transfer import Transfer, TransferStatus
from acnet.domain.user import User


@dataclass(slots=True)
class MemoryUsers:
    items: dict[str, User] = field(default_factory=dict)

    async def get_by_id(self, user_id: str) -> User | None:
        return self.items.get(user_id)

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        return next((u for u in self.items.values() if u.telegram_id == telegram_id), None)

    async def list_by_institution(self, institution_id: str) -> Sequence[User]:
        return [u for u in self.items.values() if u.institution_id == institution_id]

    async def save(self, user: User) -> None:
        self.items[user.id] = user


@dataclass(slots=True)
class MemoryInstitutions:
    items: dict[str, Institution] = field(default_factory=dict)

    async def get(self, institution_id: str) -> Institution | None:
        return self.items.get(institution_id)

    async def find_by_external(self, provider: str, external_id: str) -> Institution | None:
        return next(
            (i for i in self.items.values() if i.provider == provider and i.external_id == external_id), None
        )

    async def find_by_domain(self, domain: str) -> Institution | None:
        return next((i for i in self.items.values() if i.domain == domain), None)

    async def save(self, institution: Institution) -> None:
        self.items[institution.id] = institution

    async def list_pending(self) -> Sequence[Institution]:
        return [i for i in self.items.values() if i.status is InstitutionStatus.PENDING]


@dataclass(slots=True)
class MemoryMailboxes:
    items: dict[str, Mailbox] = field(default_factory=dict)

    async def get(self, mailbox_id: str) -> Mailbox | None:
        return self.items.get(mailbox_id)

    async def find_open(self, institution_id: str, local_part: str) -> Mailbox | None:
        return next(
            (
                m
                for m in self.items.values()
                if m.institution_id == institution_id and m.local_part == local_part and m.is_open
            ),
            None,
        )

    async def find_by_address(self, local_part: str, domain: str) -> Mailbox | None:
        return next(
            (m for m in self.items.values() if m.local_part == local_part and m.domain == domain and m.is_open),
            None,
        )

    async def list_by_owner(self, owner_id: str) -> Sequence[Mailbox]:
        return [m for m in self.items.values() if m.owner_id == owner_id]

    async def list_by_institution(self, institution_id: str, status: MailboxStatus) -> Sequence[Mailbox]:
        return [m for m in self.items.values() if m.institution_id == institution_id and m.status is status]

    async def list_pending(self) -> Sequence[Mailbox]:
        return [m for m in self.items.values() if m.status is MailboxStatus.PENDING_ADMIN]

    async def count_custom_by_owner(self, owner_id: str) -> int:
        return sum(1 for m in self.items.values() if m.owner_id == owner_id and m.kind is MailboxKind.CUSTOM and m.is_open)

    async def save(self, mailbox: Mailbox) -> None:
        self.items[mailbox.id] = mailbox

    async def delete(self, mailbox_id: str) -> None:
        self.items.pop(mailbox_id, None)


@dataclass(slots=True)
class MemoryTransfers:
    items: dict[str, Transfer] = field(default_factory=dict)

    async def get(self, transfer_id: str) -> Transfer | None:
        return self.items.get(transfer_id)

    async def list_for_user(self, user_id: str) -> Sequence[Transfer]:
        return [t for t in self.items.values() if user_id in (t.from_user_id, t.to_user_id)]

    async def save(self, transfer: Transfer) -> None:
        self.items[transfer.id] = transfer

    async def list_pending(self) -> Sequence[Transfer]:
        return [t for t in self.items.values() if t.status is TransferStatus.PENDING]


@dataclass(slots=True)
class MemoryOutbound:
    items: dict[str, OutboundRequest] = field(default_factory=dict)

    async def get(self, outbound_id: str) -> OutboundRequest | None:
        return self.items.get(outbound_id)

    async def list_by_owner(self, owner_id: str) -> Sequence[OutboundRequest]:
        return [o for o in self.items.values() if o.owner_id == owner_id]

    async def save(self, outbound: OutboundRequest) -> None:
        self.items[outbound.id] = outbound

    async def list_pending(self) -> Sequence[OutboundRequest]:
        return [o for o in self.items.values() if o.status is OutboundStatus.PENDING]


@dataclass(slots=True)
class MemoryCustomDomains:
    items: dict[str, CustomDomain] = field(default_factory=dict)

    async def get(self, domain_id: str) -> CustomDomain | None:
        return self.items.get(domain_id)

    async def find_open_by_domain(self, domain: str) -> CustomDomain | None:
        return next(
            (
                d
                for d in self.items.values()
                if d.domain == domain and d.status is not CustomDomainStatus.REJECTED
            ),
            None,
        )

    async def list_by_owner(self, owner_id: str) -> Sequence[CustomDomain]:
        return [d for d in self.items.values() if d.owner_id == owner_id]

    async def save(self, domain: CustomDomain) -> None:
        self.items[domain.id] = domain

    async def list_pending(self) -> Sequence[CustomDomain]:
        return [d for d in self.items.values() if d.status is CustomDomainStatus.PENDING_ADMIN]


@dataclass(slots=True)
class MemoryStore:
    users: MemoryUsers = field(default_factory=MemoryUsers)
    institutions: MemoryInstitutions = field(default_factory=MemoryInstitutions)
    mailboxes: MemoryMailboxes = field(default_factory=MemoryMailboxes)
    transfers: MemoryTransfers = field(default_factory=MemoryTransfers)
    outbound: MemoryOutbound = field(default_factory=MemoryOutbound)
    custom_domains: MemoryCustomDomains = field(default_factory=MemoryCustomDomains)


