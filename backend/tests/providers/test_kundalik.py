import logging

import httpx
import pytest
import respx

from acnet.application.ports import InvalidCredentials, ProviderUnavailable, VerifiedIdentity
from acnet.infrastructure.providers.kundalik import KundalikIdentityProvider, KundalikRepository

BASE = "https://api.kundalik.com"
LOGIN_URL = BASE + "/v2/authorizations/bycredentials"
ME_URL = BASE + "/v2/users/me"
SCHOOLS_URL = BASE + "/v2/users/me/schools"
SCHOOL_URL = BASE + "/v2/schools/1000002283077"
PASSWORD = "S3cret-kundalik-pass"


def _provider() -> KundalikIdentityProvider:
    return KundalikIdentityProvider(KundalikRepository(httpx.AsyncClient(), BASE))


def _ok_login(mock: respx.MockRouter) -> None:
    mock.post(LOGIN_URL).mock(
        return_value=httpx.Response(200, json={"accessToken": "kd-tok"})
    )


@pytest.mark.asyncio
async def test_kundalik_success_maps_user_and_school_to_identity():
    with respx.mock(assert_all_called=True) as mock:
        _ok_login(mock)
        me = mock.get(ME_URL).mock(
            return_value=httpx.Response(
                200, json={"id": 77, "firstName": "Dilnoza", "lastName": "Rahimova"}
            )
        )
        mock.get(SCHOOLS_URL).mock(return_value=httpx.Response(200, json=[1000002283077]))
        mock.get(SCHOOL_URL).mock(
            return_value=httpx.Response(200, json={"id": 1000002283077, "name": "Maktab 200"})
        )

        identity = await _provider().verify("dilnoza", PASSWORD, extra={})

        assert me.calls.last.request.headers["Authorization"] == "Bearer kd-tok"
    assert identity == VerifiedIdentity(
        provider="kundalik",
        external_user_id="77",
        first_name="Dilnoza",
        last_name="Rahimova",
        institution_external_id="1000002283077",
        institution_name="Maktab 200",
        role=None,
    )


@pytest.mark.asyncio
async def test_kundalik_rejected_credentials_raise_invalid_credentials():
    with respx.mock(assert_all_called=False) as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(401))
        me = mock.get(ME_URL).mock(return_value=httpx.Response(200, json={}))

        with pytest.raises(InvalidCredentials):
            await _provider().verify("dilnoza", PASSWORD, extra={})

        assert not me.called


@pytest.mark.asyncio
async def test_kundalik_unreachable_raises_provider_unavailable():
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(side_effect=httpx.ConnectTimeout("slow"))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("dilnoza", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_kundalik_server_error_raises_provider_unavailable():
    with respx.mock() as mock:
        _ok_login(mock)
        mock.get(ME_URL).mock(return_value=httpx.Response(502))

        with pytest.raises(ProviderUnavailable):
            await _provider().verify("dilnoza", PASSWORD, extra={})


@pytest.mark.asyncio
async def test_kundalik_never_logs_password(caplog):
    caplog.set_level(logging.DEBUG)
    with respx.mock() as mock:
        mock.post(LOGIN_URL).mock(return_value=httpx.Response(400))
        with pytest.raises(InvalidCredentials) as info:
            await _provider().verify("dilnoza", PASSWORD, extra={})

    assert PASSWORD not in caplog.text
    assert PASSWORD not in repr(info.value)
