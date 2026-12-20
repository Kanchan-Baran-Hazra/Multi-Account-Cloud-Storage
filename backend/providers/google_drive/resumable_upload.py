"""Resumable upload: if the connection drops mid-chunk, the transfer continues where it stopped."""
import io
import random
import time

RETRYABLE_HTTP = {429, 500, 502, 503, 504}
UPLOAD_BLOCK = 8 * 1024 * 1024  # must be a multiple of 256 KiB


def resumable_upload(service, data: bytes, name: str, parent_id: str = None, max_retries: int = 6) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaIoBaseUpload

    media = MediaIoBaseUpload(io.BytesIO(data), mimetype="application/octet-stream",
                              chunksize=UPLOAD_BLOCK, resumable=True)
    body = {"name": name}
    if parent_id:
        body["parents"] = [parent_id]
    request = service.files().create(body=body, media_body=media, fields="id")
    response, failures = None, 0
    while response is None:
        try:
            _, response = request.next_chunk()
        except HttpError as e:
            if e.resp.status in RETRYABLE_HTTP and failures < max_retries:
                failures += 1
                time.sleep(min(30, 2 ** failures) + random.random())
                continue
            raise
        except (ConnectionError, TimeoutError, OSError):
            if failures >= max_retries:
                raise
            failures += 1
            time.sleep(min(30, 2 ** failures) + random.random())
    return response["id"]
