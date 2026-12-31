"""Constrained generation for explicitly required tools."""

import httpx

from backend.app.core.schemas import Message

from backend.app.llm.echo import EchoProvider

from backend.app.llm.llama_cpp import LlamaCppProvider

from backend.app.rag.security import RAGSecurityPolicy


def build_required_schema(definition):

    return {
        "type": "object",
        "properties": {
            "tool_name": {
                "type": "string",
                "enum": [definition.name]
            },
            "arguments": definition.input_schema
        },
        "required": [
            "tool_name",
            "arguments"
        ],
        "additionalProperties": False
    }


def generate_required_call(
    provider,
    messages,
    definition
):

    RAGSecurityPolicy().validate_provider(
        provider,
        location="local"
    )

    if definition.requires_confirmation:

        raise PermissionError(
            "Required tool is not approved for automatic execution"
        )

    if type(provider) is EchoProvider:

        return provider.generate(messages)

    if type(provider) is not LlamaCppProvider:

        raise PermissionError(
            "Structured generation requires a trusted provider"
        )

    headers = {}

    if provider.api_key:

        headers["Authorization"] = (
            f"Bearer {provider.api_key}"
        )

    payload = {
        "model": provider.model,
        "messages": [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ],
        **provider.options.as_payload(),
        "temperature": 0,
        "stream": False,
        "response_format": {
            "type": "json_object",
            "schema": build_required_schema(definition)
        }
    }

    with httpx.Client(
        base_url=provider.base_url,
        headers=headers,
        timeout=90,
        trust_env=False,
        follow_redirects=False
    ) as client:

        response = client.post(
            "/v1/chat/completions",
            json=payload
        )

        response.raise_for_status()

        data = response.json()

        message = data["choices"][0]["message"]

        return Message(
            message["role"],
            message["content"]
        )
