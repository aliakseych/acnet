import logging

import httpx
import pytest
import respx

from acnet.application.ports import InvalidCredentials, ProviderUnavailable, VerifiedIdentity
from acnet.infrastructure.providers.hemis import HemisIdentityProvider, HemisRepository

BASE = "https://student.tsue.uz/rest/v1/"
LOGIN_URL = BASE + "auth/login"
ME_URL = BASE + "account/me"
PASSWORD = "S3cret-hemis-pass"
EXTRA = {"hemis_university": "tsue"}

ME_BODY = {
    "success": True,
    "data": {
        "id": 5001,
        "first_name": "Jasur",
        "second_name": "Toshmatov",
        "third_name": "B",
        "student_id_number": "390123456",
        "university": "Tashkent State University",
    },
}


def _provider() -> HemisIdentityProvider:
    return HemisIdentityProvider(
        HemisRepository(httpx.AsyncClient(), "https://student.{university}.uz/rest/v1/")
    )


@pytest.mark.asyncio
async def test_hemis_success_maps_account_to_identity():
    with respx.mock(assert_all_called=True) as mock:
        mock.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, json={"success": True, "data": {"token": "hm-tok"}})
        )
        me = mock.get(ME_URL).mock(return_value=httpx.Response(200, json=ME_BODY))

        identity = await _provider().verify("390123456", PASSWORD, extra=EXTRA)

        assert me.calls.last.request.headers["Authorization"] == "Bearer hm-tok"
    assert identity == VerifiedIdentity(
        provider="hemis",
        external_user_id="5001",
        first_name="Jasur",
        last_name="Toshmatov",
        institution_external_id="tsue",
        institution_name="Tashkent State University",
        role="student",
    )


@pytest.mark.asyncio
async def test_hemis_rejected_login_raises_invalid_credentials():
    with respx.mock(assert_all_called=False) as mock:
        mock.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, json={"success": False, "error": "bad login"})
        )
        me = mock.get(ME_URL).mock(return_value=httpx.Response(200, json=ME_BODY))

        with pytest.raises(InvalidCredentials):
            await _provider().verify("390123456", PASSWORD, extra=EXTRA)

        assert not me.called


@pytest.mark.asyncio
async def test_hemis_unauthorized_status_raises_invalid_credentials():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(401))

        with pytest.raises(InvalidCredentials):
            await _provider().verify("390123456", PASSWORD, extra=EXTRA)


@pytest.mark.asyncio
async def test_hemis_unreachable_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(side_effect=httpx.ConnectError("down"))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("390123456", PASSWORD, extra=EXTRA)


@pytest.mark.asyncio
async def test_hemis_account_server_error_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, json={"success": True, "data": {"token": "hm-tok"}})
        )
        mock.get(ME_URL).mock(return_value=httpx.Response(503))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("390123456", PASSWORD, extra=EXTRA)


@pytest.mark.asyncio
async def test_hemis_requires_university_in_extra():
    with pytest.raises(ValueError):
        await _provider().verify("390123456", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_hemis_never_logs_password(caplog):
    caplog.set_level(logging.DEBUG)
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(401))
        with pytest.raises(InvalidCredentials) as info:
            await _provider().verify("390123456", PASSWORD, extra=EXTRA)

    assert PASSWORD not in caplog.text
    assert PASSWORD not in repr(info.value)
