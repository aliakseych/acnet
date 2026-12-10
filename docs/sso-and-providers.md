# Identity providers and SSO

Users prove that they belong to an institution by logging in to a provider and reading their profile. acnet.uz supports three providers today: EMIS, Kundalik / eMaktab and HEMIS. You can add another one by implementing the port.

## The port

The application layer depends only on `IdentityProvider` in `backend/acnet/application/ports.py`:

```python
class IdentityProvider(Protocol):
    id: str

    async def verify(self, login: str, password: str, *, extra: dict) -> VerifiedIdentity:
        """Log in, read the profile (getme), return identity. Never persist or log credentials."""
```

The method raises:

- `InvalidCredentials` when the provider rejects the login or password;
- `ProviderUnavailable` when the provider is unreachable or returns an unexpected response.

`VerifiedIdentity` carries the provider id, the external user id, original first and last name, the external institution id and name, and optionally the role (`student`, `teacher`, and so on).

## Rules every provider must follow

1. **Credentials are used once.** Pass the login and password to the provider, read the profile, and drop them. Do not store them, cache them, put them in logs, or include them in exceptions.
2. **Use the provider's own login and profile calls.** Verification calls `login` and then `getme` (or the equivalent) so that the identity comes from the provider.
3. **Stored data is minimal.** Only the provider id, external user id, original names, external institution id and name are kept.
4. **Errors are mapped.** Wrong credentials become `InvalidCredentials`. Timeouts, 5xx responses and unexpected payloads become `ProviderUnavailable`.
5. **Base URLs come from configuration.** Read them from environment variables, not from constants.

## Steps to add a provider

1. **Register it in configuration.** Add an entry to `providers` in `config/botconfig.json`:

   ```json
   "providers": {
     "newsys": { "enabled": true, "title": "NewSys" }
   }
   ```

2. **Write tests first.** Create tests in `backend/tests/` that use `respx` to mock the provider's HTTP API. Cover a successful login, a wrong password, a provider outage and an unexpected payload.
3. **Implement the adapter.** Add `backend/acnet/infrastructure/providers/newsys.py`. It implements `IdentityProvider` with `id = "newsys"`. Reuse `_http.py` for timeouts and error mapping.
4. **Register the adapter.** Add it to `providers/registry.py`. Make the base URL an environment variable (for example `NEWSYS_BASE_URL`) and document it in `deploy/.env.example`.
5. **Add strings.** Provider titles come from `botconfig.json`. Any new user-facing text must exist in all seven languages: `uz`, `ru`, `en`, `kaa`, `tg`, `kk`, `ky`.
6. **Check the API.** `GET /api/v1/providers` lists enabled providers from configuration. `POST /api/v1/verify` accepts `provider`. If the provider needs an extra input (like HEMIS university), pass it through `extra`.
7. **Document the provider** in this file if it needs operator-specific settings.

## Adding SSO (OIDC, SAML)

Single sign-on does not use a login and password, so the port changes shape:

- For **OpenID Connect**, the mini app opens the provider's authorization page. The backend exchanges the code for tokens at the token endpoint, validates the ID token signature and `aud`, and then reads `userinfo` for the profile. Keep the client secret in the environment, never in configuration files.
- For **SAML**, the provider posts a signed assertion to an ACS endpoint. Validate the signature against the provider certificate and check `NotBefore`/`NotOnOrAfter` and the audience.

Either way:

- The provider adapter still returns a `VerifiedIdentity`. Only the transport changes, so the domain rules do not change.
- Do not store the provider's tokens beyond the single verification request, unless a use case explicitly requires them, and that change needs a contract update first.
- Coordinate changes with `docs/contract.md` before implementation.

## Current providers

| Id | Title | Base URL setting |
|---|---|---|
| `emis` | EMIS | `EMIS_GATEWAY_URL` |
| `kundalik` | Kundalik / eMaktab | `KUNDALIK_BASE_URL` |
| `hemis` | HEMIS | `HEMIS_BASE_URL_TEMPLATE` (the university is substituted into the template) |
