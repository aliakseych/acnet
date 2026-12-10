# acnet.uz — architecture contract (frozen for parallel work)

delivery_mode: standard. Monorepo, MIT, public.

## Product
Free institutional email for Uzbek schools, lyceums, technical schools, colleges and universities.
Mail has **no storage**: inbound mail to `<local>@<slug>.acnet.uz` (or a verified custom domain)
is relayed to the owner's Telegram chat by the bot; outbound letters go through admin moderation.

## Layout
| Path | Owner stack |
|---|---|
| `backend/` | Python 3.12, uv, package `acnet`: FastAPI (mini-app API + Telegram webhook), aiogram 3, pymongo async (`AsyncMongoClient`), aiosmtpd (inbound SMTP :25), aiosmtplib + dkimpy (direct MX outbound with DKIM), dnspython |
| `backend/acnet/domain` | entities, value objects, domain errors — pure, no I/O |
| `backend/acnet/application` | use cases (services) + `ports.py` (Protocols). Depends on domain only |
| `backend/acnet/infrastructure` | `mongo/`, `memory/` (in-memory repos for tests), `providers/` (EMIS, Kundalik/eMaktab, HEMIS), `mail/`, `dns/`, `telegram/` |
| `backend/acnet/interfaces` | `http/` (FastAPI routers), `bot/` (aiogram handlers, admin callbacks), `smtp/` (aiosmtpd handler) |
| `backend/acnet/locales/<lang>.json` | bot strings |
| `webapp/` | Telegram Mini App, Vite + React + TS + Tailwind; started from `~/Projects/components/templates/telegram-app`, components from `~/Projects/components/` |
| `site/` | Astro + React islands + Tailwind, `acnet.uz`; starts from `~/Projects/components/templates/admissions-landing` look |
| `brand/` | HyperFrames sources for icon, banner, og image, bot photo; renders copied to `site/public/brand`, `webapp/public/brand`, `backend/assets`, `misc/images` |
| `config/botconfig.json` | **all** brand strings, bot username, domains, colors, icon paths, enabled providers, limits. Nothing brand-specific is hardcoded. |
| `legal/{tos,privacy}.<lang>.md` | ToS / Privacy, editable files, served by API and site |
| `deploy/` | `compose.yaml` (mongo, backend, webapp, site, caddy), `Caddyfile` |

## Languages
Codes everywhere: `uz` (Latin), `ru`, `en`, `kaa` (Karakalpak), `tg` (Tajik), `kk` (Kazakh), `ky` (Kyrgyz). Default `uz`.

## Visual identity
Academic: font **Libertinus Serif** (headings) + **Inter** (UI body). Colors (also in botconfig):
navy `#14213D`, oxford ink `#1F2A44`, parchment `#F7F3EA`, gold `#B08D57`, burgundy `#7A1F2B`, muted `#6B7280`.

