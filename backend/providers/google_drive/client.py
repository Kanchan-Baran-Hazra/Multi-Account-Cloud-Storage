def build_drive_service(creds):
    """A new service object per use: googleapiclient services are not thread-safe."""
    from googleapiclient.discovery import build
    return build("drive", "v3", credentials=creds, cache_discovery=False)
