# Insurance Certificate Analyser

Automated tool to compare old and new insurance certificates (ACORD 25-style) and generate detailed change reports. Replaces the manual process of reviewing certificate renewals by parsing documents, identifying differences, and categorizing changes by severity.

## Features

- **Parse certificates** from PDF, images (PNG/JPG/TIFF), or plain text
- **OCR fallback** for scanned/image-based PDFs via Tesseract
- **Compare two certificates** field by field across all policy types
- **Severity classification** — CRITICAL, WARNING, INFO, OK
- **Reports** in plain text or styled HTML
- **CLI interface** for quick command-line use

## Supported Certificate Fields

- Certificate number, issue date, producer, insured info
- Insurer/carrier details (name, NAIC number)
- Policy types: General Liability, Auto, Umbrella, Workers Comp, Professional Liability, and more
- Coverage limits, deductibles, effective/expiration dates
- Additional insured status, waiver of subrogation
- Certificate holder, description of operations, cancellation clause

## Installation

```bash
pip install -r requirements.txt
```

For OCR support on scanned documents, install Tesseract:
```bash
# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# macOS
brew install tesseract
```

## Usage

### Compare two certificates (text report to stdout)

```bash
python -m certificate_analyser old_cert.pdf new_cert.pdf
```

### Save report to file

```bash
python -m certificate_analyser old_cert.pdf new_cert.pdf -o report.txt
```

### Generate HTML report

```bash
python -m certificate_analyser old_cert.pdf new_cert.pdf -f html -o report.html
```

### Generate both text and HTML reports

```bash
python -m certificate_analyser old_cert.pdf new_cert.pdf -o report.txt --html-output report.html
```

### Demo with sample certificates

```bash
python -m certificate_analyser samples/old_certificate.txt samples/new_certificate.txt
```

## Severity Levels

| Severity | Meaning |
|----------|---------|
| CRITICAL | Coverage dropped, policy removed, coverage lapse |
| WARNING  | Limit decreased, deductible increased, insurer removed |
| INFO     | Neutral changes (new policy number, date renewal) |
| OK       | Improvements (limit increased, coverage added) |

## Running Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

## Project Structure

```
certificate_analyser/
  __init__.py          # Package init
  __main__.py          # python -m entry point
  cli.py               # Command-line interface
  models.py            # Data models (InsuranceCertificate, Policy, etc.)
  parser.py            # Certificate text extraction and parsing
  comparator.py        # Comparison engine with severity classification
  report.py            # Plain-text and HTML report generators
samples/
  old_certificate.txt  # Sample old certificate
  new_certificate.txt  # Sample new certificate
tests/
  test_parser.py       # Parser tests
  test_comparator.py   # Comparison engine tests
  test_report.py       # Report generation tests
```
