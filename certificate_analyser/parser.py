"""Parse insurance certificates from PDF and image files.

Extracts structured data from ACORD 25-style Certificate of Liability Insurance
documents using text extraction (pdfplumber) and OCR (pytesseract) as fallback.
"""

import re
import os
from typing import Optional

from .models import (
    InsuranceCertificate,
    PolicyHolder,
    Insurer,
    Policy,
    CoverageItem,
)


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF using pdfplumber."""
    import pdfplumber

    text_parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def extract_text_from_image(file_path: str) -> str:
    """Extract text from an image using Tesseract OCR."""
    import pytesseract
    from PIL import Image

    image = Image.open(file_path)
    return pytesseract.image_to_string(image)


def extract_text(file_path: str) -> str:
    """Extract text from a certificate file (PDF or image).

    Falls back to OCR if PDF text extraction yields minimal content.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        text = extract_text_from_pdf(file_path)
        # If PDF text extraction gave very little, try OCR on rendered pages
        if len(text.strip()) < 50:
            try:
                text = _ocr_pdf(file_path)
            except Exception:
                pass  # keep whatever pdfplumber returned
        return text
    elif ext in (".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"):
        return extract_text_from_image(file_path)
    elif ext == ".txt":
        with open(file_path, "r") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file format: {ext}")


def _ocr_pdf(file_path: str) -> str:
    """Render each page of a PDF to an image and OCR it."""
    import pdfplumber
    import pytesseract

    text_parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            img = page.to_image(resolution=300).original
            text_parts.append(pytesseract.image_to_string(img))
    return "\n".join(text_parts)


# ---------------------------------------------------------------------------
# Regex-based field extraction helpers
# ---------------------------------------------------------------------------

def _find(pattern: str, text: str, flags=re.IGNORECASE) -> Optional[str]:
    """Return the first captured group, or None."""
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else None


def _find_all(pattern: str, text: str, flags=re.IGNORECASE) -> list[str]:
    return [m.strip() for m in re.findall(pattern, text, flags)]


_DATE_PAT = r"(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})"


def _parse_certificate_number(text: str) -> Optional[str]:
    return _find(r"certificate\s*(?:number|no|#)[:\s]*(\S+)", text)


def _parse_issue_date(text: str) -> Optional[str]:
    # Look for "DATE (MM/DD/YYYY)" near top, or "date:" field
    return _find(r"(?:date|issued)[:\s]*" + _DATE_PAT, text)


def _parse_producer(text: str) -> Optional[str]:
    # In ACORD forms, "PRODUCER" is a section header.
    # The actual producer name is typically on the next line.
    m = re.search(r"^PRODUCER\b.*$\n\s*(.+)$", text, re.I | re.M)
    if m:
        return m.group(1).strip()
    # Fallback: "Producer: <value>" on same line
    return _find(r"producer[:\s]+([A-Za-z][^\n]{4,})", text)


def _parse_insured(text: str) -> PolicyHolder:
    holder = PolicyHolder()
    # Insured name is typically right after "INSURED" label
    holder.name = _find(r"insured[:\s]*([^\n]{3,})", text)
    # Try to find address near insured block
    holder.address = _find(
        r"insured[:\s]*[^\n]*\n\s*([^\n]{5,})", text
    )
    holder.contact_number = _find(r"(?:phone|tel|contact)[:\s]*([\d\-\(\)\s\+]{7,})", text)
    holder.email = _find(r"([\w.\-]+@[\w.\-]+\.\w+)", text)
    return holder


def _parse_insurers(text: str) -> list[Insurer]:
    """Extract insurer / carrier entries (INSURER A, INSURER B, etc.)."""
    insurers = []
    pattern = r"insurer\s*([A-F])[:\s]*([^\n]{3,}?)(?:\s+(\d{4,6}))?"
    # Broader fallback
    for letter in "ABCDEF":
        pat = rf"insurer\s*{letter}[:\s]*([^\n]{{3,}})"
        name = _find(pat, text)
        if name:
            ins = Insurer(name=name)
            # Try to pick up NAIC number on same line
            naic = _find(rf"insurer\s*{letter}[^\n]*?(\d{{5,6}})", text)
            if naic:
                ins.naic_number = naic
            insurers.append(ins)
    return insurers


