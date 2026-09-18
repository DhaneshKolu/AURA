from pathlib import Path

import pymupdf
from docx import Document as DocxDocument


def extract_pdf(file_path: str) -> str:
    text_parts: list[str] = []

    with pymupdf.open(file_path) as document:

        for page in document:
            text = page.get_text()

            if text:
                text_parts.append(text)

    return "\n".join(text_parts)


def extract_docx(file_path: str) -> str:
    document = DocxDocument(file_path)

    paragraphs: list[str] = []

    for paragraph in document.paragraphs:

        text = paragraph.text.strip()

        if text:
            paragraphs.append(text)

    return "\n".join(paragraphs)


def extract_text_file(file_path: str) -> str:
    return Path(file_path).read_text(
        encoding="utf-8",
        errors="replace",
    )


def extract_text(
    file_path: str,
    file_type: str,
) -> str:

    if file_type == ".pdf":
        return extract_pdf(file_path)

    if file_type == ".docx":
        return extract_docx(file_path)

    if file_type in {".txt", ".md"}:
        return extract_text_file(file_path)

    raise ValueError(
        f"Unsupported document type: {file_type}"
    )