"""Compare two insurance certificates and identify all differences.

Produces a structured list of changes categorised by severity.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from .models import InsuranceCertificate, Policy, CoverageItem


class Severity(str, Enum):
    """How critical a detected change is."""
    CRITICAL = "CRITICAL"      # coverage dropped, lapse in dates, missing policy
    WARNING = "WARNING"        # limit decreased, deductible increased
    INFO = "INFO"              # cosmetic / neutral changes
    OK = "OK"                  # value stayed the same or improved


@dataclass
class Change:
    """A single difference between old and new certificates."""
    category: str              # e.g. "Policy: General Liability"
    field: str                 # e.g. "Each Occurrence Limit"
    old_value: Optional[str]
    new_value: Optional[str]
    severity: Severity
    message: str               # Human-readable explanation

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "field": self.field,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "severity": self.severity.value,
            "message": self.message,
        }


@dataclass
class ComparisonResult:
    """Full result of comparing two certificates."""
    old_source: Optional[str] = None
    new_source: Optional[str] = None
    changes: list[Change] = field(default_factory=list)

    @property
    def critical_changes(self) -> list[Change]:
        return [c for c in self.changes if c.severity == Severity.CRITICAL]

    @property
    def warnings(self) -> list[Change]:
        return [c for c in self.changes if c.severity == Severity.WARNING]

    @property
    def info_changes(self) -> list[Change]:
        return [c for c in self.changes if c.severity == Severity.INFO]

    @property
    def ok_items(self) -> list[Change]:
        return [c for c in self.changes if c.severity == Severity.OK]

    @property
    def has_critical(self) -> bool:
        return len(self.critical_changes) > 0

    def summary_counts(self) -> dict[str, int]:
        return {
            "critical": len(self.critical_changes),
            "warning": len(self.warnings),
            "info": len(self.info_changes),
            "ok": len(self.ok_items),
            "total": len(self.changes),
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalise(value: Optional[str]) -> str:
    """Lowercase, strip whitespace for comparison."""
    if value is None:
        return ""
    return " ".join(value.lower().split())


def _money_to_int(value: Optional[str]) -> Optional[int]:
    """Try to parse a dollar amount like '$1,000,000' to an int."""
    if not value:
        return None
    cleaned = value.replace("$", "").replace(",", "").strip()
    try:
        return int(cleaned)
    except ValueError:
        try:
            return int(float(cleaned))
        except ValueError:
            return None


def _compare_simple(category: str, field_name: str,
                    old_val: Optional[str], new_val: Optional[str]) -> Optional[Change]:
    """Compare two simple string fields."""
    if _normalise(old_val) == _normalise(new_val):
        return None
    if old_val and not new_val:
        return Change(category, field_name, old_val, new_val,
                      Severity.WARNING, f"{field_name} was removed")
    if not old_val and new_val:
        return Change(category, field_name, old_val, new_val,
                      Severity.INFO, f"{field_name} was added")
    return Change(category, field_name, old_val, new_val,
                  Severity.INFO, f"{field_name} changed")


def _compare_money(category: str, field_name: str,
                   old_val: Optional[str], new_val: Optional[str]) -> Optional[Change]:
    """Compare two monetary limit values."""
    old_int = _money_to_int(old_val)
    new_int = _money_to_int(new_val)

    if old_int == new_int:
        return None

    if old_int is not None and new_int is None:
        return Change(category, field_name, old_val, new_val,
                      Severity.CRITICAL, f"{field_name} coverage REMOVED")

    if old_int is None and new_int is not None:
        return Change(category, field_name, old_val, new_val,
                      Severity.INFO, f"{field_name} coverage ADDED (${new_int:,})")

    if old_int is not None and new_int is not None:
        if new_int < old_int:
            return Change(category, field_name, old_val, new_val,
                          Severity.WARNING,
                          f"{field_name} DECREASED from {old_val} to {new_val}")
        else:
            return Change(category, field_name, old_val, new_val,
                          Severity.OK,
                          f"{field_name} INCREASED from {old_val} to {new_val}")

    # Fallback – textual comparison
    return _compare_simple(category, field_name, old_val, new_val)


# ---------------------------------------------------------------------------
# Policy-level comparison
# ---------------------------------------------------------------------------

def _match_policies(old_policies: list[Policy],
                    new_policies: list[Policy]) -> list[tuple[Optional[Policy], Optional[Policy]]]:
    """Pair up policies from old and new by type (fuzzy match)."""
    used_new = set()
    pairs: list[tuple[Optional[Policy], Optional[Policy]]] = []

    for old_p in old_policies:
        best = None
        for i, new_p in enumerate(new_policies):
            if i in used_new:
                continue
            if (old_p.policy_type and new_p.policy_type and
                    _normalise(old_p.policy_type) == _normalise(new_p.policy_type)):
                best = i
                break
        if best is not None:
            pairs.append((old_p, new_policies[best]))
            used_new.add(best)
        else:
            pairs.append((old_p, None))

    for i, new_p in enumerate(new_policies):
        if i not in used_new:
            pairs.append((None, new_p))

    return pairs


def _compare_coverages(category: str,
                       old_covs: list[CoverageItem],
                       new_covs: list[CoverageItem]) -> list[Change]:
    """Compare coverage line items between two policies."""
    changes: list[Change] = []

    old_map = {_normalise(c.coverage_type): c for c in old_covs if c.coverage_type}
    new_map = {_normalise(c.coverage_type): c for c in new_covs if c.coverage_type}

    all_keys = set(old_map.keys()) | set(new_map.keys())
    for key in sorted(all_keys):
        old_c = old_map.get(key)
        new_c = new_map.get(key)
        label = (old_c or new_c).coverage_type or key

        if old_c and not new_c:
            changes.append(Change(
                category, label,
                old_c.limit, None,
                Severity.CRITICAL,
                f"Coverage '{label}' was REMOVED",
            ))
            continue
        if not old_c and new_c:
            changes.append(Change(
                category, label,
                None, new_c.limit,
                Severity.INFO,
                f"Coverage '{label}' was ADDED with limit {new_c.limit}",
            ))
            continue

        # Both exist – compare limit
        ch = _compare_money(category, f"{label} Limit", old_c.limit, new_c.limit)
        if ch:
            changes.append(ch)

        # Compare deductible
        ch = _compare_money(category, f"{label} Deductible", old_c.deductible, new_c.deductible)
        if ch:
            changes.append(ch)

    return changes


def _compare_policy_pair(old_p: Optional[Policy], new_p: Optional[Policy]) -> list[Change]:
    """Compare a matched pair of policies."""
    changes: list[Change] = []

    if old_p and not new_p:
        changes.append(Change(
            f"Policy: {old_p.policy_type}", "Policy",
            old_p.policy_type, None,
            Severity.CRITICAL,
            f"Policy '{old_p.policy_type}' was REMOVED entirely",
        ))
        return changes

    if not old_p and new_p:
        changes.append(Change(
            f"Policy: {new_p.policy_type}", "Policy",
            None, new_p.policy_type,
            Severity.INFO,
            f"New policy '{new_p.policy_type}' was ADDED",
        ))
        return changes

    category = f"Policy: {old_p.policy_type}"

    # Policy number
    ch = _compare_simple(category, "Policy Number", old_p.policy_number, new_p.policy_number)
    if ch:
        changes.append(ch)

    # Dates
    ch = _compare_simple(category, "Effective Date", old_p.effective_date, new_p.effective_date)
    if ch:
        changes.append(ch)
    ch = _compare_simple(category, "Expiration Date", old_p.expiration_date, new_p.expiration_date)
    if ch:
        changes.append(ch)

    # Coverages
    changes.extend(_compare_coverages(category, old_p.coverages, new_p.coverages))

    # Additional insured
    ch = _compare_simple(category, "Additional Insured", old_p.additional_insured, new_p.additional_insured)
    if ch:
        changes.append(ch)

    # Subrogation waiver
    old_sw = "Yes" if old_p.subrogation_waiver else ("No" if old_p.subrogation_waiver is False else None)
    new_sw = "Yes" if new_p.subrogation_waiver else ("No" if new_p.subrogation_waiver is False else None)
    ch = _compare_simple(category, "Waiver of Subrogation", old_sw, new_sw)
    if ch:
        changes.append(ch)

    return changes


# ---------------------------------------------------------------------------
# Top-level comparison
# ---------------------------------------------------------------------------

def compare_certificates(old: InsuranceCertificate,
                         new: InsuranceCertificate) -> ComparisonResult:
    """Compare two insurance certificates and return all detected changes."""
    result = ComparisonResult(
        old_source=old.source_file,
        new_source=new.source_file,
    )

    # Header fields
    for field_name, attr in [
        ("Certificate Number", "certificate_number"),
        ("Issue Date", "issue_date"),
        ("Producer", "producer"),
        ("Certificate Holder", "certificate_holder"),
        ("Description of Operations", "description_of_operations"),
        ("Cancellation Clause", "cancellation_clause"),
    ]:
        ch = _compare_simple("Certificate", field_name,
                             getattr(old, attr), getattr(new, attr))
        if ch:
            result.changes.append(ch)

    # Insured info
    if old.insured and new.insured:
        for field_name, attr in [
            ("Insured Name", "name"),
            ("Insured Address", "address"),
            ("Insured Contact", "contact_number"),
            ("Insured Email", "email"),
        ]:
            ch = _compare_simple("Insured", field_name,
                                 getattr(old.insured, attr), getattr(new.insured, attr))
            if ch:
                result.changes.append(ch)

    # Insurer changes (simple name check)
    old_insurer_names = {_normalise(i.name) for i in old.insurers if i.name}
    new_insurer_names = {_normalise(i.name) for i in new.insurers if i.name}
    for removed in old_insurer_names - new_insurer_names:
        result.changes.append(Change(
            "Insurers", "Carrier", removed, None,
            Severity.WARNING, f"Insurer '{removed}' was removed",
        ))
    for added in new_insurer_names - old_insurer_names:
        result.changes.append(Change(
            "Insurers", "Carrier", None, added,
            Severity.INFO, f"Insurer '{added}' was added",
        ))

    # Policy-level comparison
    pairs = _match_policies(old.policies, new.policies)
    for old_p, new_p in pairs:
        result.changes.extend(_compare_policy_pair(old_p, new_p))

    return result
