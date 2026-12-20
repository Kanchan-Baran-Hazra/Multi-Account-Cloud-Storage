"""FastAPI entry point. Run from the project root:  uvicorn backend.main:app --reload"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import config
from backend.api.routes import accounts, auth, download, files, preview, storage, upload
from backend.database.connection import init_db
from backend.services import job_runner, storage_service

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)
log = logging.getLogger("multicloud")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    if config.SECRET_KEY == "change-me-in-production":
        log.warning(
            "SECRET_KEY is the default value. Set a long random SECRET_KEY in .env before real use."
        )
    storage_service.resume_interrupted_uploads()
    yield
    job_runner.shutdown()


app = FastAPI(
    title="Multi-Account Cloud Storage",
    lifespan=lifespan,
    description="An API for managing multiple cloud storage accounts with file upload capabilities.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Range", "Accept-Ranges"],
)

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(storage.router)
app.include_router(
    upload.router
)  # before files.router so /files/upload is not read as /files/{id}
app.include_router(files.router)
app.include_router(download.router)
app.include_router(preview.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return {"message": "Server is running!"}
