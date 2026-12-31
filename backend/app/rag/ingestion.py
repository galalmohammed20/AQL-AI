"""Safe local document ingestion for AQL AI."""

import hashlib
import os
import stat

from dataclasses import dataclass, field
from pathlib import Path


MAX_FILE_SIZE = 5 * 1024 * 1024

SUPPORTED_TYPES = {
    ".txt": "text/plain",
    ".md": "text/markdown",
}


class DocumentIngestionError(ValueError):
    """Document ingestion failed."""


@dataclass(frozen=True, slots=True)
class IngestedDocument:

    source: str
    media_type: str
    size_bytes: int
    sha256: str
    content: bytes = field(repr=False)


class DocumentIngestionService:

    def __init__(
        self,
        root: Path,
        max_file_size: int = MAX_FILE_SIZE
    ) -> None:

        if type(max_file_size) is not int or max_file_size <= 0:

            raise ValueError("Invalid file size limit")

        self.root = Path(root).resolve(strict=True)

        if not self.root.is_dir():

            raise ValueError("Invalid document directory")

        self.max_file_size = max_file_size

    def ingest(
        self,
        filename: str
    ) -> IngestedDocument:

        if (
            not isinstance(filename, str)
            or not filename.strip()
            or "\\" in filename
            or "\x00" in filename
        ):

            raise DocumentIngestionError(
                "Invalid document path"
            )

        relative = Path(filename)

        if relative.is_absolute() or ".." in relative.parts:

            raise DocumentIngestionError(
                "Unsafe document path"
            )

        extension = relative.suffix.lower()

        if extension not in SUPPORTED_TYPES:

            raise DocumentIngestionError(
                "Unsupported document type"
            )

        try:

            path = (self.root / relative).resolve(
                strict=True
            )

            if not path.is_relative_to(self.root):

                raise DocumentIngestionError(
                    "Document is outside the allowed directory"
                )

            descriptor = os.open(
                path,
                os.O_RDONLY
                | os.O_NOFOLLOW
                | os.O_NONBLOCK
            )

            with os.fdopen(descriptor, "rb") as file:

                metadata = os.fstat(file.fileno())

                if not stat.S_ISREG(metadata.st_mode):

                    raise DocumentIngestionError(
                        "Document must be a regular file"
                    )

                if metadata.st_size > self.max_file_size:

                    raise DocumentIngestionError(
                        "Document exceeds size limit"
                    )

                content = file.read(
                    self.max_file_size + 1
                )

        except (OSError, RuntimeError) as error:

            raise DocumentIngestionError(
                "Unable to read document"
            ) from error

        if not content:

            raise DocumentIngestionError(
                "Document is empty"
            )

        if len(content) > self.max_file_size:

            raise DocumentIngestionError(
                "Document exceeds size limit"
            )

        return IngestedDocument(
            source=relative.as_posix(),
            media_type=SUPPORTED_TYPES[extension],
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            content=content,
        )
