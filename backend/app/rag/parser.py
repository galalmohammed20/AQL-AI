"""Document parsing for AQL AI."""

import unicodedata

from dataclasses import dataclass, field

from backend.app.rag.ingestion import IngestedDocument


class DocumentParsingError(ValueError):
    """Document parsing failed."""


@dataclass(frozen=True, slots=True)
class ParsedDocument:

    source: str
    media_type: str
    size_bytes: int
    sha256: str
    text: str = field(repr=False)

    @property
    def character_count(self) -> int:

        return len(self.text)


class DocumentParser:

    SUPPORTED_TYPES = frozenset({
        "text/plain",
        "text/markdown",
    })

    def parse(
        self,
        document: IngestedDocument
    ) -> ParsedDocument:

        if not isinstance(document, IngestedDocument):

            raise TypeError("Expected IngestedDocument")

        if document.media_type not in self.SUPPORTED_TYPES:

            raise DocumentParsingError(
                "Unsupported document format"
            )

        try:

            text = document.content.decode(
                "utf-8-sig",
                errors="strict"
            )

        except UnicodeDecodeError as error:

            raise DocumentParsingError(
                "Document must contain valid UTF-8 text"
            ) from error

        if not text.strip():

            raise DocumentParsingError(
                "Document contains no readable text"
            )

        if any(
            unicodedata.category(character) == "Cc"
            and character not in "\n\r\t"
            for character in text
        ):

            raise DocumentParsingError(
                "Document contains invalid control characters"
            )

        return ParsedDocument(
            source=document.source,
            media_type=document.media_type,
            size_bytes=document.size_bytes,
            sha256=document.sha256,
            text=text,
        )
