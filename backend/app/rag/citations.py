"""Source citation validation for AQL AI."""

import re

from dataclasses import dataclass

from backend.app.rag.context_builder import RAGContext


SOURCE_MARKER = re.compile(
    r"\[[sS][0-9][^\]\r\n]*\]"
)

VALID_MARKER = re.compile(
    r"\[S[1-9][0-9]*\]"
)


class CitationValidationError(ValueError):
    """Invalid source citations."""


@dataclass(frozen=True, slots=True)
class Citation:

    label: str

    document_id: str

    chunk_id: str

    source: str

    start: int

    end: int


@dataclass(frozen=True, slots=True)
class CitationReport:

    citations: tuple[Citation, ...]

    unknown_labels: tuple[str, ...]

    malformed_markers: tuple[str, ...]

    missing_required: bool

    has_available_references: bool

    @property
    def is_valid(self) -> bool:

        return not (
            self.unknown_labels
            or self.malformed_markers
            or self.missing_required
        )


class CitationValidator:

    def validate(
        self,
        answer: str,
        context: RAGContext,
        require_citations: bool = True
    ) -> CitationReport:

        if not isinstance(answer, str) or not answer.strip():

            raise CitationValidationError(
                "Answer must contain text"
            )

        if type(require_citations) is not bool:

            raise TypeError("Invalid citation requirement")

        references = {
            reference.label: reference.hit
            for reference in context.references
        }

        if len(references) != len(context.references):

            raise CitationValidationError(
                "Duplicate reference labels"
            )

        citations = []

        unknown = []

        malformed = []

        seen = set()

        for match in SOURCE_MARKER.finditer(answer):

            marker = match.group()

            if marker in seen:

                continue

            seen.add(marker)

            if not VALID_MARKER.fullmatch(marker):

                malformed.append(marker)

                continue

            label = marker[1:-1]

            if label not in references:

                unknown.append(label)

                continue

            hit = references[label]

            citations.append(
                Citation(
                    label=label,
                    document_id=hit.document_id,
                    chunk_id=hit.chunk_id,
                    source=hit.source,
                    start=hit.start,
                    end=hit.end,
                )
            )

        missing = (
            require_citations
            and bool(references)
            and not citations
        )

        return CitationReport(
            citations=tuple(citations),
            unknown_labels=tuple(unknown),
            malformed_markers=tuple(malformed),
            missing_required=missing,
            has_available_references=bool(references),
        )

    def validate_or_raise(
        self,
        answer: str,
        context: RAGContext
    ) -> CitationReport:

        report = self.validate(answer, context)

        if not report.is_valid:

            raise CitationValidationError(
                "Answer contains invalid or missing citations"
            )

        return report
