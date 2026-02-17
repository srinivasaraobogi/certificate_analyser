"""Tests for report generation."""

import os
import pytest

from certificate_analyser.parser import parse_certificate_text
from certificate_analyser.comparator import compare_certificates
from certificate_analyser.report import generate_text_report, generate_html_report

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def _read_sample(name: str) -> str:
    with open(os.path.join(SAMPLES_DIR, name)) as f:
        return f.read()


@pytest.fixture
def old_cert():
    return parse_certificate_text(_read_sample("old_certificate.txt"), "old.txt")


@pytest.fixture
def new_cert():
    return parse_certificate_text(_read_sample("new_certificate.txt"), "new.txt")


@pytest.fixture
def result(old_cert, new_cert):
    return compare_certificates(old_cert, new_cert)


class TestTextReport:
    def test_report_not_empty(self, result, old_cert, new_cert):
        report = generate_text_report(result, old_cert, new_cert)
        assert len(report) > 100

    def test_report_has_header(self, result):
        report = generate_text_report(result)
        assert "INSURANCE CERTIFICATE COMPARISON REPORT" in report

    def test_report_has_summary(self, result):
        report = generate_text_report(result)
        assert "SUMMARY" in report
        assert "Critical" in report

    def test_report_has_changes(self, result):
        report = generate_text_report(result)
        assert "[CRITICAL]" in report or "[WARNING]" in report or "[INFO]" in report

    def test_report_has_end(self, result):
        report = generate_text_report(result)
        assert "END OF REPORT" in report


class TestHtmlReport:
    def test_html_not_empty(self, result, old_cert, new_cert):
        html = generate_html_report(result, old_cert, new_cert)
        assert len(html) > 200

    def test_html_has_structure(self, result):
        html = generate_html_report(result)
        assert "<!DOCTYPE html>" in html
        assert "Insurance Certificate Comparison Report" in html

    def test_html_has_severity_badges(self, result):
        html = generate_html_report(result)
        assert "badge" in html

    def test_html_has_table(self, result):
        html = generate_html_report(result)
        assert "<table>" in html
        assert "<th>" in html


class TestNoChangesReport:
    def test_no_changes_text(self, old_cert):
        result = compare_certificates(old_cert, old_cert)
        report = generate_text_report(result)
        assert "No differences detected" in report

    def test_no_changes_html(self, old_cert):
        result = compare_certificates(old_cert, old_cert)
        html = generate_html_report(result)
        assert "No differences detected" in html
