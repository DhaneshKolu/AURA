from pathlib import Path


ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


def validate_document(
    filename: str,
    file_size: int,
) -> str:

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. "
            "Allowed types: PDF, DOCX, TXT, Markdown."
        )

    if file_size <= 0:
        raise ValueError("File cannot be empty.")

    if file_size > MAX_FILE_SIZE:
        raise ValueError(
            "File size exceeds the 10 MB limit."
        )

    return extension