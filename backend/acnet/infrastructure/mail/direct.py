"""Direct-to-MX outbound delivery with DKIM (implements application.ports.MailSender)."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Sequence
from email import policy

import aiosmtplib
import dns.exception
import httpx

from acnet.application.ports import MailDeliveryError, OutgoingFile, OutgoingMail
from acnet.infrastructure.dns.mx import Resolver, resolve_mx
from acnet.infrastructure.mail.dkim import sign_message
from acnet.infrastructure.mail.mime import build_message

SMTP_PORT = 25
SMTP_TIMEOUT = 30.0
CHUNK = 64 * 1024


class DirectMxSender:
    def __init__(
        self,
        *,
        resolver: Resolver,
        http: httpx.AsyncClient,
        dkim_selector: str,
        dkim_domain: str,
        dkim_private_key_pem: bytes,
        helo_hostname: str,
        max_bytes: int,
    ) -> None:
        self._resolver = resolver
        self._http = http
        self._selector = dkim_selector
        self._dkim_domain = dkim_domain
        self._key = dkim_private_key_pem
        self._helo = helo_hostname
        self._max_bytes = max_bytes

    async def send(self, mail: OutgoingMail) -> None:
        attachments = await self._fetch_files(mail.files)
        message = build_message(mail, attachments).as_bytes(policy=policy.SMTP)
        signed = sign_message(
            message,
            domain=mail.sender.rsplit("@", 1)[1],
            selector=self._selector,
            private_key_pem=self._key,
        )
        for domain, recipients in _group_by_domain(mail.to).items():
            await self._deliver_to_domain(domain, mail.sender, recipients, signed)

    async def _fetch_files(self, files: Sequence[OutgoingFile]) -> list[tuple[str, bytes]]:
        if sum(f.size for f in files) > self._max_bytes:
            raise MailDeliveryError("attachments exceed size limit")
        fetched: list[tuple[str, bytes]] = []
        budget = self._max_bytes
        for f in files:
            data = await self._fetch_one(f.url, budget)
            budget -= len(data)
            fetched.append((f.name, data))
        return fetched

    async def _fetch_one(self, url: str, budget: int) -> bytes:
        try:
            async with self._http.stream("GET", url) as response:
                response.raise_for_status()
                buf = bytearray()
                async for chunk in response.aiter_bytes(CHUNK):
                    buf.extend(chunk)
                    if len(buf) > budget:
                        raise MailDeliveryError("attachments exceed size limit")
                return bytes(buf)
        except httpx.HTTPError as exc:
            raise MailDeliveryError(f"attachment fetch failed: {type(exc).__name__}") from exc

    async def _deliver_to_domain(self, domain: str, sender: str, recipients: list[str], message: bytes) -> None:
        try:
            mx_hosts = await resolve_mx(self._resolver, domain)
        except dns.exception.DNSException as exc:
            raise MailDeliveryError(f"MX lookup failed for {domain}: {type(exc).__name__}") from exc

        last_error = "no MX hosts"
        for host in mx_hosts:
            try:
                await aiosmtplib.send(
                    message,
                    hostname=host,
                    port=SMTP_PORT,
                    sender=sender,
                    recipients=recipients,
                    local_hostname=self._helo,
                    timeout=SMTP_TIMEOUT,
                    start_tls=None,  # opportunistic STARTTLS
                )
                return
            except (aiosmtplib.SMTPException, OSError, asyncio.TimeoutError) as exc:
                last_error = f"{host}: {type(exc).__name__}"
        raise MailDeliveryError(f"delivery to {domain} failed ({last_error})")


def _group_by_domain(addresses: Sequence[str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for address in addresses:
        groups[address.rsplit("@", 1)[1].lower()].append(address)
    return groups
