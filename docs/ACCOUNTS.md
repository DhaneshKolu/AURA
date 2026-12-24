# Finding an existing AURA workspace

Do not register again when sign-in fails. Stop the API, Celery worker and frontend before upgrading. Leave PostgreSQL running with its original data volume. Use the repository root and your existing virtual environment.

## 1. Find the account

```powershell
git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw "Check git status before continuing." }
python -m scripts.account_check
```

Enter the email privately at the prompt. This local tool requires database access. It works before and after the account migration. It reads the selected database, schema, account IDs, exact email spellings, creation dates, counts of saved items and missing upload counts. It never requests your password. Do not paste private account reports into public issues.

- **One match** — Check that the counts look familiar. After upgrading, capitalization differences will no longer affect sign-in for this address.
- **Several matches** — Choose the account number that contains your data. After upgrading, sign in with its original email capitalization and password. You can check the signed-in account number in Settings. The migration leaves every account intact, even if their passwords happen to match. A password change on one account leaves the others separate.
- **No match or unexpectedly empty workspace** — Stop here. Check the original address, the target database and schema, whether a shell variable overrides the project `.env`, and the PostgreSQL volume and backups. Check which project checkout is running. Avoid creating another account, recreating a database or removing a volume. A correct password cannot recover records from a different database.

The database previously enforced the uniqueness of exact email strings. Different capitalization before the @ sign could create separate accounts. An exact duplicate in the same intact database should have been rejected. Browser session expiry does not delete a user record.

## 2. Back up and upgrade the confirmed installation

```powershell
python -m scripts.upgrade_accounts
if ($LASTEXITCODE -eq 0) { python -m scripts.study_desk --start }
```

The helper uses PostgreSQL client tools from PATH or the standard Windows PostgreSQL installation folder. Use tools compatible with the server version. It refuses to upgrade an empty installation or one that conflicts with the saved workspace marker. Before migration it saves a custom-format database dump and a copy of `storage/documents` in a new private folder under `$HOME\AURA-backups`. It checks the dump directory listing with `pg_restore --list`. It leaves existing backups alone. A current installation skips the backup and migration.

These files include private content and password hashes. Keep encrypted backups with restricted access outside the project. The helper does not archive the signing key, external upload paths, Qdrant or Redis. Securely preserve your configuration and the matching Qdrant snapshot separately. For custom database options or an existing backup process, take a verified backup first and run `python -m alembic upgrade head` manually. For a fresh installation use the [setup guide](../README.md#quick-start-on-windows).

The active revision is `b4e75db193a2`. The upgrade preserves original account IDs, email spelling, password hashes and data ownership. It adds a normalized lookup key and reserves a separate slot only for each historical collision. New registrations always compete for slot zero under a database uniqueness constraint. All login paths share one policy. It trims surrounding whitespace, normalizes Unicode to NFC and lowercases the email. Plus tags and dots remain significant. Passwords retain their exact characters.

## 3. Verify continuity

Use [the local workspace](http://127.0.0.1:5173). Sign in again after this upgrade. Old browser tokens have no corresponding session record. Open History, Documents, Memories and Goals, then restart AURA and reopen a saved conversation. Signing out revokes the browser session. Signing in again should show the same account number and data.

| Store | What it contains |
|---|---|
| PostgreSQL selected by DATABASE_URL | Users, password hashes, session records, file metadata, extracted passages, chats, memories, goals and practice results |
| storage/documents in the project | Uploaded originals under generated file names |
| Qdrant | Search vectors and their associated payloads |
| Redis | Broker queues and Celery task results |
| Browser | Session cookie and local interface preferences |

The launcher saves a random database marker in `.aura-workspace` after the first successful check. Later starts refuse mismatched databases. This guard only covers the launcher and upgrade helper. It cannot identify a database that was lost or switched before this update. If changing databases intentionally, verify the destination and preserve the old marker alongside the original private backup before pairing a separate checkout.

To rehearse a restore, restore the dump to a **separate empty PostgreSQL database** with `pg_restore --exit-on-error --dbname=<isolated_database> workspace.dump`. Use a separate checkout, upload copy, broker, vector store and fresh signing key. Keep the live database untouched. Confirm the expected account IDs and counts before switching anything. Run migrations on the restored copy if needed. Test opening actual files and chats. Backups should be periodically restored and checked.

## Authentication behavior and limits

- Browser sessions use an HttpOnly, SameSite=Strict cookie scoped to `/api/v1`. The default browser session has a 12-hour absolute expiry. Stay signed in sets a seven-day cookie and expiry. Avoid it on shared devices. A temporary connection problem gives a retry option.
- Vite proxies `/api/v1` to the local API. Serve the UI and API on the same HTTPS site outside local development. The browser sends a custom request header and an account ID to detect stale tabs. The server independently validates the signed credential and active session. API clients can still use `/auth/login` or `/auth/token` to get a bearer token. Browser and bearer credentials have separate audiences.
- Sign-in attempts share a five-minute budget across the JSON, form and browser endpoints. Ten unsuccessful attempts for an address or 60 attempts from an IP trigger HTTP 429. A successful login clears the address budget. Registration and password change have their own windows. Rate limits depend on correct client IP forwarding at a trusted proxy.
- New and changed passwords require 15–128 characters. Existing passwords keep working. **Settings → Account → Change password** verifies the current password and revokes all sessions for that account. Signing out revokes the current session. The unauthenticated Celery demonstration endpoints have been removed from the API.
- This is a local deployment. Registration indicates duplicate addresses. Before public rollout address enumeration, verify mailbox ownership, add verified recovery and MFA, require HTTPS, restrict proxy trust and perform an independent security review. There is no email-based password reset or automatic merging.

## Regression checks

Run the isolated Python suite with `python -m unittest discover -s tests`. Use only a disposable database for `AURA_TEST_DATABASE_URL`. The additional browser check needs Playwright and Chromium. Build with `npm --prefix frontend run build` and run `python -m evaluation.auth_walkthrough`. The walkthrough uses a temporary SQLite database and real HTTP cookies, including a simulated profile outage, two-tab logout, password change and history retrieval at desktop and mobile widths.
