"""Data models for insurance certificate fields."""

from dataclasses import dataclass, field, fields
from typing import Optional
from datetime import date


@dataclass
class PolicyHolder:
    """Information about the insured party."""
    name: Optional[str] = None
    address: Optional[str] = None
    contact_number: Optional[str] = None
    email: Optional[str] = None

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass
class Insurer:
    """Information about the insurance company / carrier."""
    name: Optional[str] = None
    naic_number: Optional[str] = None
    address: Optional[str] = None
    contact_number: Optional[str] = None

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass
class CoverageItem:
    """A single line of coverage within a policy."""
    coverage_type: Optional[str] = None
    limit: Optional[str] = None
    deductible: Optional[str] = None
    premium: Optional[str] = None

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass
class Policy:
    """A single insurance policy on the certificate."""
    policy_type: Optional[str] = None          # e.g. General Liability, Auto, Workers Comp
    policy_number: Optional[str] = None
    effective_date: Optional[str] = None
    expiration_date: Optional[str] = None
    coverages: list[CoverageItem] = field(default_factory=list)
    additional_insured: Optional[str] = None
    subrogation_waiver: Optional[bool] = None

    def to_dict(self) -> dict:
        d = {}
        for f in fields(self):
            val = getattr(self, f.name)
            if f.name == "coverages":
                d["coverages"] = [c.to_dict() for c in val]
            else:
                d[f.name] = val
        return d


@dataclass
class InsuranceCertificate:
    """Complete parsed representation of an insurance certificate (ACORD 25-style)."""
    certificate_number: Optional[str] = None
    issue_date: Optional[str] = None
    producer: Optional[str] = None            # The insurance agency / broker
    insured: Optional[PolicyHolder] = field(default_factory=PolicyHolder)
    insurers: list[Insurer] = field(default_factory=list)
    policies: list[Policy] = field(default_factory=list)
    certificate_holder: Optional[str] = None
    description_of_operations: Optional[str] = None
    cancellation_clause: Optional[str] = None
    source_file: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "certificate_number": self.certificate_number,
            "issue_date": self.issue_date,
            "producer": self.producer,
            "insured": self.insured.to_dict() if self.insured else None,
            "insurers": [ins.to_dict() for ins in self.insurers],
            "policies": [p.to_dict() for p in self.policies],
            "certificate_holder": self.certificate_holder,
            "description_of_operations": self.description_of_operations,
            "cancellation_clause": self.cancellation_clause,
            "source_file": self.source_file,
        }

    def get_policy_by_type(self, policy_type: str) -> Optional[Policy]:
        """Find a policy by its type (case-insensitive partial match)."""
        policy_type_lower = policy_type.lower()
        for p in self.policies:
            if p.policy_type and policy_type_lower in p.policy_type.lower():
                return p
        return None
