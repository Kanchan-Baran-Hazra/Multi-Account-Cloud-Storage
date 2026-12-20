import logging
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from backend import config
from backend.api.dependencies import get_current_user
from backend.database import metadata_manager as meta
from backend.models.account import Account
from backend.providers.google_drive import auth as g_auth
from backend.services import auth_service
from backend.storage_manager import account_manager

log = logging.getLogger(__name__)
router = APIRouter(prefix="/accounts", tags=["accounts"])


def _public(acc: dict) -> dict:
    usage = meta.account_usage_by_app(acc["user_id"]).get(acc["id"], {})
    return Account.from_row(acc).public(usage.get("bytes", 0), usage.get("chunks", 0))


@router.get("")
def list_accounts(user: dict = Depends(get_current_user)):
    usage = meta.account_usage_by_app(user["id"])
    return [Account.from_row(a).public(usage.get(a["id"], {}).get("bytes", 0), usage.get(a["id"], {}).get("chunks", 0))
            for a in meta.list_accounts(user["id"])]


@router.get("/connect")
def connect(user: dict = Depends(get_current_user)):
    """Returns the Google consent URL. The frontend sends the browser there."""
    if not g_auth.is_configured():
        raise HTTPException(503, "Google sign-in is not configured: set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env")
    state = auth_service.create_token(user["id"], purpose="oauth", minutes=10)
    return {"auth_url": g_auth.get_authorization_url(state)}


@router.get("/callback", include_in_schema=False)
def callback(code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    base = config.FRONTEND_URL
    if error or not code or not state:
        return RedirectResponse(f"{base}/?account_error={quote(error or 'cancelled')}")
    try:
        user_id = auth_service.decode_token(state, purpose="oauth")
        account_manager.register_google_account(user_id, g_auth.exchange_code(code))
    except Exception as exc:
        log.exception("Google account connect failed")
        return RedirectResponse(f"{base}/?account_error={quote(str(exc)[:200])}")
    return RedirectResponse(f"{base}/?connected=1")


class LocalAccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    quota_mb: int = Field(default=500, ge=1, le=1_000_000)


@router.post("/local")
def add_local(body: LocalAccountIn, user: dict = Depends(get_current_user)):
    """Development helper: a folder on this machine that acts as a storage account."""
    if not config.DEV_MODE:
        raise HTTPException(403, "local test accounts are disabled (DEV_MODE=false)")
    aid = account_manager.register_local_account(user["id"], body.name, body.quota_mb)
    return _public(meta.get_account(aid))


@router.post("/{account_id}/refresh")
def refresh(account_id: int, user: dict = Depends(get_current_user)):
    if not meta.get_account(account_id, user["id"]):
        raise HTTPException(404, "account not found")
    try:
        return _public(account_manager.reactivate(account_id))
    except Exception as exc:
        raise HTTPException(502, f"account did not respond: {exc}")


@router.delete("/{account_id}")
def disconnect(account_id: int, force: bool = False, user: dict = Depends(get_current_user)):
    try:
        account_manager.disconnect(account_id, user["id"], force)
    except account_manager.AccountInUseError as exc:
        raise HTTPException(409, f"{exc.chunks} stored chunks live on this account. Disconnecting would make "
                                 f"files unreadable unless they have copies elsewhere. Retry with force=true to confirm.")
    except account_manager.AccountError as exc:
        raise HTTPException(404, str(exc))
    return {"ok": True}
