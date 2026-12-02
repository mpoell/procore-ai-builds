"""Thin client for the Procore Developer Sandbox REST API.

Credentials: PROCORE_CLIENT_ID, PROCORE_CLIENT_SECRET and PROCORE_COMPANY_ID come from the
repo-root .env (loaded here with python-dotenv); the OAuth token pair lives in
~/.procore-sandbox-tokens.json. Nothing in this module prints, and no error message includes
a token or secret.

Every failure is raised as ProcoreError with a short message the model can act on.
"""

import json
import logging
import os
import tempfile
import threading
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

# Absolute path: Claude Desktop does not start the server in this folder.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

SANDBOX_BASE = "https://sandbox.procore.com"
BASE, LOGIN = SANDBOX_BASE, "https://login-sandbox.procore.com"
STORE = Path(os.path.expanduser("~/.procore-sandbox-tokens.json"))
TIMEOUT = 30
MAX_RATE_LIMIT_WAITS = 3

log = logging.getLogger("procore-client")
_token_lock = threading.Lock()


class ProcoreError(Exception):
    """An API or auth failure, worded for the model."""


class ProcoreNotFound(ProcoreError):
    """404: the record doesn't exist. Callers add what does exist."""


def is_sandbox() -> bool:
    return BASE == SANDBOX_BASE


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ProcoreError(f"{name} is not set. Add it to the .env file in the repo root.")
    return value


def company_id() -> str:
    return _env("PROCORE_COMPANY_ID")


def _save_tokens(t: dict) -> None:
    """Replace the token file atomically, readable by the owner only.

    Refresh tokens are single use: once Procore issues a new pair, the old refresh token is
    dead. Writing to a temp file and renaming means a crash can't leave a half-written file.
    """
    fd, tmp = tempfile.mkstemp(dir=STORE.parent, prefix=".procore-tokens-")
    try:
        with os.fdopen(fd, "w") as f:  # mkstemp creates the file with mode 0600
            json.dump(t, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, STORE)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _load_tokens() -> dict:
    try:
        return json.loads(STORE.read_text())
    except FileNotFoundError:
        raise ProcoreError(f"No Procore token file at {STORE}. Run the sandbox OAuth login first.") from None
    except (json.JSONDecodeError, OSError) as e:
        raise ProcoreError(f"Could not read the Procore token file {STORE}: {type(e).__name__}.") from None


def token(force_refresh: bool = False) -> str:
    """A valid access token, refreshed 5 minutes before expiry (or now, if force_refresh)."""
    with _token_lock:  # two tool calls must not both spend the same single-use refresh token
        t = _load_tokens()
        expires_at = t.get("created_at", 0) + t.get("expires_in", 0) - 300
        if force_refresh or time.time() > expires_at:
            log.info("refreshing Procore access token")
            try:
                r = requests.post(f"{LOGIN}/oauth/token", timeout=TIMEOUT, data={
                    "grant_type": "refresh_token", "refresh_token": t["refresh_token"],
                    "client_id": _env("PROCORE_CLIENT_ID"),
                    "client_secret": _env("PROCORE_CLIENT_SECRET")})
            except requests.RequestException as e:
                raise ProcoreError(f"Could not reach the Procore sandbox login server ({type(e).__name__}). "
                                   "Check the network and try again.") from None
            if r.status_code != 200:
                raise ProcoreError(f"Procore refused the token refresh (HTTP {r.status_code}). The refresh "
                                   "token may already be used or revoked: run the sandbox OAuth login again "
                                   f"to write a new pair to {STORE}.")
            new = r.json()
            new.setdefault("created_at", int(time.time()))
            _save_tokens(new)  # save the new pair before anything else
            t = new
        return t["access_token"]


def _error_detail(r: requests.Response) -> str:
    """Procore's own error text, shortened. Error bodies never carry tokens."""
    try:
        body = r.json()
        detail = body.get("errors") or body.get("error") or body.get("message") or body
    except ValueError:
        detail = r.text
    detail = detail if isinstance(detail, str) else json.dumps(detail)
    return detail[:300]


def request(method: str, path: str, *, tool: str, project_id: int | None = None,
            params: dict | None = None, body: dict | None = None) -> requests.Response:
    """One API call with auth, the company header, one retry on 401 and waits on 429.

    tool and project_id only shape error messages, e.g. which tool lacks permission where.
    """
    where = f" on project {project_id}" if project_id else ""
    refreshed, waits = False, 0
    while True:
        try:
            r = requests.request(method, BASE + path, params=params, json=body, timeout=TIMEOUT, headers={
                "Authorization": f"Bearer {token()}", "Procore-Company-Id": company_id()})
        except requests.RequestException as e:
            raise ProcoreError(f"Could not reach the Procore sandbox ({type(e).__name__}). Try again.") from None

        if r.status_code == 401 and not refreshed:
            token(force_refresh=True)
            refreshed = True
            continue
        if r.status_code == 429 and waits < MAX_RATE_LIMIT_WAITS:
            reset = r.headers.get("X-Rate-Limit-Reset")
            wait = int(reset) - time.time() if reset and reset.isdigit() else 5
            time.sleep(min(max(1, wait), 60))
            waits += 1
            continue
        if r.ok:
            return r

        log.warning("%s %s -> HTTP %s", method, path, r.status_code)
        if r.status_code == 401:
            raise ProcoreError("Procore rejected the access token even after a refresh. Run the sandbox "
                               "OAuth login again.")
        if r.status_code == 403:
            raise ProcoreError(f"{tool}: this sandbox user has no permission for that{where}. "
                               "Ask a project admin to grant access to the tool, or use another project.")
        if r.status_code == 404:
            raise ProcoreNotFound(f"Not found{where}.")
        if r.status_code == 429:
            raise ProcoreError("Procore's rate limit is still in effect. Wait a minute and try again.")
        if r.status_code in (400, 422):
            raise ProcoreError(f"{tool}: Procore rejected the request (HTTP {r.status_code}): {_error_detail(r)}")
        raise ProcoreError(f"{tool}: Procore returned HTTP {r.status_code}{where}. Try again shortly.")


def get_all(path: str, *, tool: str, project_id: int | None = None, **params) -> list:
    """Every page of a list endpoint, 100 per page, following the Link header."""
    out, page = [], 1
    while True:
        r = request("GET", path, tool=tool, project_id=project_id,
                    params={**params, "page": page, "per_page": 100})
        out += r.json()
        if 'rel="next"' not in r.headers.get("Link", ""):
            return out
        page += 1


def get_one(path: str, *, tool: str, project_id: int | None = None, **params) -> dict:
    return request("GET", path, tool=tool, project_id=project_id, params=params or None).json()


def post(path: str, body: dict, *, tool: str, project_id: int | None = None) -> dict:
    if not is_sandbox():
        raise ProcoreError(f"{tool} refused: the base URL is {BASE}, not the sandbox ({SANDBOX_BASE}).")
    return request("POST", path, tool=tool, project_id=project_id, body=body).json()
