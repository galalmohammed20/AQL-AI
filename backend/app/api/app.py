"""AQL AI REST API application."""

from fastapi import FastAPI

from backend.app.main import APP_NAME, APP_VERSION


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="A secure hybrid local and cloud AI assistant."
)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "status": "running"
    }
