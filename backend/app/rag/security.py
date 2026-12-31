"""Local-first security policy for RAG retrieval."""

import ipaddress
import unicodedata

from dataclasses import replace
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from backend.app.llm.echo import EchoProvider
from backend.app.llm.llama_cpp import LlamaCppProvider

from backend.app.routing.schemas import (
    RoutingMode,
    RoutingRequest,
)

from backend.app.routing.errors import (
    CloudRoutingDeniedError,
)

from backend.app.rag.retrieval_models import RetrievalHit


class RAGPrivacyError(CloudRoutingDeniedError):
    """RAG privacy policy violation."""


class RAGSecurityError(ValueError):
    """Unsafe RAG reference data."""


def is_loopback_url(url: str) -> bool:

    try:

        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):

            return False

        if parsed.username or parsed.password:

            return False

        if not parsed.hostname:

            return False

        return ipaddress.ip_address(
            parsed.hostname
        ).is_loopback

    except (ValueError, TypeError):

        return False


class RAGSecurityPolicy:

    def constrain_request(
        self,
        request: RoutingRequest,
        *,
        use_rag: bool
    ) -> RoutingRequest:

        if type(use_rag) is not bool:

            raise TypeError("Invalid RAG flag")

        if not use_rag:

            return request

        if request.mode == RoutingMode.CLOUD:

            raise RAGPrivacyError(
                "Cloud RAG is not permitted"
            )

        return replace(
            request,
            mode=RoutingMode.LOCAL,
            allow_cloud=False
        )

    def validate_provider(
        self,
        provider,
        *,
        location: str
    ) -> None:

        if location != "local":

            raise RAGPrivacyError(
                "RAG requires a local provider"
            )

        if type(provider) is EchoProvider:

            return

        if type(provider) is LlamaCppProvider:

            if is_loopback_url(provider.base_url):

                return

        raise RAGPrivacyError(
            "Unapproved RAG inference provider"
        )

    def validate_references(
        self,
        hits: tuple[RetrievalHit, ...]
    ) -> None:

        if len(hits) > 20:

            raise RAGSecurityError(
                "Too many RAG references"
            )

        total_characters = 0

        for hit in hits:

            if not isinstance(hit, RetrievalHit):

                raise RAGSecurityError(
                    "Invalid reference object"
                )

            source = hit.source

            if (
                not isinstance(source, str)
                or not source.strip()
                or len(source) > 512
                or "\\" in source
                or ":" in source
                or any(
                    unicodedata.category(character).startswith("C")
                    for character in source
                )
            ):

                raise RAGSecurityError(
                    "Invalid reference source"
                )

            path = PurePosixPath(source)

            if (
                path.is_absolute()
                or ".." in path.parts
                or not path.name
            ):

                raise RAGSecurityError(
                    "Unsafe reference path"
                )

            if (
                not isinstance(hit.text, str)
                or not hit.text.strip()
                or len(hit.text) > 4096
            ):

                raise RAGSecurityError(
                    "Invalid reference content"
                )

            if any(
                unicodedata.category(character) == "Cc"
                and character not in "\n\r\t"

                for character in hit.text
            ):

                raise RAGSecurityError(
                    "Reference contains control characters"
                )

            if not (
                type(hit.start) is int
                and type(hit.end) is int
                and 0 <= hit.start < hit.end
                and hit.end - hit.start == len(hit.text)
            ):

                raise RAGSecurityError(
                    "Invalid reference offsets"
                )

            total_characters += len(hit.text)

            if total_characters > 50000:

                raise RAGSecurityError(
                    "RAG reference data exceeds limit"
                )
