# Custom domains

An institution or a person can use its own domain instead of `<slug>.acnet.uz`, for example `school.uz` or `200maktab.example.uz`. The domain is verified through DNS and then approved by an administrator.

Domain scopes:

- **institution**: the domain belongs to the organization. Its mailboxes are shared by the institution.
- **personal**: the domain belongs to one person. Only that user can create mailboxes on it.

## Flow

1. The user opens the mini app, goes to **Domains** and adds the domain with `POST /api/v1/domains` (`{domain, scope}`).
2. The backend returns the records to publish:

   | Type | Name | Value |
   |---|---|---|
   | MX | `<domain>` | `10 mx.acnet.uz` |
   | TXT | `_acnet.<domain>` | `acnet-verify=<token>` |

3. The user creates these records at their DNS provider.
4. The user presses **Check**. The backend calls `POST /api/v1/domains/{id}/check`, queries DNS and confirms:
   - the MX record points to `mx.acnet.uz` (the configured `mx_host`);
   - the TXT record `_acnet.<domain>` equals `acnet-verify=<token>`.
5. When both checks pass, the status becomes `pending_admin`. Until then the status is `pending_dns`.
6. An administrator reviews the request in Telegram and approves or rejects it (see [admin.md](admin.md)). Approval sets the status to `active`. A rejected domain returns status `rejected` and the requester is notified.

Statuses: `pending_dns` → `pending_admin` → `active`, or `rejected`.

## Example records

Assume the institution is `200maktab.example.uz` and the token is `k3Vq9xT1`:

```text
example.uz.                   MX   10 mx.acnet.uz.
_acnet.200maktab.example.uz.  TXT  "acnet-verify=k3Vq9xT1"
200maktab.example.uz.         MX   10 mx.acnet.uz.
```

Check from the command line:

```bash
dig +short MX 200maktab.example.uz
dig +short TXT _acnet.200maktab.example.uz
```

## Notes

- DNS changes can take time to propagate. If the check fails, wait and press **Check** again. Do not create new tokens unless the old one was removed.
- The domain's MX record redirects all mail for that domain to acnet. Make sure the domain does not use the same name for other mail services.
- Certificates for custom domains are issued on demand by the reverse proxy, and only for domains the backend reports as `active`. See the `Caddyfile` in `deploy/`.
- Do not add records for names you do not control. Verification only proves control of DNS, not of the institution.
