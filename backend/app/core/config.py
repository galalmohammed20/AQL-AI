"""Central configuration management for AQL AI."""

import os
from pathlib import Path
from dotenv import dotenv_values
from backend.app.core.generation_config import GenerationOptions


BASE_DIR = Path(__file__).resolve().parents[3]
ENV_FILE = BASE_DIR / ".env"


def read_config():
    file_values = dotenv_values(ENV_FILE, interpolate=False)
    return {**file_values, **os.environ}


def parse_bool(value):
    value = str(value).strip().lower()

    if value == "true":
        return True

    if value == "false":
        return False

    raise ValueError("Invalid boolean configuration")


def load_settings():
    config = read_config()

    settings = {
        "app_name": config.get("APP_NAME", "AQL AI"),
        "app_env": config.get("APP_ENV", "development"),
        "api_host": config.get("API_HOST", "127.0.0.1"),
        "api_port": int(config.get("API_PORT", "8000")),
        "debug": parse_bool(config.get("DEBUG", "false")),

        "llm_provider": (
            config.get("LLM_PROVIDER") or "echo"
        ).strip().lower(),

        "llama_cpp_base_url": config.get(
            "LLAMA_CPP_BASE_URL",
            "http://127.0.0.1:8081"
        ),

        "llama_cpp_api_key_file": str(
            Path.home() / ".config" / "aql-ai" / "llama-api.key"
        ),

        "llama_cpp_model": config.get(
            "LLAMA_CPP_MODEL",
            "qwen2.5-0.5b-instruct"
        ),

        "ollama_base_url": config.get(
            "OLLAMA_BASE_URL",
            "http://127.0.0.1:11434"
        ),

        "local_model": config.get("LOCAL_MODEL", ""),

        "cloud_enabled": parse_bool(
            config.get("CLOUD_ENABLED", "false")
        ),

        "database_path": config.get(
            "DATABASE_PATH",
            "data/aql_ai.db"
        ),

        "agents_enabled": parse_bool(
            config.get("AGENTS_ENABLED", "false")
        ),

        "human_approval_required": parse_bool(
            config.get("HUMAN_APPROVAL_REQUIRED", "true")
        ),
    }

    settings["llama_cpp_generation"] = GenerationOptions(
        max_tokens=int(config.get("LLAMA_CPP_MAX_TOKENS", "256")),
        temperature=float(config.get("LLAMA_CPP_TEMPERATURE", "0.3")),
        top_p=float(config.get("LLAMA_CPP_TOP_P", "0.9")),
        top_k=int(config.get("LLAMA_CPP_TOP_K", "40")),
        repeat_penalty=float(config.get("LLAMA_CPP_REPEAT_PENALTY", "1.1")),
    ).as_payload()

    if not 1 <= settings["api_port"] <= 65535:
        raise ValueError("API_PORT must be between 1 and 65535")

    if settings["app_env"] not in (
        "development", "testing", "production"
    ):
        raise ValueError("Invalid APP_ENV")

    if settings["cloud_enabled"]:
        if not (config.get("OPENAI_API_KEY") or "").strip():
            raise ValueError("Cloud mode requires an API key")

    return settings


def get_openai_api_key():
    return read_config().get("OPENAI_API_KEY") or ""
