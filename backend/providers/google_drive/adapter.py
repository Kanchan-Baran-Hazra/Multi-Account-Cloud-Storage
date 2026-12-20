"""Google Drive implementation of StorageProvider."""
import io
from typing import Optional

from backend.providers.base import Quota, StorageProvider
from backend.providers.google_drive.client import build_drive_service
from backend.providers.google_drive.resumable_upload import resumable_upload

FOLDER_NAME = "MultiCloudStorage"
FOLDER_MIME = "application/vnd.google-apps.folder"


class GoogleDriveProvider(StorageProvider):
    def __init__(self, creds, folder_id: Optional[str] = None):
        self.creds = creds
        self.folder_id = folder_id

    def _svc(self):
        return build_drive_service(self.creds)

    def ensure_folder(self) -> str:
        """Find or create the folder that holds all our chunks."""
        if self.folder_id:
            return self.folder_id
        svc = self._svc()
        q = f"name='{FOLDER_NAME}' and mimeType='{FOLDER_MIME}' and trashed=false"
        found = svc.files().list(q=q, fields="files(id)", pageSize=1).execute().get("files", [])
        if found:
            self.folder_id = found[0]["id"]
        else:
            self.folder_id = svc.files().create(body={"name": FOLDER_NAME, "mimeType": FOLDER_MIME},
                                                fields="id").execute()["id"]
        return self.folder_id

    def upload_chunk(self, name: str, data: bytes) -> str:
        return resumable_upload(self._svc(), data, name, self.ensure_folder())

    def download_chunk(self, remote_id: str) -> bytes:
        from googleapiclient.http import MediaIoBaseDownload
        request = self._svc().files().get_media(fileId=remote_id)
        buf = io.BytesIO()
        downloader = MediaIoBaseDownload(buf, request, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buf.getvalue()

    def delete_chunk(self, remote_id: str) -> None:
        from googleapiclient.errors import HttpError
        try:
            self._svc().files().delete(fileId=remote_id).execute()  # permanent, skips the trash
        except HttpError as e:
            if e.resp.status != 404:
                raise

    def get_metadata(self, remote_id: str) -> dict:
        return self._svc().files().get(
            fileId=remote_id, fields="id,name,size,md5Checksum,createdTime,trashed").execute()

    def get_quota(self) -> Quota:
        q = self._svc().about().get(fields="storageQuota").execute()["storageQuota"]
        limit = q.get("limit")
        return Quota(total=int(limit) if limit else None, used=int(q.get("usage", 0)))

    def get_user_info(self) -> dict:
        return self._svc().about().get(fields="user(emailAddress,displayName)").execute()["user"]
