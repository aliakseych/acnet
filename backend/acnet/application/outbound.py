"""Use cases: outbound mail moderation (rule 6)."""

from __future__ import annotations

from collections.abc import AsyncIterable, AsyncIterator, Iterable

from acnet.application.context import Deps, Notify, new_id, require_admin, require_verified
from acnet.application.ports import MailDeliveryError, OutgoingFile, OutgoingMail, UploadedFile
from acnet.domain.errors import Forbidden, InvalidState, NoAdminConfigured, NotFound, ValidationFailed
from acnet.domain.mailbox import MailboxStatus
from acnet.domain.outbound import OutboundFile, OutboundRequest
from acnet.domain.user import User

_ADDRESS_HINT = "@"


class SubmitOutbound:
    def __init__(self, deps: Deps) -> None:
        self._d = deps
        self._notify = Notify(deps)

    async def __call__(
        self,
        telegram_id: int,
        *,
        mailbox_id: str,
        to: str,
        subject: str,
        body: str,
        files: AsyncIterable[UploadedFile] | Iterable[UploadedFile] = (),
    ) -> OutboundRequest:
        user = await require_verified(self._d, telegram_id)
        mailbox = await self._d.mailboxes.get(mailbox_id)
        if mailbox is None:
            raise NotFound("mailbox not found")
        if mailbox.owner_id != user.id:
            raise Forbidden("not your mailbox")
        if mailbox.status is not MailboxStatus.ACTIVE or mailbox.address is None:
            raise InvalidState("mailbox is not active", code="mailbox_not_active")
        recipient = to.strip()
        if _ADDRESS_HINT not in recipient or any(c.isspace() for c in recipient):
            raise ValidationFailed("invalid recipient", code="invalid_recipient")

        if not self._d.admin_ids:
            raise NoAdminConfigured("no admin configured")

        outbound_id = new_id()
        # Files stream from the request into the first admin's chat; only Telegram file_ids are
        # kept and the other admins receive the same file_ids.
        relay_chat = self._d.admin_ids[0]
        stored: list[OutboundFile] = []
        total = 0
        limits = self._d.limits
        try:
            async for upload in _each(files):
                if len(stored) >= limits.outbound_max_files:
                    raise ValidationFailed("too many files", code="too_many_files")
                relayed = await self._d.notifier.relay_file(relay_chat, upload)
                total += relayed.size
                if total > limits.outbound_max_bytes:
                    raise ValidationFailed("attachments too large", code="file_too_large")
                stored.append(OutboundFile(name=relayed.name, size=relayed.size, file_id=relayed.file_id))
                for other in self._d.admin_ids[1:]:
                    await self._d.notifier.send_document_by_id(other, relayed.file_id, caption=relayed.name)
        except Exception:
            await self._notify.admins(
                "admin.outbound_aborted", to=recipient, subject=subject, files_count=len(stored)
            )
            raise

        outbound = OutboundRequest(
            id=outbound_id,
            owner_id=user.id,
            mailbox_id=mailbox.id,
            mailbox_address=mailbox.address,
            to=recipient,
            subject=subject,
            body=body,
            created_at=self._d.now(),
            files=tuple(stored),
        )
        await self._d.outbound.save(outbound)
        await self._notify.admins(
            "admin.outbound_request",
            buttons=[[("btn.approve", f"out:approve:{outbound.id}"), ("btn.deny", f"out:deny:{outbound.id}")]],
            sender_address=mailbox.address,
            sender_name=_sender_name(user),
            to=recipient,
            subject=subject,
            files_count=len(stored),
            file_ids=", ".join(f.file_id for f in stored),
        )
        return outbound

async def _each(files: AsyncIterable[UploadedFile] | Iterable[UploadedFile]) -> AsyncIterator[UploadedFile]:
    if isinstance(files, AsyncIterable):
        async for upload in files:
            yield upload
    else:
        for upload in files:
            yield upload


class DecideOutbound:
    def __init__(self, deps: Deps) -> None:
        self._d = deps
        self._notify = Notify(deps)

    async def __call__(self, admin_telegram_id: int, outbound_id: str, approve: bool) -> OutboundRequest:
        require_admin(self._d, admin_telegram_id)
        outbound = await self._d.outbound.get(outbound_id)
        if outbound is None:
            raise NotFound("outbound not found")
        owner = await self._d.users.get_by_id(outbound.owner_id)

        if not approve:
            outbound = outbound.deny()
            await self._d.outbound.save(outbound)
            await self._notify_owner(owner, "user.outbound_denied", to=outbound.to, subject=outbound.subject)
            return outbound

        outbound = outbound.approve()
        mail = await self._build_mail(outbound, owner)
        try:
            await self._d.mail.send(mail)
        except MailDeliveryError:
            outbound = outbound.mark_failed()
            key = "user.outbound_failed"
        else:
            outbound = outbound.mark_sent()
            key = "user.outbound_sent"
        await self._d.outbound.save(outbound)
        await self._notify_owner(owner, key, to=outbound.to, subject=outbound.subject)
        return outbound

    async def _build_mail(self, outbound: OutboundRequest, owner: User | None) -> OutgoingMail:
        files = [
            OutgoingFile(name=f.name, url=await self._d.notifier.file_url(f.file_id), size=f.size)
            for f in outbound.files
        ]
        return OutgoingMail(
            sender=outbound.mailbox_address,
            sender_name=_sender_name(owner) if owner else "",
            to=[outbound.to],
            subject=outbound.subject,
            body=outbound.body,
            files=files,
        )

    async def _notify_owner(self, owner: User | None, key: str, **params: object) -> None:
        if owner is not None:
            await self._notify.user(owner, owner.telegram_id, key, **params)


def _sender_name(user: User) -> str:
    name = user.display_name or user.original_name
    return f"{name.first} {name.last}" if name else ""
