import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.config import settings
from app.github import GitHubClient
from app.ai import AIClient
from app.webhook import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting neirowatch (model=%s)", settings.onlysq_model)

    github_http = httpx.AsyncClient(base_url="https://api.github.com")
    ai_http = httpx.AsyncClient(base_url="https://api.onlysq.ru")

    app.state.github = GitHubClient(github_http)
    app.state.ai = AIClient(ai_http)

    yield

    await github_http.aclose()
    await ai_http.aclose()
    log.info("neirowatch shut down cleanly")


def create_app() -> FastAPI:
    app = FastAPI(title="neirowatch", lifespan=lifespan)
    app.include_router(router)

    @app.get("/health")
    async def health():
        return {"status": "ok", "model": settings.onlysq_model}

    return app


app = create_app()
