"""Multilingual text normalization for AQL AI."""

import unicodedata

from dataclasses import dataclass, field

from backend.app.rag.parser import ParsedDocument


ARABIC_TRANSLATION = str.maketrans({
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ـ": None,
    **{
        chr(code): None
        for code in range(0x064B, 0x0653)
    },
    "\u0670": None,
})


def normalize_text(text: str) -> str:
    """Canonical text for document processing."""

    if not isinstance(text, str):

        raise TypeError("Text must be a string")

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    return unicodedata.normalize("NFC", text)


def normalize_for_search(text: str) -> str:
    """Normalize text for multilingual retrieval."""

    text = normalize_text(text)

    text = unicodedata.normalize("NFKC", text)

    text = text.casefold()

    text = text.translate(ARABIC_TRANSLATION)

    return " ".join(text.split())


@dataclass(frozen=True, slots=True)
class NormalizedDocument:

    original: ParsedDocument = field(repr=False)

    text: str = field(repr=False)

    search_text: str = field(repr=False)

    @property
    def source(self) -> str:

        return self.original.source

    @property
    def sha256(self) -> str:

        return self.original.sha256

    @property
    def character_count(self) -> int:

        return len(self.text)


class TextNormalizer:

    def normalize(
        self,
        document: ParsedDocument
    ) -> NormalizedDocument:

        if not isinstance(document, ParsedDocument):

            raise TypeError("Expected ParsedDocument")

        return NormalizedDocument(
            original=document,
            text=normalize_text(document.text),
            search_text=normalize_for_search(
                document.text
            ),
        )
