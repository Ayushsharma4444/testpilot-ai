import re

from dataclasses import dataclass

import pymupdf


MAX_PDF_PAGES = 400
MAX_EXTRACTED_CHARACTERS = 3_000_000


class DRPDFExtractionError(Exception):
    pass


@dataclass
class DRPDFExtractionResult:
    extracted_text: str
    status: str
    page_count: int
    text_char_count: int
    metadata: dict


def normalize_dr_reference(value: str) -> str:

    value = re.sub(
        r"[\s_-]+",
        "",
        value.upper(),
    )

    if value.isdigit():
        value = f"DR{value}"

    return value


def extract_dr_references(
    page_text: str,
    page_number: int,
) -> list[dict]:

    patterns = [
        re.compile(
            r"\b(DR[-_ ]?\d{1,6}[A-Z]?)\b",
            re.IGNORECASE,
        ),

        re.compile(
            r"\bDR\s*(?:NO\.?|NUMBER)\s*[:#-]?\s*"
            r"((?:DR[-_ ]?)?\d{1,6}[A-Z]?)\b",
            re.IGNORECASE,
        ),
    ]

    candidates = []
    seen = set()

    for pattern in patterns:

        for match in pattern.finditer(page_text):

            raw_reference = (
                match.group(1) or match.group(0)
            )

            dr_no = normalize_dr_reference(
                raw_reference
            )

            if not dr_no or dr_no in seen:
                continue

            seen.add(dr_no)

            start = max(
                0,
                match.start() - 180,
            )

            end = min(
                len(page_text),
                match.end() + 300,
            )

            excerpt = page_text[start:end].strip()

            candidates.append({
                "dr_no": dr_no,
                "source_page": page_number,
                "source_excerpt": excerpt,
            })

    return candidates


def extract_dr_pdf(
    pdf_content: bytes,
) -> DRPDFExtractionResult:

    try:

        document = pymupdf.open(
            stream=pdf_content,
            filetype="pdf",
        )

    except Exception as exc:

        raise DRPDFExtractionError(
            "Unable to open PDF. The file may be corrupted."
        ) from exc

    try:

        if document.needs_pass:

            raise DRPDFExtractionError(
                "Password-protected PDFs are not supported."
            )

        page_count = document.page_count

        if page_count == 0:

            raise DRPDFExtractionError(
                "The uploaded PDF contains no pages."
            )

        if page_count > MAX_PDF_PAGES:

            raise DRPDFExtractionError(
                f"PDF exceeds the {MAX_PDF_PAGES} page limit."
            )

        text_parts = []
        page_map = []
        all_references = []

        cursor = 0
        total_chars = 0
        pages_with_text = 0

        for index, page in enumerate(document):

            page_number = index + 1

            page_text = page.get_text(
                "text",
                sort=True,
            ).strip()

            prefix = f"\n\n[PAGE {page_number}]\n"

            text_parts.append(prefix)
            cursor += len(prefix)

            start_char = cursor

            text_parts.append(page_text)

            cursor += len(page_text)

            end_char = cursor

            total_chars += len(page_text)

            if page_text:
                pages_with_text += 1

            page_map.append({

                "page_number": page_number,

                "start_char": start_char,

                "end_char": end_char,

                "char_count": len(page_text),

                "has_text": bool(page_text),

            })

            references = extract_dr_references(
                page_text,
                page_number,
            )

            all_references.extend(references)

            if total_chars > MAX_EXTRACTED_CHARACTERS:

                raise DRPDFExtractionError(
                    "Extracted PDF text exceeds the supported size."
                )

        extracted_text = "".join(text_parts)

        warnings = []

        empty_pages = (
            page_count - pages_with_text
        )

        if empty_pages:

            warnings.append(
                f"{empty_pages} pages have no selectable text. "
                "OCR may be needed."
            )

        if total_chars < 80:

            status = "needs_ocr"

            warnings.append(
                "Very little text could be extracted. "
                "This may be a scanned PDF."
            )

        else:

            status = "text_extracted"

        metadata = {

            "page_count": page_count,

            "text_char_count": total_chars,

            "pages_with_text": pages_with_text,

            "pages_without_text": empty_pages,

            "page_map": page_map,

            "dr_reference_candidates": all_references,

            "warnings": warnings,

            "extraction_method": "pymupdf",

        }

        return DRPDFExtractionResult(

            extracted_text=extracted_text,

            status=status,

            page_count=page_count,

            text_char_count=total_chars,

            metadata=metadata,

        )

    finally:

        document.close()