## Env (backend)
`BOT_TOKEN`, `WEBHOOK_SECRET`, `ADMIN_IDS` (comma list of Telegram user ids), `MONGO_URL`, `MONGO_DB=acnet`,
`PUBLIC_API_URL` (https://app.acnet.uz), `CONFIG_PATH=config/botconfig.json`, `LEGAL_DIR=legal`,
`DKIM_SELECTOR=acnet`, `DKIM_PRIVATE_KEY_PATH`, `SMTP_LISTEN_PORT=25`, `SMTP_HOSTNAME=mx.acnet.uz`,
`EMIS_GATEWAY_URL`, `KUNDALIK_BASE_URL`, `HEMIS_BASE_URL_TEMPLATE`.

## Mongo collections
`users`, `institutions`, `mailboxes`, `transfers`, `outbound`, `custom_domains`.

## Domain rules
1. **Verification**: user submits provider + login + password in mini app. Backend calls provider `login` then `getme`;
   credentials live only in memory for that call, never stored or logged. Stored: provider, external id, first/last name
   (original), institution external id + name. `display_name` defaults to original; user may edit it.
2. **Institution**: keyed by `(provider, external_institution_id)`. First verified user of unknown institution → status
   `pending`, admin notified in Telegram with inline button "Set domain". Admin replies with slug (`^[a-z0-9-]{2,40}$`,
   unique, not reserved: `www app api mx mail admin`) → status `active`, domain `<slug>.acnet.uz`. Admin may reject → users notified.
3. **Personal mailbox**: local part = transliterated `first.last` (lowercase ascii, `[a-z0-9.-]`). If display name equals
   original name → auto-approved (active immediately if institution active, else `pending_domain` and activated on
   domain confirmation). If display name changed → `pending_admin`, admin approves/denies.
4. **Custom mailbox** (e.g. `counselor@200maktab.acnet.uz`): requested with free local part → `pending_admin`.
5. **Transfer**: requesting a local part already owned → creates `transfer` with optional message; notification with the
   message to previous owner **and** admin. Previous owner accepts/declines; admin approves/denies. Moves on owner-accept + admin-approve.
   Any denial → requester notified.
6. **Outbound**: user writes to/subject/body + files in mini app → API relays files straight to the admin chat
   (`sendDocument`, multipart streamed from the request, never written to disk, never parsed) and stores only Telegram
   `file_id`s. Admin approves/denies. On approve, sender fetches files via Bot API `getFile` link and sends via direct MX
   with DKIM. On deny → user notified.
7. **Inbound**: SMTP accepts RCPT only for active mailboxes on active domains; relays text body + attachments to owner's chat. Size cap from config.
8. **Custom domain** (institution or personal scope): user adds domain → backend returns records
   `MX 10 mx.acnet.uz` and `TXT acnet-verify=<token>` on `_acnet.<domain>`; user presses Check → backend validates via DNS →
   status `pending_admin` → admin approves per organization → `active`.
9. Every denial anywhere → requester gets a Telegram notification.

## HTTP API (prefix `/api/v1`, auth header `Authorization: tma <Telegram initData>`, validated with HMAC of BOT_TOKEN, max age 24h)
Errors: `{"error": {"code": str, "message": str}}` with 400/401/403/404/409/422.

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/config` (no auth) | – | public botconfig subset |
| GET | `/legal/{doc}?lang=` (no auth) | doc ∈ tos, privacy | `{lang, markdown}` |
| GET | `/me` | – | `Me` |
| PATCH | `/me` | `{display_name?: {first,last}, locale?}` | `Me` |
| GET | `/providers` | – | `[{id: "emis"\|"kundalik"\|"hemis", title}]` |
| POST | `/verify` | `{provider, login, password, hemis_university?: str}` | `Me` |
| GET | `/mailboxes` | – | `[Mailbox]` |
| POST | `/mailboxes` | `{kind: "personal"\|"custom", local_part?, message?}` | `{mailbox?: Mailbox, transfer?: Transfer}` |
| DELETE | `/mailboxes/{id}` | – | 204 |
| GET | `/transfers` | – | `[Transfer]` (incoming + outgoing) |
| POST | `/transfers/{id}/respond` | `{accept: bool}` | `Transfer` |
| GET | `/outbound` | – | `[Outbound]` |
| POST | `/outbound` | multipart: `mailbox_id, to, subject, body, files[]` | `Outbound` |
| GET | `/domains` | – | `[CustomDomain]` |
| POST | `/domains` | `{domain, scope: "institution"\|"personal"}` | `CustomDomain` |
| POST | `/domains/{id}/check` | – | `CustomDomain` |
| POST | `/telegram/webhook` | Telegram update, header `X-Telegram-Bot-Api-Secret-Token` | 200 |

Shapes:
- `Me {id, telegram_id, locale, verified: bool, provider?, original_name?: {first,last}, display_name?: {first,last}, institution?: Institution}`
- `Institution {id, name, provider, status: "pending"|"active"|"rejected", domain?}`
- `Mailbox {id, address, local_part, domain, kind, status: "pending_domain"|"pending_admin"|"active"|"denied"}`
- `Transfer {id, address, from_user_name, to_user_name, message?, owner_decision: "pending"|"accepted"|"declined", admin_decision: same+"approved"|"denied", status: "pending"|"completed"|"denied", direction: "incoming"|"outgoing"}`
- `Outbound {id, mailbox_address, to, subject, status: "pending"|"approved"|"sent"|"denied"|"failed", files: [{name, size}], created_at}`
- `CustomDomain {id, domain, scope, status: "pending_dns"|"pending_admin"|"active"|"rejected", records: [{type, name, value}]}`

## Bot startup (on app start)
`setWebhook(PUBLIC_API_URL + /api/v1/telegram/webhook, secret_token)`, `setChatMenuButton(web_app=app url)`,
`setMyDescription` / `setMyShortDescription` / `setMyName` per language from botconfig, `setMyCommands`.
Profile photo cannot be set by Bot API — `docs/selfhost.md` explains uploading `backend/assets/bot-photo.png` via BotFather.

## Identity providers port (`acnet.application.ports.IdentityProvider`)
`async def verify(login, password, *, extra: dict) -> VerifiedIdentity` raising `InvalidCredentials` / `ProviderUnavailable`.
Each provider = repository-like adapter + service, replaceable via `config.providers` and env base URLs; tests use `respx`.
