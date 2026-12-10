# Notification keys (application → bot worker)

Use cases send `Notifier.send(chat_id, text, buttons)` where `text = translate(locale, key, **params)`.
Locale is the recipient's `users.locale`; admins without a user record get `default_language`.
Button rows are `[(i18n_key, callback_data)]`; the i18n key is translated the same way.
Every key below must exist in every `backend/acnet/locales/<lang>.json` (uz ru en kaa tg kk ky).
Missing params must not be passed; `message` is always passed (possibly empty string).

## Message keys

| Key | Recipient | Params | Buttons (i18n key → callback_data) |
|---|---|---|---|
| `admin.new_institution` | every admin | `institution_name`, `provider`, `institution_id` | `btn.set_domain` → `inst:setdomain:<institution_id>` |
| `user.institution_active` | every user of institution | `domain` | – |
| `user.institution_rejected` | every user of institution | `institution_name` | – |
| `user.mailbox_active` | mailbox owner | `address` | – |
| `user.mailbox_pending_admin` | mailbox owner | `address` | – |
| `user.mailbox_pending_domain` | mailbox owner | `address` | – |
| `user.mailbox_denied` | mailbox owner | `address` | – |
| `admin.mailbox_request` | every admin | `address`, `kind` (`personal`/`custom`), `requester_name`, `mailbox_id` | `btn.approve` → `mbx:approve:<mailbox_id>`, `btn.deny` → `mbx:deny:<mailbox_id>` |
| `transfer.to_owner` | current owner | `address`, `requester_name`, `message` (may be `""`) | `btn.accept` → `trf:accept:<transfer_id>`, `btn.decline` → `trf:decline:<transfer_id>` |
| `transfer.to_admin` | every admin | `address`, `requester_name`, `message` (may be `""`) | `btn.approve` → `trf:approve:<transfer_id>`, `btn.deny` → `trf:deny:<transfer_id>` |
| `transfer.denied` | requester | `address` | – |
| `transfer.completed` | new owner (requester) | `address` | – |
| `admin.outbound_request` | every admin | `sender_address`, `sender_name`, `to`, `subject`, `files_count`, `file_ids` (comma-separated Telegram file_ids, `""` when none; relayed files are sent once to `admin_ids[0]`) | `btn.approve` → `out:approve:<outbound_id>`, `btn.deny` → `out:deny:<outbound_id>` |
| `user.outbound_sent` | sender | `to`, `subject` | – |
| `user.outbound_failed` | sender | `to`, `subject` | – |
| `admin.outbound_aborted` | every admin | `user` (sender name), `count` (files already relayed; ignore them) | – |
| `user.outbound_denied` | sender | `to`, `subject` | – |
| `admin.domain_request` | every admin | `domain`, `scope` (`institution`/`personal`), `requester_name`, `domain_id` | `btn.approve` → `dom:approve:<domain_id>`, `btn.deny` → `dom:deny:<domain_id>` |
| `user.domain_active` | domain owner | `domain` | – |
| `user.domain_rejected` | domain owner | `domain` | – |

## Button keys

`btn.set_domain`, `btn.approve`, `btn.deny`, `btn.accept`, `btn.decline`

## Callback data scheme

`<entity>:<action>:<id>` with entity/action pairs: `inst:setdomain`, `mbx:approve|deny`,
`trf:accept|decline` (owner), `trf:approve|deny` (admin), `out:approve|deny`, `dom:approve|deny`.
