# Self-hosting acnet.uz

This guide is for an organization that runs its own instance of acnet.uz, for example a university that wants its own bot and domain. The public service `acnet.uz` is operated separately.

Everything brand-specific lives in `config/botconfig.json`. Change it before you build the images.

## 1. Requirements

- A Linux server with a public IPv4 address, at least 2 vCPU, 2 GB RAM and 20 GB disk.
- Docker with the Compose plugin.
- Control of the DNS zone for your domain (for example `example.uz`), or a delegated subdomain for acnet (for example `acnet.example.uz`).
- Permission from your hosting provider to receive inbound traffic on TCP port 25. Many cloud providers block port 25 by default and must be asked to open it.
- A Telegram account to create a bot with @BotFather.

## 2. DNS

Pick the zone you control. The examples use `acnet.example.uz` as the root domain and `203.0.113.10` as the server IP.

| Type | Name | Value | Purpose |
|---|---|---|---|
| A | `mx` | `203.0.113.10` | Mail exchanger host name |
| A | `app` | `203.0.113.10` | Mini app and API |
| A | `@` | `203.0.113.10` | Public site |
| A | `*` | `203.0.113.10` | Institution subdomains |
| MX | `@` | `10 mx.acnet.example.uz.` | Route mail for the zone to the server |
| TXT | `@` | `v=spf1 ip4:203.0.113.10 -all` | SPF: only this server sends mail |
| TXT | `_dmarc` | `v=DMARC1; p=quarantine; rua=mailto:postmaster@acnet.example.uz` | DMARC policy |
| TXT | `acnet._domainkey` | value from the DKIM keygen step | DKIM public key |

If you delegate the subdomain only, create these records inside that subdomain and keep the names relative to it.

Wait until the records resolve before continuing:

```bash
dig +short MX acnet.example.uz
dig +short TXT acnet._domainkey.acnet.example.uz
```

## 3. Reverse DNS (PTR)

Ask your hosting provider to set the PTR (reverse DNS) record of `203.0.113.10` to `mx.acnet.example.uz`. Receiving servers check this, and mail without a matching PTR is often rejected.

```bash
dig -x 203.0.113.10 +short   # must print mx.acnet.example.uz.
```

## 4. DKIM key

Generate the signing key with the helper in the backend package:

```bash
cd backend
uv run python -m acnet.infrastructure.mail.dkim_keygen \
  --selector acnet --domain acnet.example.uz --out ../deploy/secrets/dkim.key
```

The script prints the TXT value for `acnet._domainkey`. Add it to DNS, then restrict the private key:

```bash
chmod 600 deploy/secrets/dkim.key
```

Never commit `deploy/secrets/`. The directory is mounted read-only into the backend container at `/run/secrets`.

## 5. Telegram bot

1. Open @BotFather and send `/newbot`. Choose a name and a username ending in `bot`.
2. Copy the token. It becomes `BOT_TOKEN`.
3. Put the bot username into `brand.bot_username` in `config/botconfig.json`.
4. Set the bot name, description and commands per language. The backend sets them on startup from `botconfig.json`, so you can skip the manual steps.
5. **Profile photo.** The Bot API cannot set the profile photo, so upload it manually:
   - Send `/setuserpic` to @BotFather (or open the bot's profile in BotFather and choose the photo option).
   - Upload `backend/assets/bot-photo.png`.
   Note: this file is produced by the `brand/` renders. If it is missing, render the brand assets first.
6. Create a random webhook secret: `openssl rand -hex 32`. It becomes `WEBHOOK_SECRET`.

## 6. Environment and configuration

```bash
cd deploy
cp .env.example .env
```

Fill in:

- `BOT_TOKEN`, `WEBHOOK_SECRET`, `ADMIN_IDS` (your Telegram user ids, comma separated)
- `PUBLIC_API_URL` (for example `https://app.acnet.example.uz`)
- `ACME_EMAIL`
- `SMTP_HOSTNAME` (must equal the MX host name, for example `mx.acnet.example.uz`)

Edit the `Caddyfile` host names to your domains. Replace `acnet.uz` and `app.acnet.uz` with your values, and keep the reserved slugs in `botconfig.json` in sync with the names you use.

## 7. Start

```bash
cd deploy
mkdir -p secrets   # the DKIM key from step 4 must be here
docker compose pull
docker compose up -d
docker compose ps                         # all services healthy
curl -fsS https://app.acnet.example.uz/api/v1/config
```

Check the webhook and inbound port:

```bash
docker compose logs backend | tail -n 50  # look for "webhook set"
nc -vz mx.acnet.example.uz 25             # must connect
```

Send a test letter from an external mail account to an active mailbox and confirm it reaches the owner's Telegram chat.

## 8. Legal texts and server location

- `legal/tos.<lang>.md` and `legal/privacy.<lang>.md` are served by the API. Review and replace the placeholders for your organization before going live. Set your contact address and jurisdiction.
- Personal data of citizens of Uzbekistan must be stored on servers in Uzbekistan under Law ZRU-547 on personal data. Deploy the database and backend on a server in the country, or document the lawful basis for any other location. The privacy text states the server location; update it to match your deployment.

## 9. Updating

```bash
cd deploy
docker compose pull && docker compose up -d
```

Back up `mongo-data` before major upgrades: `docker compose exec mongo mongodump --archive > backup.archive`.

## 10. Troubleshooting

- **Certificate not issued**: check that `*` and the explicit A records point to the server and that ports 80 and 443 are open.
- **Mail rejected by recipients**: check PTR, SPF, DKIM selector and DMARC. Send a test to a mail-tester service.
- **Port 25 blocked**: the hosting provider must open it; acnet cannot receive mail without it.
- **Bot does not respond**: check `WEBHOOK_SECRET` matches the value the backend registered and that `PUBLIC_API_URL` is reachable from the internet.
