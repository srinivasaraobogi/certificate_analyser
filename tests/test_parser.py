"""Tests for the certificate parser."""

import os
import pytest

from certificate_analyser.parser import parse_certificate, parse_certificate_text

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def _read_sample(name: str) -> str:
    with open(os.path.join(SAMPLES_DIR, name)) as f:
        return f.read()


class TestParseOldCertificate:
    @pytest.fixture(autouse=True)
    def setup(self):
        text = _read_sample("old_certificate.txt")
        self.cert = parse_certificate_text(text, source_file="old_certificate.txt")

    def test_certificate_number(self):
        assert self.cert.certificate_number == "COI-2025-00451"

    def test_issue_date(self):
        assert self.cert.issue_date is not None
        assert "01/15/2025" in self.cert.issue_date or "2025" in self.cert.issue_date

    def test_producer(self):
        assert self.cert.producer is not None
        assert "ABC Insurance" in self.cert.producer or "abc" in self.cert.producer.lower()

    def test_insured_name(self):
        assert self.cert.insured is not None
        assert "Acme Construction" in self.cert.insured.name

    def test_insurers(self):
        assert len(self.cert.insurers) >= 2
        names = [i.name.lower() for i in self.cert.insurers]
        assert any("national indemnity" in n for n in names)

    def test_policies_count(self):
        assert len(self.cert.policies) >= 3  # GL, Auto, Umbrella, WC

    def test_gl_policy(self):
        gl = self.cert.get_policy_by_type("general liability")
        assert gl is not None
        assert gl.policy_number is not None
        assert len(gl.coverages) >= 3

    def test_auto_policy(self):
        auto = self.cert.get_policy_by_type("automobile")
        assert auto is not None

    def test_workers_comp(self):
        wc = self.cert.get_policy_by_type("workers comp")
        assert wc is not None

    def test_certificate_holder(self):
        assert self.cert.certificate_holder is not None
        assert "Texas" in self.cert.certificate_holder or "DOT" in self.cert.certificate_holder


class TestParseNewCertificate:
    @pytest.fixture(autouse=True)
    def setup(self):
        text = _read_sample("new_certificate.txt")
        self.cert = parse_certificate_text(text, source_file="new_certificate.txt")

    def test_certificate_number(self):
        assert self.cert.certificate_number == "COI-2026-00512"

    def test_producer_changed(self):
        assert self.cert.producer is not None
        assert "XYZ" in self.cert.producer or "xyz" in self.cert.producer.lower()

    def test_insured_name_same(self):
        assert "Acme Construction" in self.cert.insured.name

    def test_gl_limits_increased(self):
        gl = self.cert.get_policy_by_type("general liability")
        assert gl is not None
        occ = next((c for c in gl.coverages if "occurrence" in c.coverage_type.lower()), None)
        assert occ is not None
        assert "2,000,000" in occ.limit


class TestParseFromFile:
    def test_parse_txt_file(self):
        path = os.path.join(SAMPLES_DIR, "old_certificate.txt")
        cert = parse_certificate(path)
        assert cert.certificate_number is not None
        assert cert.source_file == path
