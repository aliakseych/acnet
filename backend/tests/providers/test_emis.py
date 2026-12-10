import logging

import httpx
import pytest
import respx

from acnet.application.ports import InvalidCredentials, ProviderUnavailable, VerifiedIdentity
from acnet.infrastructure.providers.emis import EmisIdentityProvider, EmisRepository

BASE = "https://emis.edu.uz/api/v1/"
LOGIN_URL = BASE + "student-profiles/login/"
PROFILE_URL = BASE + "student-profiles/profile/"
PASSWORD = "S3cret-emis-pass"

PROFILE_BODY = {
    "result": {
        "id": 42,
        "citizen": {"first_name": "Ali", "last_name": "Karimov", "middle_name": "V"},
        "institution_id": 10815,
        "edu_group_id": 7,
        "edu_group": {"name": "9-A"},
        "institution": {"name": {"uz": "1-maktab", "ru": "Школа 1", "en": None}},
    }
}


def _provider() -> EmisIdentityProvider:
    return EmisIdentityProvider(EmisRepository(httpx.AsyncClient(), BASE))


@pytest.mark.asyncio
async def test_emis_success_maps_profile_to_identity():
    with respx.mock(assert_all_called=True) as mock:
        mock.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, json={"result": {"access_token": "tok-1"}})
        )
        profile = mock.get(PROFILE_URL).mock(return_value=httpx.Response(200, json=PROFILE_BODY))

        identity = await _provider().verify("401234567", PASSWORD, extra={})

        assert profile.calls.last.request.headers["Authorization"] == "tok-1"
    assert identity == VerifiedIdentity(
        provider="emis",
        external_user_id="42",
        first_name="Ali",
        last_name="Karimov",
        institution_external_id="10815",
        institution_name="1-maktab",
        role="student",
    )


@pytest.mark.asyncio
async def test_emis_rejected_login_raises_invalid_credentials():
    with respx.mock(assert_all_called=False) as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(400, json={"error": "bad"}))
        profile = mock.get(PROFILE_URL).mock(return_value=httpx.Response(200, json=PROFILE_BODY))

        with pytest.raises(InvalidCredentials):
            await _provider().verify("401234567", PASSWORD, extra={})

        assert not profile.called


@pytest.mark.asyncio
async def test_emis_unreachable_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(side_effect=httpx.ConnectError("down"))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("401234567", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_emis_server_error_on_login_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(503))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("401234567", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_emis_profile_failure_after_login_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(
            return_value=httpx.Response(200, json={"result": {"access_token": "tok-1"}})
        )
        mock.get(PROFILE_URL).mock(return_value=httpx.Response(500))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("401234567", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_emis_never_logs_password(caplog):
    caplog.set_level(logging.DEBUG)
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(400))
        with pytest.raises(InvalidCredentials) as info:
            await _provider().verify("401234567", PASSWORD, extra={})

    assert PASSWORD not in caplog.text
    assert PASSWORD not in repr(info.value)
