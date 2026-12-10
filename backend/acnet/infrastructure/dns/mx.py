"""MX lookup shared by outbound delivery and custom-domain verification."""

from __future__ import annotations

import random
from itertools import groupby
from typing import Any, Protocol

import dns.resolver


class Resolver(Protocol):
    """Subset of dns.asyncresolver.Resolver used here (kept as a Protocol so tests can fake it)."""

    async def resolve(self, qname: str, rdtype: str = ..., *args: Any, **kwargs: Any) -> Any: ...


def normalize_host(name: str) -> str:
    return name.rstrip(".").lower()


async def resolve_mx(resolver: Resolver, domain: str) -> list[str]:
    """MX hosts for `domain`, lowest preference first (RFC 5321 §5.1); equal preferences shuffled.

    A domain without MX records falls back to its own address record (RFC 5321 §5.1 implicit MX).
    """
    try:
        answer = await resolver.resolve(domain, "MX")
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        return [normalize_host(domain)]

    records = sorted(answer, key=lambda rr: rr.preference)
    hosts: list[str] = []
    for _, group in groupby(records, key=lambda rr: rr.preference):
        same_pref = [normalize_host(str(rr.exchange)) for rr in group]
        random.shuffle(same_pref)
        hosts.extend(same_pref)
    return hosts
