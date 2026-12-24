"""Uses a running Cherryproof the way a recruiter would, through its web address.

    docker compose exec -T api python - http://web < scripts/smoke_test.py

Add "keep" to leave the account in place, and later "return" to check that it is still there.
"""

import sys
import time

import httpx
from cherryproof_nlp import samples

SITE = sys.argv[1].rstrip("/")
STEP = sys.argv[2] if len(sys.argv) > 2 else ""
ACCOUNT = {"email": "smoke-test@example.com", "password": "only for the smoke test"}
web = httpx.Client(base_url=SITE, timeout=120)


def check(name: str, passed: object) -> None:
    print(f"{'ok  ' if passed else 'FAIL'} {name}", flush=True)
    if not passed:
        sys.exit(1)


def call(method: str, path: str, **options):
    response = web.request(method, f"/api/v1{path}", **options)
    if response.is_error:
        check(f"{method} {path}: {response.status_code} {response.text[:300]}", False)
    return response.json() if response.content else None


def sign_in(path: str, **details) -> None:
    session = call("POST", path, json=ACCOUNT | details)
    web.headers["Authorization"] = f"Bearer {session['access_token']}"


def pages() -> None:
    home, deep = web.get("/"), web.get("/jobs/some-id")
    check("the page opens, also at a deep address", home.text == deep.text and "root" in home.text)
    policy = home.headers.get("content-security-policy", "")
    check("only the site's own scripts may run", "default-src 'self'" in policy)
    check("light or dark is set before drawing", "dataset.theme" in web.get("/theme.js").text)
    check("a missing file is an error", web.get("/assets/nothing.js").status_code == 404)
    check("the API answers through the web server", call("GET", "/health")["database"] == "ok")
    check("private data needs signing in", web.get("/api/v1/candidates").status_code == 401)


def addresses_cannot_be_faked() -> None:
    wrong = {"email": "nobody@example.com", "password": "wrong"}
    answers = [
        web.post("/api/v1/auth/login", json=wrong, headers={"X-Forwarded-For": f"192.0.2.{n}"})
        for n in range(11)
    ]
    codes = [answer.status_code for answer in answers]
    check("guessing is stopped, even with invented addresses", codes == [401] * 10 + [429])


def recruiting() -> None:
    files = [("files", (name, make())) for name, make in samples.SAMPLES.items()]
    call("POST", "/resumes", files=files)
    deadline = time.monotonic() + 180
    while True:
        resumes = call("GET", "/resumes")["items"]
        if all(item["status"] not in ("uploaded", "processing") for item in resumes):
            break
        if time.monotonic() > deadline:
            check("resumes are read in time", False)
        time.sleep(1)
    states = {item["original_filename"]: item["status"] for item in resumes}
    check(f"all four kinds of file are read, also the scan: {states}",
          set(states.values()) == {"processed"} and len(states) == 4)  # fmt: skip

    pdf = next(item for item in resumes if item["original_filename"] == "priya-nair.pdf")
    picture = web.get(f"/api/v1/resumes/{pdf['id']}/pages/1")
    check("a page is shown as a picture", picture.content.startswith(b"\x89PNG"))

    job = call("POST", "/jobs", json={"description": samples.ANALYST_JOB})
    call("PATCH", f"/jobs/{job['id']}", json={"status": "open"})
    call("POST", f"/jobs/{job['id']}/matches")
    best = call("GET", f"/jobs/{job['id']}/matches")["items"][0]
    parts = {part["name"]: part["score"] for part in best["components"]}
    check(f"the analyst fits the analyst job best: {parts}",
          best["candidate_name"] == "Priya Nair" and (parts["semantic"] or 0) > 0)  # fmt: skip
    answer = call("POST", "/assistant/query", json={"question": "Who knows SQL?"})
    check("the assistant answers", "Priya Nair" in str(answer))


if STEP == "return":
    sign_in("/auth/login")
    check("candidates survived the restart", call("GET", "/candidates")["total"] == 4)
    first = call("GET", "/resumes")["items"][0]
    check("files survived the restart", web.get(f"/api/v1/resumes/{first['id']}/file").content)
else:
    pages()
    addresses_cannot_be_faked()
    sign_in("/auth/register", full_name="Smoke Test")
    recruiting()
if STEP != "keep":
    call("POST", "/auth/delete-account", json={"password": ACCOUNT["password"]})
    check("the account is gone", web.get("/api/v1/auth/me").status_code == 401)
print("Everything works.")
