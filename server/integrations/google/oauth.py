"""Google sign-in: installed-app OAuth with a stored refresh token. Secrets never leave local/."""

import logging
import os
import secrets
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from google.auth.exceptions import GoogleAuthError as _LibAuthError
from google.auth.exceptions import TransportError
from google.auth.transport.requests import AuthorizedSession, Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow, InstalledAppFlow

from server.agent.adapters.base import SOMETHING_WENT_WRONG
from server.config import GoogleConfig

SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
]
USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"
# Google echoes scopes in its own order and adds openid; oauthlib would call that a change.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

log = logging.getLogger(__name__)


class GoogleAuthError(Exception):
    """Safe to show: never contains tokens or secrets."""


class GoogleSetupMissing(GoogleAuthError):
    """This account has not set its own Drive folder or Sheet; never fall back to anyone's."""


def failure_reason(e: Exception) -> str:
    """What Settings shows for a failed Drive or Sheet job: our own words, or the generic line."""
    return str(e) if isinstance(e, GoogleAuthError) else SOMETHING_WENT_WRONG


DRIVE_MISSING = (
    "Your Google Drive folder is not set up yet. Add it in Settings to import statements."
)
SHEET_MISSING = "Your Google Sheet is not set up yet. Add it in Settings to keep a Sheet copy."


def require_drive(cfg) -> str:
    if cfg.google is None or not cfg.google.drive_folder_id:
        raise GoogleSetupMissing(DRIVE_MISSING)
    return cfg.google.drive_folder_id


def require_sheet(cfg) -> str:
    if cfg.google is None or not cfg.google.sheet_id:
        raise GoogleSetupMissing(SHEET_MISSING)
    return cfg.google.sheet_id


class GoogleUnreachable(GoogleAuthError):
    """Network trouble: the sign-in is still good, so do not ask the owner to reconnect."""


STATE_TTL = timedelta(minutes=10)  # a sign-in started longer ago than this must start again
MAX_STATES = 5


def _now() -> datetime:
    return datetime.now()


class GoogleAuth:
    def __init__(self, cfg: GoogleConfig, token_path: Path) -> None:
        self.cfg, self.token_path = cfg, token_path
        self._pending: dict[str, tuple[str, datetime]] = {}  # state -> (PKCE verifier, created)

    def credentials(self) -> Credentials:
        if not self.token_path.is_file():
            raise GoogleAuthError("Reconnect Google: not signed in.")
        try:
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
            if not creds.valid:
                creds.refresh(Request())
                self.save(creds)
        except TransportError:
            raise GoogleUnreachable("Google unreachable; try again later") from None
        except (_LibAuthError, ValueError, KeyError) as e:
            log.warning("Google refresh failed: %s", type(e).__name__)
            raise GoogleAuthError("Reconnect Google: the sign-in expired.") from None
        return creds

    def connected(self) -> bool:
        try:
            self.credentials()
        except GoogleUnreachable:
            return True
        except GoogleAuthError:
            return False
        return True

    def email(self) -> str | None:
        try:
            resp = AuthorizedSession(self.credentials()).get(USERINFO, timeout=10)
        except (GoogleAuthError, OSError):
            return None
        return resp.json().get("email") if resp.ok else None

    def save(self, creds) -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        # temp file then rename: a reader on another thread never sees a half-written token
        fd, tmp = tempfile.mkstemp(dir=self.token_path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(creds.to_json())
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.token_path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def disconnect(self) -> None:
        self.token_path.unlink(missing_ok=True)

    def login_console(self) -> None:
        flow = InstalledAppFlow.from_client_secrets_file(str(self.cfg.client_file), SCOPES)
        self.save(flow.run_local_server(port=0, access_type="offline", prompt="consent"))

    def login_url(self, redirect: str) -> str:
        state = secrets.token_urlsafe(24)
        flow = Flow.from_client_secrets_file(
            str(self.cfg.client_file), SCOPES, redirect_uri=redirect, state=state
        )
        url, _ = flow.authorization_url(access_type="offline", prompt="consent")
        now = _now()
        for k in [k for k, (_, t) in self._pending.items() if now - t >= STATE_TTL]:
            del self._pending[k]
        while len(self._pending) >= MAX_STATES:  # a page reloaded many times: keep the newest
            del self._pending[next(iter(self._pending))]
        self._pending[state] = (flow.code_verifier, now)
        return url

    def finish(self, code: str, state: str, redirect: str) -> None:
        entry = self._pending.pop(state, None)
        if entry is None or _now() - entry[1] >= STATE_TTL:
            raise GoogleAuthError("sign-in expired or forged; start again")
        verifier = entry[0]
        flow = Flow.from_client_secrets_file(
            str(self.cfg.client_file),
            SCOPES,
            redirect_uri=redirect,
            state=state,
            code_verifier=verifier,
        )
        try:
            flow.fetch_token(code=code)
        except Exception as e:  # noqa: BLE001  oauthlib raises many types; none are safe to echo
            log.warning("Google sign-in failed: %s", type(e).__name__)
            raise GoogleAuthError("Google sign-in failed. Try again.") from None
        self.save(flow.credentials)


def auth_for(cfg) -> GoogleAuth:
    if cfg.google is None:
        raise GoogleAuthError("google is not configured in config.yaml")
    return GoogleAuth(cfg.google, cfg.google_dir / "token.json")
