"""Tests for the certificate comparison engine."""

import os
import pytest

from certificate_analyser.parser import parse_certificate_text
from certificate_analyser.comparator import compare_certificates, Severity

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


class TestComparison:
    def test_changes_detected(self, result):
        assert len(result.changes) > 0

    def test_summary_counts(self, result):
        counts = result.summary_counts()
        assert counts["total"] == len(result.changes)
        assert counts["total"] > 0

    def test_certificate_number_changed(self, result):
        cert_changes = [c for c in result.changes
                        if c.field == "Certificate Number"]
        assert len(cert_changes) == 1

    def test_producer_changed(self, result):
        producer_changes = [c for c in result.changes
                            if c.field == "Producer"]
        assert len(producer_changes) == 1

    def test_insurer_changes(self, result):
        insurer_changes = [c for c in result.changes
                           if c.category == "Insurers"]
        # Hartford removed, Zurich removed, Travelers added
        assert len(insurer_changes) >= 2

    def test_gl_limits_increased(self, result):
        # Each Occurrence went from 1M to 2M -> OK
        occ_changes = [c for c in result.changes
                       if "Each Occurrence" in c.field and "General Liability" in c.category]
        assert len(occ_changes) >= 1
        assert any(c.severity == Severity.OK for c in occ_changes)

    def test_property_damage_decreased(self, result):
        # Property damage went from 250k to 100k -> WARNING
        pd_changes = [c for c in result.changes
                      if "Property Damage" in c.field]
        assert len(pd_changes) >= 1
        assert any(c.severity == Severity.WARNING for c in pd_changes)

    def test_workers_comp_disease_decreased(self, result):
        # Disease - Each Employee went from 1M to 500k -> WARNING
        disease_changes = [c for c in result.changes
                           if "Disease" in c.field and "Employee" in c.field]
        assert len(disease_changes) >= 1
        assert any(c.severity == Severity.WARNING for c in disease_changes)

    def test_policy_numbers_changed(self, result):
        pol_changes = [c for c in result.changes
                       if c.field == "Policy Number"]
        assert len(pol_changes) >= 3  # GL, Auto, Umbrella, WC all changed


class TestIdenticalCertificates:
    def test_no_changes_when_same(self, old_cert):
        result = compare_certificates(old_cert, old_cert)
        assert len(result.changes) == 0
        assert not result.has_critical


class TestMissingPolicy:
    def test_removed_policy_is_critical(self, old_cert, new_cert):
        """If we remove a policy from the new cert, it should be CRITICAL."""
        # Remove workers comp from new
        new_cert.policies = [p for p in new_cert.policies
                             if "workers" not in (p.policy_type or "").lower()]
        result = compare_certificates(old_cert, new_cert)
        removed = [c for c in result.changes
                   if "REMOVED" in c.message and "Workers" in c.category]
        assert len(removed) >= 1
        assert removed[0].severity == Severity.CRITICAL
