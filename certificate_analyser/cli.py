"""Command-line interface for the Insurance Certificate Analyser."""

import argparse
import sys
import os

from .parser import parse_certificate, parse_certificate_text
from .comparator import compare_certificates
from .report import (
    generate_text_report,
    save_text_report,
    save_html_report,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="certificate_analyser",
        description="Compare old and new insurance certificates and generate a change report.",
    )
    parser.add_argument(
        "old_certificate",
        help="Path to the OLD (existing) insurance certificate file (PDF, image, or text)",
    )
    parser.add_argument(
        "new_certificate",
        help="Path to the NEW (updated) insurance certificate file (PDF, image, or text)",
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Output file path for the report (default: print to stdout)",
    )
    parser.add_argument(
        "-f", "--format",
        choices=["text", "html"],
        default="text",
        help="Report output format (default: text)",
    )
    parser.add_argument(
        "--html-output",
        default=None,
        help="Additional HTML report output path (generates both text and HTML)",
    )

    args = parser.parse_args(argv)

    # Validate inputs
    for path, label in [(args.old_certificate, "Old"), (args.new_certificate, "New")]:
        if not os.path.isfile(path):
            print(f"Error: {label} certificate file not found: {path}", file=sys.stderr)
            return 1

    # Parse certificates
    print(f"Parsing old certificate: {args.old_certificate}", file=sys.stderr)
    old_cert = parse_certificate(args.old_certificate)

    print(f"Parsing new certificate: {args.new_certificate}", file=sys.stderr)
    new_cert = parse_certificate(args.new_certificate)

    # Compare
    print("Comparing certificates...", file=sys.stderr)
    result = compare_certificates(old_cert, new_cert)

    # Report
    counts = result.summary_counts()
    print(f"Found {counts['total']} change(s): "
          f"{counts['critical']} critical, {counts['warning']} warning(s), "
          f"{counts['info']} info, {counts['ok']} ok",
          file=sys.stderr)

    if args.format == "html" or (args.output and args.output.endswith(".html")):
        if args.output:
            path = save_html_report(result, args.output, old_cert, new_cert)
            print(f"HTML report saved to: {path}", file=sys.stderr)
        else:
            from .report import generate_html_report
            print(generate_html_report(result, old_cert, new_cert))
    else:
        if args.output:
            path = save_text_report(result, args.output, old_cert, new_cert)
            print(f"Text report saved to: {path}", file=sys.stderr)
        else:
            print(generate_text_report(result, old_cert, new_cert))

    # Optional extra HTML output
    if args.html_output:
        path = save_html_report(result, args.html_output, old_cert, new_cert)
        print(f"HTML report also saved to: {path}", file=sys.stderr)

    return 1 if result.has_critical else 0


if __name__ == "__main__":
    sys.exit(main())
