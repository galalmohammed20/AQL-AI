"""AQL AI REST API application."""

import os

from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError

from backend.app.security.api_middleware import (
    APISecurityMiddleware
)

from backend.app.main import APP_NAME, APP_VERSION

from backend.app.core.container import (
    ApplicationContainer,
    build_container,
)
from backend.app.core.local_auth import read_api_key
from backend.app.core.logger import configure_logging

from backend.app.security.api_auth import require_api_key

from backend.app.api.error_handlers import (
    validation_error_handler,
    internal_error_handler,
)

from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.system import router as system_router
from backend.app.api.routes.chat import router as chat_router
from backend.app.api.routes.agents import router as agents_router
from backend.app.api.routes.streaming import router as streaming_router
from backend.app.api.routes.conversations import router as conversations_router


from backend.app.api.routes.memories import router as memories_router

from backend.app.api.routes.knowledge import router as knowledge_router
from backend.app.core.config import BASE_DIR

def create_app(
    container_factory: Callable[[], ApplicationContainer] = build_container,
    *,
    api_key: str | None = None,
    api_key_file: Path | None = None
) -> FastAPI:

    @asynccontextmanager
    async def lifespan(application: FastAPI):

        if api_key_file is not None:

            configure_logging()

            application.state.api_key = read_api_key(api_key_file)

        else:

            application.state.api_key = api_key

        application.state.container = container_factory()
        application.state.conversation_lock = Lock()

        try:
            yield
        finally:
            application.state.container = None
            application.state.conversation_lock = None
            application.state.api_key = None

    application = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description="A secure hybrid local and cloud AI assistant.",
        lifespan=lifespan,
        debug=False
    )

    application.add_middleware(APISecurityMiddleware)

    application.add_exception_handler(
        RequestValidationError,
        validation_error_handler
    )

    application.add_exception_handler(
        Exception,
        internal_error_handler
    )

    application.include_router(health_router)
    application.include_router(system_router)
    application.include_router(agents_router)
    application.include_router(memories_router)
    application.include_router(knowledge_router)

    for router in (
        chat_router,
        streaming_router,
        conversations_router
    ):

        application.include_router(
            router,
            dependencies=[Depends(require_api_key)]
        )

    @application.get("/", tags=["System"])
    async def root() -> dict[str, str]:

        return {
            "name": APP_NAME,
            "version": APP_VERSION,
            "status": "running"
        }

    return application


from backend.app.memory.runtime import build_persistent_container


def build_default_container():

    return build_persistent_container(
        prompt_profile=os.environ.get("AQL_LOCAL_PROMPT_PROFILE", "baseline"),
        query_profile=os.environ.get("AQL_RAG_QUERY_PROFILE", "original"),
        knowledge_root=BASE_DIR / "data" / "documents",
        knowledge_database_path=(
            BASE_DIR / "data" / "knowledge.sqlite3"
        )
    )


app = create_app(
    container_factory=build_default_container,
    api_key_file=(
        Path.home() / ".config" / "aql-ai" / "backend-api.key"
    )
)
