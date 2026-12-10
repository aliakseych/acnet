"""MongoDB repositories (pymongo async). Documents keep the domain id as `_id`."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from dataclasses import dataclass

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

from acnet.domain.custom_domain import CustomDomain, CustomDomainStatus, DomainScope
from acnet.domain.institution import Institution, InstitutionStatus
from acnet.domain.mailbox import Mailbox, MailboxKind, MailboxStatus
from acnet.domain.names import Name
from acnet.domain.outbound import OutboundFile, OutboundRequest, OutboundStatus
from acnet.domain.transfer import AdminDecision, OwnerDecision, Transfer, TransferStatus
from acnet.domain.user import User


def _name_doc(name: Name | None) -> dict[str, str] | None:
    return {"first": name.first, "last": name.last} if name else None


def _name(doc: dict[str, str] | None) -> Name | None:
    return Name(first=doc["first"], last=doc["last"]) if doc else None


def _user_doc(u: User) -> dict[str, Any]:
    return {
        "_id": u.id,
        "telegram_id": u.telegram_id,
        "created_at": u.created_at,
        "locale": u.locale,
        "verified": u.verified,
        "provider": u.provider,
        "external_user_id": u.external_user_id,
        "original_name": _name_doc(u.original_name),
        "display_name": _name_doc(u.display_name),
        "institution_id": u.institution_id,
    }


def _user(d: dict[str, Any]) -> User:
    return User(
        id=d["_id"],
        telegram_id=d["telegram_id"],
        created_at=d["created_at"],
        locale=d["locale"],
        verified=d["verified"],
        provider=d["provider"],
        external_user_id=d["external_user_id"],
        original_name=_name(d["original_name"]),
        display_name=_name(d["display_name"]),
        institution_id=d["institution_id"],
    )


def _inst_doc(i: Institution) -> dict[str, Any]:
    return {
        "_id": i.id,
        "provider": i.provider,
        "external_id": i.external_id,
        "name": i.name,
        "created_at": i.created_at,
        "status": i.status.value,
        "domain": i.domain,
    }


def _inst(d: dict[str, Any]) -> Institution:
    return Institution(
        id=d["_id"],
        provider=d["provider"],
        external_id=d["external_id"],
        name=d["name"],
        created_at=d["created_at"],
        status=InstitutionStatus(d["status"]),
        domain=d["domain"],
    )


def _mailbox_doc(m: Mailbox) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "_id": m.id,
        "owner_id": m.owner_id,
        "institution_id": m.institution_id,
        "local_part": m.local_part,
        "kind": m.kind.value,
        "status": m.status.value,
        "created_at": m.created_at,
        "domain": m.domain,
        # Unique-index helpers: `address` exists only once the mailbox has a domain (global uniqueness);
        # `open` is set while the local part is held (per-institution uniqueness). Partial filters cannot
        # express `$ne`, hence the explicit flag.
        "open": m.is_open,
    }
    if m.domain:
        doc["address"] = f"{m.local_part}@{m.domain}"
    return doc


def _mailbox(d: dict[str, Any]) -> Mailbox:
    return Mailbox(
        id=d["_id"],
        owner_id=d["owner_id"],
        institution_id=d["institution_id"],
        local_part=d["local_part"],
        kind=MailboxKind(d["kind"]),
        status=MailboxStatus(d["status"]),
        created_at=d["created_at"],
        domain=d["domain"],
    )


def _transfer_doc(t: Transfer) -> dict[str, Any]:
    return {
        "_id": t.id,
        "mailbox_id": t.mailbox_id,
        "address": t.address,
        "from_user_id": t.from_user_id,
        "to_user_id": t.to_user_id,
        "created_at": t.created_at,
        "message": t.message,
        "owner_decision": t.owner_decision.value,
        "admin_decision": t.admin_decision.value,
        "status": t.status.value,
    }


def _transfer(d: dict[str, Any]) -> Transfer:
    return Transfer(
        id=d["_id"],
        mailbox_id=d["mailbox_id"],
        address=d["address"],
        from_user_id=d["from_user_id"],
        to_user_id=d["to_user_id"],
        created_at=d["created_at"],
        message=d["message"],
        owner_decision=OwnerDecision(d["owner_decision"]),
        admin_decision=AdminDecision(d["admin_decision"]),
        status=TransferStatus(d["status"]),
    )


def _outbound_doc(o: OutboundRequest) -> dict[str, Any]:
    return {
        "_id": o.id,
        "owner_id": o.owner_id,
        "mailbox_id": o.mailbox_id,
        "mailbox_address": o.mailbox_address,
        "to": o.to,
        "subject": o.subject,
        "body": o.body,
        "created_at": o.created_at,
        "status": o.status.value,
        # Only Telegram file_ids are stored; attachment bytes never touch the database.
        "files": [{"name": f.name, "size": f.size, "file_id": f.file_id} for f in o.files],
    }


def _outbound(d: dict[str, Any]) -> OutboundRequest:
    return OutboundRequest(
        id=d["_id"],
        owner_id=d["owner_id"],
        mailbox_id=d["mailbox_id"],
        mailbox_address=d["mailbox_address"],
        to=d["to"],
        subject=d["subject"],
        body=d["body"],
        created_at=d["created_at"],
        status=OutboundStatus(d["status"]),
        files=tuple(OutboundFile(name=f["name"], size=f["size"], file_id=f["file_id"]) for f in d["files"]),
    )


def _domain_doc(c: CustomDomain) -> dict[str, Any]:
    return {
        "_id": c.id,
        "owner_id": c.owner_id,
        "domain": c.domain,
        "scope": c.scope.value,
        "token": c.token,
        "created_at": c.created_at,
        "status": c.status.value,
        "institution_id": c.institution_id,
        "open": c.status is not CustomDomainStatus.REJECTED,
    }


def _domain(d: dict[str, Any]) -> CustomDomain:
    return CustomDomain(
        id=d["_id"],
        owner_id=d["owner_id"],
        domain=d["domain"],
        scope=DomainScope(d["scope"]),
        token=d["token"],
        created_at=d["created_at"],
        status=CustomDomainStatus(d["status"]),
        institution_id=d["institution_id"],
    )


@dataclass(frozen=True, slots=True)
class MongoStore:
    """Collections: users, institutions, mailboxes, transfers, outbound, custom_domains."""

    db: AsyncDatabase

    @property
    def users(self) -> MongoUsers:
        return MongoUsers(self.db["users"])

    @property
    def institutions(self) -> MongoInstitutions:
        return MongoInstitutions(self.db["institutions"])

    @property
    def mailboxes(self) -> MongoMailboxes:
        return MongoMailboxes(self.db["mailboxes"])

    @property
    def transfers(self) -> MongoTransfers:
        return MongoTransfers(self.db["transfers"])

    @property
    def outbound(self) -> MongoOutbound:
        return MongoOutbound(self.db["outbound"])

    @property
    def custom_domains(self) -> MongoCustomDomains:
        return MongoCustomDomains(self.db["custom_domains"])

    async def ensure_indexes(self) -> None:
        """Creates indexes. Unique indexes reject duplicates; existing data is not migrated.

        Non-unique predecessors with the same key pattern are dropped first, because Mongo refuses to
        recreate an index with the same keys and different options.
        """
        await self.db["users"].create_index("telegram_id", unique=True)
        await self.db["institutions"].create_index([("provider", 1), ("external_id", 1)], unique=True)
        await self.db["institutions"].create_index("domain", sparse=True)
        await _drop_index(self.db["mailboxes"], "institution_id_1_local_part_1")
        await self.db["mailboxes"].create_index(
            [("institution_id", 1), ("local_part", 1)],
            name="mailboxes_open_local_part_unique",
            unique=True,
            partialFilterExpression={"open": True},
        )
        await self.db["mailboxes"].create_index(
            "address", name="mailboxes_address_unique", unique=True, sparse=True
        )
        await self.db["mailboxes"].create_index([("local_part", 1), ("domain", 1)])
        await self.db["mailboxes"].create_index("owner_id")
        await self.db["transfers"].create_index("from_user_id")
        await self.db["transfers"].create_index("to_user_id")
        await self.db["outbound"].create_index("owner_id")
        await _drop_index(self.db["custom_domains"], "domain_1")
        await self.db["custom_domains"].create_index(
            "domain",
            name="custom_domains_open_domain_unique",
            unique=True,
            partialFilterExpression={"open": True},
        )


async def _drop_index(col: Any, name: str) -> None:
    try:
        await col.drop_index(name)
    except OperationFailure:
        # Missing index or collection: nothing to replace.
        pass


class MongoUsers:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get_by_id(self, user_id: str) -> User | None:
        doc = await self._col.find_one({"_id": user_id})
        return _user(doc) if doc else None

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        doc = await self._col.find_one({"telegram_id": telegram_id})
        return _user(doc) if doc else None

    async def list_by_institution(self, institution_id: str) -> Sequence[User]:
        return [_user(d) async for d in self._col.find({"institution_id": institution_id})]

    async def save(self, user: User) -> None:
        doc = _user_doc(user)
        await self._col.replace_one({"_id": user.id}, doc, upsert=True)


class MongoInstitutions:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get(self, institution_id: str) -> Institution | None:
        doc = await self._col.find_one({"_id": institution_id})
        return _inst(doc) if doc else None

    async def find_by_external(self, provider: str, external_id: str) -> Institution | None:
        doc = await self._col.find_one({"provider": provider, "external_id": external_id})
        return _inst(doc) if doc else None

    async def find_by_domain(self, domain: str) -> Institution | None:
        doc = await self._col.find_one({"domain": domain})
        return _inst(doc) if doc else None

    async def save(self, institution: Institution) -> None:
        await self._col.replace_one({"_id": institution.id}, _inst_doc(institution), upsert=True)

    async def list_pending(self) -> Sequence[Institution]:
        return [_inst(d) async for d in self._col.find({"status": InstitutionStatus.PENDING.value})]


class MongoMailboxes:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get(self, mailbox_id: str) -> Mailbox | None:
        doc = await self._col.find_one({"_id": mailbox_id})
        return _mailbox(doc) if doc else None

    async def find_open(self, institution_id: str, local_part: str) -> Mailbox | None:
        doc = await self._col.find_one(
            {"institution_id": institution_id, "local_part": local_part, "status": {"$ne": "denied"}}
        )
        return _mailbox(doc) if doc else None

    async def find_by_address(self, local_part: str, domain: str) -> Mailbox | None:
        doc = await self._col.find_one(
            {"local_part": local_part, "domain": domain, "status": {"$ne": "denied"}}
        )
        return _mailbox(doc) if doc else None

    async def list_by_owner(self, owner_id: str) -> Sequence[Mailbox]:
        return [_mailbox(d) async for d in self._col.find({"owner_id": owner_id})]

    async def list_by_institution(self, institution_id: str, status: MailboxStatus) -> Sequence[Mailbox]:
        return [
            _mailbox(d) async for d in self._col.find({"institution_id": institution_id, "status": status.value})
        ]

    async def list_pending(self) -> Sequence[Mailbox]:
        return [_mailbox(d) async for d in self._col.find({"status": MailboxStatus.PENDING_ADMIN.value})]

    async def count_custom_by_owner(self, owner_id: str) -> int:
        return await self._col.count_documents(
            {"owner_id": owner_id, "kind": MailboxKind.CUSTOM.value, "status": {"$ne": "denied"}}
        )

    async def save(self, mailbox: Mailbox) -> None:
        await self._col.replace_one({"_id": mailbox.id}, _mailbox_doc(mailbox), upsert=True)

    async def delete(self, mailbox_id: str) -> None:
        await self._col.delete_one({"_id": mailbox_id})


class MongoTransfers:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get(self, transfer_id: str) -> Transfer | None:
        doc = await self._col.find_one({"_id": transfer_id})
        return _transfer(doc) if doc else None

    async def list_for_user(self, user_id: str) -> Sequence[Transfer]:
        query = {"$or": [{"from_user_id": user_id}, {"to_user_id": user_id}]}
        return [_transfer(d) async for d in self._col.find(query)]

    async def save(self, transfer: Transfer) -> None:
        await self._col.replace_one({"_id": transfer.id}, _transfer_doc(transfer), upsert=True)

    async def list_pending(self) -> Sequence[Transfer]:
        return [_transfer(d) async for d in self._col.find({"status": TransferStatus.PENDING.value})]


class MongoOutbound:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get(self, outbound_id: str) -> OutboundRequest | None:
        doc = await self._col.find_one({"_id": outbound_id})
        return _outbound(doc) if doc else None

    async def list_by_owner(self, owner_id: str) -> Sequence[OutboundRequest]:
        return [_outbound(d) async for d in self._col.find({"owner_id": owner_id})]

    async def save(self, outbound: OutboundRequest) -> None:
        await self._col.replace_one({"_id": outbound.id}, _outbound_doc(outbound), upsert=True)

    async def list_pending(self) -> Sequence[OutboundRequest]:
        return [_outbound(d) async for d in self._col.find({"status": OutboundStatus.PENDING.value})]


class MongoCustomDomains:
    def __init__(self, col: Any) -> None:
        self._col = col

    async def get(self, domain_id: str) -> CustomDomain | None:
        doc = await self._col.find_one({"_id": domain_id})
        return _domain(doc) if doc else None

    async def find_open_by_domain(self, domain: str) -> CustomDomain | None:
        doc = await self._col.find_one({"domain": domain, "open": True})
        return _domain(doc) if doc else None

    async def list_by_owner(self, owner_id: str) -> Sequence[CustomDomain]:
        return [_domain(d) async for d in self._col.find({"owner_id": owner_id})]

    async def save(self, domain: CustomDomain) -> None:
        await self._col.replace_one({"_id": domain.id}, _domain_doc(domain), upsert=True)

    async def list_pending(self) -> Sequence[CustomDomain]:
        return [_domain(d) async for d in self._col.find({"status": CustomDomainStatus.PENDING_ADMIN.value})]


