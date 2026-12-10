"""DNS checks for custom domains (implements application.ports.DnsVerifier)."""

from __future__ import annotations

import dns.asyncresolver
import dns.exception

from acnet.application.ports import DnsCheck
from acnet.infrastructure.dns.mx import Resolver, normalize_host


class DnsVerifierImpl:
    def __init__(self, mx_host: str, resolver: Resolver | None = None) -> None:
        self._mx_host = normalize_host(mx_host)
        self._resolver: Resolver = resolver or dns.asyncresolver.Resolver()

    async def check(self, domain: str, *, token: str) -> DnsCheck:
        return DnsCheck(
            mx_ok=await self._mx_points_to_us(domain),
            txt_ok=await self._txt_has_token(domain, token),
        )

    async def _mx_points_to_us(self, domain: str) -> bool:
        try:
            answer = await self._resolver.resolve(domain, "MX")
        except dns.exception.DNSException:
            return False
        return any(normalize_host(str(rr.exchange)) == self._mx_host for rr in answer)

    async def _txt_has_token(self, domain: str, token: str) -> bool:
        expected = f"acnet-verify={token}"
        try:
            answer = await self._resolver.resolve(f"_acnet.{domain}", "TXT")
        except dns.exception.DNSException:
            return False
        # A TXT record may be split into several strings; they concatenate before comparison.
        return any(b"".join(rr.strings).decode("ascii", "replace") == expected for rr in answer)
