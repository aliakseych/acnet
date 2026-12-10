from __future__ import annotations

from types import SimpleNamespace

import dns.resolver
import pytest

from acnet.infrastructure.dns.mx import resolve_mx
from acnet.infrastructure.dns.verifier import DnsVerifierImpl
from tests.mail.fakes import FakeResolver, mx as _mx

MX_HOST = "mx.acnet.uz"


async def test_resolve_mx_orders_by_preference() -> None:
    resolver = FakeResolver(
        {
            ("example.edu", "MX"): [
                _mx("backup.example.edu.", 20),
                _mx("mx1.example.edu.", 10),
                _mx("mx0.example.edu.", 5),
            ]
        }
    )

    hosts = await resolve_mx(resolver, "example.edu")

    assert hosts == ["mx0.example.edu", "mx1.example.edu", "backup.example.edu"]


async def test_resolve_mx_falls_back_to_domain_when_no_mx() -> None:
    hosts = await resolve_mx(FakeResolver({}), "example.edu")
    assert hosts == ["example.edu"]


async def test_verifier_accepts_matching_mx_and_txt() -> None:
    resolver = FakeResolver(
        {
            ("school.uz", "MX"): [_mx("mx.acnet.uz.", 10)],
            ("_acnet.school.uz", "TXT"): [SimpleNamespace(strings=(b"acnet-verify=tok123",))],
        }
    )
    verifier = DnsVerifierImpl(MX_HOST, resolver=resolver)

    result = await verifier.check("school.uz", token="tok123")

    assert result.mx_ok is True
    assert result.txt_ok is True


async def test_verifier_rejects_foreign_mx_and_wrong_token() -> None:
    resolver = FakeResolver(
        {
            ("school.uz", "MX"): [_mx("mx.other.example.", 10)],
            ("_acnet.school.uz", "TXT"): [SimpleNamespace(strings=(b"acnet-verify=old",))],
        }
    )
    verifier = DnsVerifierImpl(MX_HOST, resolver=resolver)

    result = await verifier.check("school.uz", token="tok123")

    assert result.mx_ok is False
    assert result.txt_ok is False


async def test_verifier_joins_split_txt_strings() -> None:
    resolver = FakeResolver(
        {
            ("school.uz", "MX"): [_mx("MX.ACNET.UZ.", 10)],
            ("_acnet.school.uz", "TXT"): [SimpleNamespace(strings=(b"acnet-verify=", b"tok123"))],
        }
    )
    verifier = DnsVerifierImpl(MX_HOST, resolver=resolver)

    result = await verifier.check("school.uz", token="tok123")

    assert result.mx_ok is True
    assert result.txt_ok is True


async def test_verifier_treats_dns_errors_as_unverified() -> None:
    resolver = FakeResolver(
        {
            ("school.uz", "MX"): dns.resolver.NXDOMAIN(),
            ("_acnet.school.uz", "TXT"): dns.resolver.LifetimeTimeout(),
        }
    )
    verifier = DnsVerifierImpl(MX_HOST, resolver=resolver)

    result = await verifier.check("school.uz", token="tok123")

    assert result.mx_ok is False
    assert result.txt_ok is False
