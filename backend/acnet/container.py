"""Composition root: wires repositories, adapters and use cases once for every interface (HTTP, bot, SMTP)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from acnet.application.context import Deps, Limits
from acnet.application.domains import AddCustomDomain, CheckCustomDomain, DecideCustomDomain
from acnet.application.institutions import RejectInstitution, SetInstitutionDomain
from acnet.application.mailboxes import (
    DecideMailbox,
    DecideTransfer,
    DeleteMailbox,
    RequestMailbox,
    ResolveRecipient,
    RespondTransfer,
)
from acnet.application.outbound import DecideOutbound, SubmitOutbound
from acnet.application.ports import DnsVerifier, IdentityProvider, MailSender, Notifier, Translator
from acnet.application.users import UpdateProfile, VerifyUser
from acnet.config import BotConfig, Settings


@dataclass(frozen=True, slots=True)
class Container:
    settings: Settings
    config: BotConfig
    store: Any
    notifier: Notifier
    translator: Translator
    admin_ids: tuple[int, ...]
    providers: Mapping[str, IdentityProvider]

    verify_user: VerifyUser
    update_profile: UpdateProfile
    request_mailbox: RequestMailbox
    delete_mailbox: DeleteMailbox
    respond_transfer: RespondTransfer
    decide_transfer: DecideTransfer
    decide_mailbox: DecideMailbox
    resolve_recipient: ResolveRecipient
    submit_outbound: SubmitOutbound
    decide_outbound: DecideOutbound
    add_custom_domain: AddCustomDomain
    check_custom_domain: CheckCustomDomain
    decide_custom_domain: DecideCustomDomain
    set_institution_domain: SetInstitutionDomain
    reject_institution: RejectInstitution

    async def list_pending(self) -> list[Any]:
        """Everything waiting on an admin decision, as bot PendingItem rows."""
        from acnet.interfaces.bot.admin import PendingItem  # local import: bot package imports this module

        items: list[Any] = []
        for inst in await self.store.institutions.list_pending():
            items.append(PendingItem(entity="inst", object_id=inst.id, title=inst.name))
        for mbx in await self.store.mailboxes.list_pending():
            items.append(PendingItem(entity="mbx", object_id=mbx.id, title=mbx.address or mbx.id))
        for trf in await self.store.transfers.list_pending():
            items.append(PendingItem(entity="trf", object_id=trf.id, title=trf.id))
        for out in await self.store.outbound.list_pending():
            items.append(PendingItem(entity="out", object_id=out.id, title=out.subject))
        for dom in await self.store.custom_domains.list_pending():
            items.append(PendingItem(entity="dom", object_id=dom.id, title=dom.domain))
        return items


def build_container(
    settings: Settings,
    config: BotConfig,
    store: Any,
    notifier: Notifier,
    translator: Translator,
    providers: Mapping[str, IdentityProvider],
    mail_sender: MailSender,
    dns_verifier: DnsVerifier,
) -> Container:
    admin_ids = settings.admin_ids
    deps = Deps(
        users=store.users,
        institutions=store.institutions,
        mailboxes=store.mailboxes,
        transfers=store.transfers,
        outbound=store.outbound,
        custom_domains=store.custom_domains,
        notifier=notifier,
        translate=translator,
        identity_providers=providers,
        dns=dns_verifier,
        mail=mail_sender,
        admin_ids=admin_ids,
        reserved_slugs=frozenset(config.reserved_slugs),
        root_domain=config.brand.root_domain,
        mx_host=config.brand.mx_host,
        languages=frozenset(config.languages),
        default_locale=config.default_language,
        limits=Limits(
            custom_mailboxes_per_user=config.limits.custom_mailboxes_per_user,
            outbound_max_files=config.limits.outbound_max_files,
            outbound_max_bytes=config.limits.outbound_max_bytes,
        ),
    )
    return Container(
        settings=settings,
        config=config,
        store=store,
        notifier=notifier,
        translator=translator,
        admin_ids=admin_ids,
        providers=providers,
        verify_user=VerifyUser(deps),
        update_profile=UpdateProfile(deps),
        request_mailbox=RequestMailbox(deps),
        delete_mailbox=DeleteMailbox(deps),
        respond_transfer=RespondTransfer(deps),
        decide_transfer=DecideTransfer(deps),
        decide_mailbox=DecideMailbox(deps),
        resolve_recipient=ResolveRecipient(deps),
        submit_outbound=SubmitOutbound(deps),
        decide_outbound=DecideOutbound(deps),
        add_custom_domain=AddCustomDomain(deps),
        check_custom_domain=CheckCustomDomain(deps),
        decide_custom_domain=DecideCustomDomain(deps),
        set_institution_domain=SetInstitutionDomain(deps),
        reject_institution=RejectInstitution(deps),
    )
