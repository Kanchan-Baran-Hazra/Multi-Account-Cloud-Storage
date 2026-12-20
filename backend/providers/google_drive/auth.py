"""Google OAuth 2.0 (web flow). Scope drive.file = the app only sees files it created itself."""
import json
import os

from backend import config

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

if config.GOOGLE_REDIRECT_URI.startswith("http://localhost") or config.GOOGLE_REDIRECT_URI.startswith("http://127.0.0.1"):
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")  # allow plain http on localhost
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")


def is_configured() -> bool:
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


def _flow():
    from google_auth_oauthlib.flow import Flow
    cfg = {"web": {"client_id": config.GOOGLE_CLIENT_ID, "client_secret": config.GOOGLE_CLIENT_SECRET,
                   "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                   "token_uri": "https://oauth2.googleapis.com/token",
                   "redirect_uris": [config.GOOGLE_REDIRECT_URI]}}
    return Flow.from_client_config(cfg, scopes=SCOPES, redirect_uri=config.GOOGLE_REDIRECT_URI,
                                   autogenerate_code_verifier=False)


def get_authorization_url(state: str) -> str:
    url, _ = _flow().authorization_url(access_type="offline", prompt="consent",
                                       include_granted_scopes="false", state=state)
    return url


def exchange_code(code: str):
    flow = _flow()
    flow.fetch_token(code=code)
    return flow.credentials


def credentials_to_json(creds) -> str:
    return creds.to_json()


def credentials_from_json(token_json: str):
    from google.oauth2.credentials import Credentials
    return Credentials.from_authorized_user_info(json.loads(token_json), SCOPES)


def refresh_if_needed(creds) -> bool:
    """Refresh an expired access token. Returns True if it was refreshed."""
    from google.auth.transport.requests import Request
    if creds.valid:
        return False
    creds.refresh(Request())
    return True