_POLICY_TYPES = [
    "commercial general liability",
    "general liability",
    "automobile liability",
    "auto liability",
    "umbrella",
    "excess liability",
    "workers compensation",
    "workers comp",
    "professional liability",
    "errors and omissions",
    "commercial property",
    "property insurance",
    "inland marine",
    "cyber liability",
]


def _find_section_boundaries(text_lower: str) -> list[tuple[str, int]]:
    """Find starting positions of each policy type section in the text.

    Deduplicates overlapping matches (e.g. 'general liability' inside
    'commercial general liability').
    """
    found = []
    for ptype in _POLICY_TYPES:
        idx = text_lower.find(ptype)
        if idx >= 0:
            found.append((ptype, idx))
    # Sort by position in text
    found.sort(key=lambda x: x[1])

    # Remove entries whose position falls within the span of a previous entry
    deduped: list[tuple[str, int]] = []
    for ptype, idx in found:
        if deduped:
            prev_type, prev_idx = deduped[-1]
            # If this entry starts within the previous entry's span, skip it
            if idx < prev_idx + len(prev_type):
                # Keep the longer (more specific) match
                if len(ptype) > len(prev_type):
                    deduped[-1] = (ptype, prev_idx)
                continue
        deduped.append((ptype, idx))

    return deduped


def _extract_section_text(text: str, text_lower: str,
                          ptype: str, idx: int,
                          all_sections: list[tuple[str, int]]) -> str:
    """Extract the text belonging to a specific policy section.

    Uses the start of the next section (or DESCRIPTION/CERTIFICATE HOLDER)
    as the end boundary.
    """
    # Find the next section start after this one
    end = len(text)
    for other_type, other_idx in all_sections:
        if other_idx > idx:
            end = other_idx
            break

    # Also check for non-policy section markers
    for marker in [r"description\s*of\s*operations", r"certificate\s*holder"]:
        m = re.search(marker, text_lower[idx:end], re.I)
        if m:
            end = min(end, idx + m.start())

    return text[idx:end]


