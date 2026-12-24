# Security review

Reviewed on 2026-12-23, by Sarim Hayat, who also wrote most of the code. It is not an independent audit or a penetration test. Have one done before storing real candidates' data.

The review covered sign-in, access to records, uploads, reading of untrusted files, the assistant, secrets, stored data and its deletion, and the dependencies. The code was read, and the behaviour was checked with automated tests.

## Found and fixed

| Problem | Risk | Fix |
|---|---|---|
| A password could not be changed, and other sessions could not be ended | Someone who learned a password kept access for good | Change the password in Settings. All other sessions end |
| An account could not be deleted | Personal data stayed with no way to remove all of it | Delete the account in Settings. Every job, candidate, score and file goes with it |
| Creating accounts had no limit | Filling the database, slowing the server, and testing which emails have an account | 20 attempts per hour from one address. New accounts can be switched off completely |
| One account could fill the disk | Uploads stop working for everyone | 2,000 MB per account, adjustable |
| The API's documentation pages load scripts from another website | On a public server, a hacked script could act as a signed-in user | Those pages are off in production |
| Browsers were allowed to keep copies of API answers | Candidate details stay on a shared computer | All answers say they must not be stored |

A web server was added after the review, for Docker. It sends a Content Security Policy, so only the site's own scripts can run, and it replaces any network address a visitor claims to have. Automated tests check both. The containers run without administrator rights where possible, cannot change their own program, and only the web server can be reached from outside.

## Checked, no change needed

| Area | What protects it |
|---|---|
| Passwords | Argon2id. Validation errors never repeat what was typed |
| Sessions | The access token lasts 15 minutes and stays in the page's memory. The session cookie is hidden from scripts, sent only to the sign-in addresses, never sent by other websites, and HTTPS-only in production. The database keeps only a hash |
| Password guessing | 10 failures per account and address, 50 per address, in 15 minutes. The same limit applies when a password confirms a serious change |
| Access to records | Every query includes the owner. Someone else's record gives the same answer as one that does not exist. A test fails when a new endpoint is open to visitors, and tests try to reach another recruiter's data |
| Uploads | Checked by content, not by name. Limits on size, number and pages. Files get random names in a private folder |
| Reading files | A separate process with a time limit. Files never open inside the page: PDFs are shown as pictures |
| Injection | Database queries use parameters. React escapes text, and no page inserts raw HTML |
| Language models | Resumes are never sent to one that writes text. The trained reading model runs locally, and can only point at words in the resume. The optional Ollama model sees only the question, and can only choose a lookup |
| Secrets | Only in `.env`, which Git ignores. The app refuses to start without a strong signing secret |
| Logs | The audit log stores what happened, never names or resume text |
| Dependencies | `pip-audit` and `npm audit` reported no known vulnerability on 2026-12-23 |

## Known and accepted

- **No email service.** So there is no password reset and no email verification, and registering shows whether an email already has an account. The limit above slows this down. Switching off new accounts stops it.
- **Limits are counted in memory.** They reset when the API restarts, and only work with one API process.
- **Sign-in limits are per network address.** Someone with many addresses gets more attempts. Blocking the account instead would let anyone lock a recruiter out.
- **Files and database are not encrypted by the app.** Use disk encryption on the server.
- **Deleting an account does not remove it from backups** you made yourself.
- **There is one role.** Every user is a recruiter with their own data. There is no administrator and no sharing.

## Before using it on a public address

1. Use the [Docker setup for a domain name](deployment.md#on-a-server-with-a-domain-name), which turns on HTTPS and production mode. If you install it another way, set `CHERRYPROOF_ENVIRONMENT=production` and provide HTTPS yourself. Sign-in cookies are not sent without it.
2. Use a new signing secret and database password.
3. Set `CHERRYPROOF_ALLOW_REGISTRATION=false` once everyone has an account.
4. Check which laws apply to storing candidates' data where you are, for example the GDPR.
