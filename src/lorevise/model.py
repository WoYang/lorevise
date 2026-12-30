"""Decision intent, implementation declarations and evidence are distinct."""

from dataclasses import dataclass, field


class InputError(ValueError):
    """A workspace input is invalid or could not be read safely."""


@dataclass(frozen=True)
class Evidence:
    result: str
    report: str
    environment: str
    observed: str
    fingerprint: str = ""


@dataclass(frozen=True)
class Link:
    state: str
    sources: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()
    evidence: Evidence | None = None
    cases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Invariant:
    id: str
    description: str
    tests: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class Behavior:
    description: str
    tests: dict[str, tuple[str, ...]]
    targets: dict[str, str]
    different: bool


@dataclass(frozen=True)
class Decision:
    id: str
    title: str
    status: str
    source: str
    date: str = ""
    area: str = "General"
    owner: str = ""
    risk: str = "normal"
    tags: tuple[str, ...] = ()
    depends_on: tuple[str, ...] = ()
    supersedes: tuple[str, ...] = ()
    sections: dict[str, str] = field(default_factory=dict)
    targets: dict[str, Link] = field(default_factory=dict)
    invariants: tuple[Invariant, ...] = ()
    level: str = ""
    reassesses: str = ""
    metadata_source: str = ""

    @property
    def review_status(self) -> str:
        if self.status == "accepted" and not self.sections.get("decision"):
            return "proposed"
        return self.status


@dataclass(frozen=True, order=True)
class Finding:
    severity: str
    code: str
    decision: str
    detail: str
    target: str = ""


@dataclass(frozen=True)
class Observation:
    implementation: str
    verification: str
    fingerprint: str = ""
    missing: tuple[str, ...] = ()
    cases: dict[str, str] = field(default_factory=dict)
    run: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Record:
    decision: Decision
    effective: str
    successors: tuple[str, ...]
    observations: dict[str, Observation]
    findings: tuple[Finding, ...]
    behaviors: dict[str, Behavior] = field(default_factory=dict)

    @property
    def priority(self) -> str:
        if self.decision.risk == "critical" or any(
            item.severity == "error" or item.code == "reported-failed" for item in self.findings
        ):
            return "critical"
        return "high" if self.findings else self.decision.risk

    @property
    def current(self) -> bool:
        return self.effective == "accepted" and not any(
            item.severity == "error"
            or item.code
            in {
                "stale",
                "unbound",
                "reported-failed",
                "reported-blocked",
                "reported-skipped",
                "unknown",
                "inactive-dependency",
                "unreliable-dependency",
            }
            for item in self.findings
        )