def _parse_policies(text: str) -> list[Policy]:
    """Extract policy blocks from the certificate text."""
    policies = []
    text_lower = text.lower()

    all_sections = _find_section_boundaries(text_lower)

    for ptype, idx in all_sections:
        policy = Policy(policy_type=ptype.title())

        # Extract just this section's text
        nearby = _extract_section_text(text, text_lower, ptype, idx, all_sections)

        pol_num = _find(r"(?:policy\s*(?:number|no|#)?)[:\s]*([A-Z0-9\-]{4,})", nearby)
        if not pol_num:
            pol_num = _find(r"([A-Z]{1,3}[\-\s]?\d{5,})", nearby)
        policy.policy_number = pol_num

        # Dates
        dates = re.findall(_DATE_PAT, nearby)
        if len(dates) >= 2:
            policy.effective_date = dates[0]
            policy.expiration_date = dates[1]
        elif len(dates) == 1:
            policy.effective_date = dates[0]

        # Coverages / limits
        limit_patterns = [
            (r"each\s*occurrence[:\s]*\$?([\d,]+)", "Each Occurrence"),
            (r"general\s*aggregate[:\s]*\$?([\d,]+)", "General Aggregate"),
            (r"products?\s*[/\-]\s*comp(?:leted)?\s*ops?\s*agg(?:regate)?[:\s]*\$?([\d,]+)",
             "Products/Completed Ops Aggregate"),
            (r"personal\s*(?:&|and)\s*adv(?:ertising)?\s*injury[:\s]*\$?([\d,]+)",
             "Personal & Advertising Injury"),
            (r"damage\s*to\s*rented\s*premises[:\s]*\$?([\d,]+)", "Damage to Rented Premises"),
            (r"med(?:ical)?\s*exp(?:ense)?[:\s]*\$?([\d,]+)", "Medical Expense"),
            (r"combined\s*single\s*limit[:\s]*\$?([\d,]+)", "Combined Single Limit"),
            (r"bodily\s*injury[:\s]*\$?([\d,]+)", "Bodily Injury"),
            (r"property\s*damage[:\s]*\$?([\d,]+)", "Property Damage"),
            (r"(?:each|per)\s*accident[:\s]*\$?([\d,]+)", "Each Accident"),
            (r"disease\s*[\-\u2013]\s*each\s*employee[:\s]*\$?([\d,]+)",
             "Disease - Each Employee"),
            (r"disease\s*[\-\u2013]\s*policy\s*limit[:\s]*\$?([\d,]+)",
             "Disease - Policy Limit"),
        ]
        for pat, label in limit_patterns:
            val = _find(pat, nearby)
            if val:
                policy.coverages.append(CoverageItem(coverage_type=label, limit=f"${val}"))

        # Additional insured / waiver
        if re.search(r"additional\s*insured", nearby, re.I):
            policy.additional_insured = "Yes"
        if re.search(r"waiver\s*of\s*subrogation", nearby, re.I):
            policy.subrogation_waiver = True

        # Avoid duplicates (e.g. "general liability" matching when "commercial general liability" already added)
        existing_types = [p.policy_type.lower() for p in policies]
        if not any(policy.policy_type.lower() in et or et in policy.policy_type.lower() for et in existing_types):
            policies.append(policy)

    return policies


def _parse_certificate_holder(text: str) -> Optional[str]:
    # Look for the CERTIFICATE HOLDER section (typically near end of document).
    # Match "CERTIFICATE HOLDER:" at the start of a line followed by name
    # on same line or next line.
    m = re.search(
        r"^CERTIFICATE\s+HOLDER\s*:\s*(.+)$",
        text, re.I | re.M,
    )
    if m:
        val = m.group(1).strip()
        if len(val) >= 3:
            return val
    # Name on next line
    m = re.search(
        r"^CERTIFICATE\s+HOLDER\s*:?\s*$\n\s*(.+)$",
        text, re.I | re.M,
    )
    if m:
        return m.group(1).strip()
    return None


def _parse_description(text: str) -> Optional[str]:
    m = re.search(
        r"description\s*of\s*operations[^:]*[:\s]*(.*?)(?:certificate\s*holder|$)",
        text,
        re.I | re.S,
    )
    if m:
        desc = m.group(1).strip()
        # Clean up – take first meaningful chunk
        lines = [l.strip() for l in desc.split("\n") if l.strip()]
        return "\n".join(lines[:5]) if lines else None
    return None


def _parse_cancellation(text: str) -> Optional[str]:
    return _find(r"cancellation[:\s]*([^\n]{10,})", text)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_certificate(file_path: str) -> InsuranceCertificate:
    """Parse an insurance certificate file and return structured data.

    Supports PDF, PNG, JPG, TIFF, and plain-text files.
    """
    text = extract_text(file_path)
    return parse_certificate_text(text, source_file=file_path)


def parse_certificate_text(text: str, source_file: Optional[str] = None) -> InsuranceCertificate:
    """Parse certificate data from already-extracted text."""
    cert = InsuranceCertificate(source_file=source_file)
    cert.certificate_number = _parse_certificate_number(text)
    cert.issue_date = _parse_issue_date(text)
    cert.producer = _parse_producer(text)
    cert.insured = _parse_insured(text)
    cert.insurers = _parse_insurers(text)
    cert.policies = _parse_policies(text)
    cert.certificate_holder = _parse_certificate_holder(text)
    cert.description_of_operations = _parse_description(text)
    cert.cancellation_clause = _parse_cancellation(text)
    return cert
