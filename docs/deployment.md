# Running Cherryproof with Docker

Everything runs in three containers: the web server (Caddy), the API, and PostgreSQL. Only the web server can be reached from outside. The language model and the OCR file are inside the API image, so the running app needs no internet.

The containers are built and tested in GitHub Actions on every change: the test uploads resumes, scores them, makes a backup, deletes everything, restores the backup and checks that the data is back. They have not been tried on a real public server.

In that test, with four resumes, the containers used about 500 MB of memory together, and the API image takes 2.7 GB of disk space. More users, long documents and scans need more. 2 GB of memory and 10 GB of disk space are a sensible start, not a tested limit.

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose 2.24.4 or newer.

## On your own computer

1. Copy `.env.example` to `.env` and set these two values. Use only letters, digits, `-` and `_` in the password:

   ```
   CHERRYPROOF_JWT_SECRET=<at least 32 random characters>
   CHERRYPROOF_DB_PASSWORD=<another random value>
   ```

   This prints a good value. Run it twice:

   ```
   docker run --rm python:3.13-slim python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

2. Build and start:

   ```
   docker compose up --build --wait
   ```

3. Open <http://localhost:8080>. To use another port, set `CHERRYPROOF_PORT` in `.env`.

Stop with `docker compose down`. Your data stays. **`docker compose down --volumes` deletes all accounts, candidates and resumes.**

## On a server with a domain name

1. Point the domain at the server, and open ports 80 and 443 in its firewall.
2. Do step 1 above, and add `CHERRYPROOF_DOMAIN=jobs.example.com` to `.env`.
3. Start with the extra file. Caddy then gets an HTTPS certificate and renews it by itself:

   ```
   docker compose -f compose.yaml -f compose.public.yaml up --build --wait
   ```

4. Create the accounts you need, set `CHERRYPROOF_ALLOW_REGISTRATION=false` in `.env`, and run the same command again.
5. Read [Before using it on a public address](security.md#before-using-it-on-a-public-address).

## Updating

Make a backup, get the new version, and run the start command again. The database is brought up to date when the API starts.

## Backups

The database and the resume files belong together. Both contain personal data, so store backups encrypted and delete old ones. On Windows, use the Command Prompt: PowerShell damages these files.

```
docker compose exec -T db pg_dump -U cherryproof -Fc cherryproof > cherryproof.dump
docker compose exec -T api tar -C /data/resumes -cf - . > resumes.tar
```

Restore into a new installation that was never started, or after `docker compose down --volumes`, which deletes what is there now:

```
docker compose up --wait db
docker compose exec -T db pg_restore -U cherryproof -d cherryproof --exit-on-error < cherryproof.dump
docker compose run --rm -T api tar -C /data/resumes -xf - < resumes.tar
docker compose up --wait
```

On a public server, put `-f compose.yaml -f compose.public.yaml` after `docker compose` in each of these commands.

## Limits

- Run one API container only. Sign-in limits and the resume reader live in its memory.
- The model that was trained for reading resumes is not part of this setup. The rules read resumes here, which is [somewhat less accurate](../evaluation/README.md#a-model-trained-for-this-project).
- The assistant's optional Ollama model is not part of this setup. Everything else in the assistant works without it.
