# Phase 4 · Local accounts and administration

## First sign-in

Use the [Debian setup](../README.md#1-set-up-a-new-copy-on-debian-linux) for a new clone. If you already have a working Phase 3 environment, stop the old server and run these commands from the project folder. There are no additional dependencies.

```bash
source .venv/bin/activate
npm run build --prefix frontend
python -m unittest discover -s tests -q
python -m roadguardian.accounts
python -m roadguardian.web
```

The accounts command runs once. Choose a 3–40 character username starting with a letter or digit. Use ASCII letters, digits, underscores, dots or hyphens. Enter a unique 12–128 character password twice in the terminal. The input stays hidden. Store the password privately. Existing accounts prevent another first-admin enrolment. For later launches run only the web command after activating the environment. If the server is already running, enrol from another terminal in the same project directory.

Open <http://127.0.0.1:3000> on that computer and sign in. The shared workspace uses `/workspace/RoadGuardian`. There is no default password. Use **Sign out** in the sidebar when you finish. Browser tabs on the same origin share the login.

## Using both roles

1. As administrator, open **Administration**. The totals show active accounts, recordings, pending reviews and safety alerts for the latest report of each source.
2. Create a traffic operator. Use a separate password for each account. Disabling another account revokes its active sessions. Re-enabling it requires a fresh sign-in. You cannot disable yourself.
3. Select a recording and enter a neutral camera ID and conditions. Save the assignment. The ID pre-fills the location for a new safety survey. Low-light recordings default to the low-light comparison. The recording filename is the assignment key. Recheck the assignment when replacing or renaming files. Calibration still requires site-specific measurements.
4. Sign out and sign in as the operator. Both roles can upload authorized video, run tracking, inspect footage, export a track log, review candidates, simulate a verified e-challan and analyse safety alerts. Operators cannot administer users, camera assignments or system settings. The server checks permissions independently of the sidebar.
5. The local classroom exercises on ports 3001 and 3002 use temporary data and a practice identity. They reject account administration and uploads. Run `python -m roadguardian.review_demo` or `python -m roadguardian.safety_demo`.

## Privacy and retention

Eight hours is the default lifetime of a new session. Admins can choose 1–24 hours. The change applies to future logins. Five failed attempts on an existing account trigger a five-minute pause. Password hashes use scrypt with independent random salts. The HttpOnly, SameSite Strict session cookie carries a random token. SQLite stores its SHA-256 digest. Expiration and active status are checked on protected requests. Sign-out revokes the current session on the server.

**Preview retention is off by default.** Zero days keeps all masked previews. A positive value removes masked JPEGs older than that number of days when the queue or any preview is next requested. A change can affect existing records. Removal is irreversible through the app. It preserves event metadata, notes, plate text, review history, safety scans and original videos. It does not securely erase storage blocks or copies in backups.

Keep `evidence/accounts.sqlite3` and all other local stores private. The app assumes a trusted computer, a single server process and loopback networking. A person with filesystem access can bypass application permissions. The SQLite files are unencrypted. Do not expose the server directly to a network. This prototype has no password recovery, multi-factor login or complete per-user audit trail.

## API

| Method and path | Purpose |
| --- | --- |
| GET `/api/session` | Current account or null |
| POST `/api/auth/login` and `/api/auth/logout` | Create and revoke a session |
| GET `/api/cameras` | Read assignments as a signed-in user |
| GET or POST `/api/admin/users` | List accounts or add a user |
| PUT `/api/admin/users/{name}?active=false` | Disable an account. Use `true` to re-enable it. |
| PUT `/api/admin/cameras/{name}` | Assign a camera and conditions to a recording |
| GET or PUT `/api/admin/settings` | Read or change session hours and preview retention days |

Unauthenticated protected requests receive HTTP 401. Admin requests from an operator receive HTTP 403. See the running service at `/docs` for request schemas.
