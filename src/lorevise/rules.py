"""Opt-in, literal architecture checks over tracked paths and current file contents."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from .catalog import Catalog
from .evidence import checksum
from .model import Finding, InputError
from .parse import identifier, load_yaml, mapping, relative, scalar
from .workspace import GitTree, Workspace


@dataclass(frozen=True)
class Rule:
    id: str
    decision: str
    target: str
    files: str
    operator: str
    literal: str

    def matches(self, name: str) -> bool:
        parts = name.split("/")
        pattern = self.files.split("/")
        if "**" in pattern:
            index = pattern.index("**")
            depth = len(parts) - len(pattern) + 1
            if depth < 0:
                return False
            pattern[index : index + 1] = ["*"] * depth
        return len(parts) == len(pattern) and all(
            fnmatchcase(part, glob) for part, glob in zip(parts, pattern, strict=True)
        )

    def violation(self, name: str, text: str) -> Finding | None:
        if not text.strip():
            raise InputError(f"{self.id}: empty source: {name}")
        position = text.find(self.literal)
        if (position >= 0) != (self.operator == "forbid"):
            return None
        if position >= 0:
            line = text.count("\n", 0, position) + 1
            name = f"{name}:{line}"
        return Finding("error", "rule-violation", self.decision, name, self.target)


@dataclass(frozen=True)
class RuleResult:
    id: str
    decision: str
    target: str
    status: str
    matched: int
    selection: str


def parse_rules(text: str) -> list[Rule]:
    entries = mapping(load_yaml(text), "policy", "rules").get("rules")
    if not isinstance(entries, list) or not entries:
        raise InputError("expected a nonempty rules list")
    rules = {}
    for item in entries:
        fields = mapping(item, "rule", "id decision target files require forbid")
        key = identifier(fields.get("id"))
        if key.casefold() in rules:
            raise InputError(f"duplicate rule ID: {key}")
        if ("require" in fields) == ("forbid" in fields):
            raise InputError(f"{key}: provide exactly one of require or forbid")
        operator = "require" if "require" in fields else "forbid"
        scalar(fields[operator], operator)
        pattern = relative(fields.get("files"))
        if (
            pattern.count("**") > 1
            or any("**" in part and part != "**" for part in pattern.split("/"))
            or pattern.endswith("**")
        ):
            raise InputError(f"{key}: use ** at most once and only as a directory segment")
        rules[key.casefold()] = Rule(
            key,
            identifier(fields.get("decision")),
            identifier(fields.get("target")),
            pattern,
            operator,
            fields[operator],
        )
    return list(rules.values())


def check_rules(
    root: Path,
    catalog: Catalog,
    rules: list[Rule],
    previous: GitTree | None = None,
    unchanged: set[str] | None = None,
) -> list[tuple[RuleResult, list[Finding]]]:
    workspace = Workspace(root)
    tracked = sorted(GitTree(root).entries.items())
    reports = []
    for rule in rules:
        record = catalog.get(rule.decision)
        issues = []
        matched = []
        if record.effective != "accepted":
            status = "inactive"
            issues.append(
                Finding("warning", "inactive-rule", rule.decision, record.effective, rule.target)
            )
        else:
            link = record.decision.targets.get(rule.target)
            if not link or link.state != "located":
                raise InputError(f"{rule.id}: expected a located target on {rule.decision}")
            location = catalog.targets[rule.target]
            prefix = "" if location == "." else location + "/"
            for path, (mode, _) in tracked:
                if not path.startswith(prefix):
                    continue
                name = path[len(prefix) :]
                if not rule.matches(name):
                    continue
                if mode not in ("100644", "100755") or relative(path) != path:
                    raise InputError(f"{rule.id}: not a regular source: {path}")
                if not workspace.contains(path):
                    continue
                violation = rule.violation(name, workspace.text(path))
                matched.append(name)
                if violation:
                    issues.append(violation)
            status = "violated" if issues else "clean"
            if not matched:
                status = "unmatched"
                issues.append(
                    Finding("error", "unmatched-rule", rule.decision, rule.files, rule.target)
                )
            elif previous and unchanged and rule.id in unchanged:
                prior = {
                    path[len(prefix) :]
                    for path in previous.entries
                    if path.startswith(prefix) and rule.matches(path[len(prefix) :])
                }
                lost = prior.difference(matched)
                if lost:
                    issues.append(
                        Finding(
                            "warning",
                            "scope-reduced",
                            rule.decision,
                            f"{rule.id}: {len(lost)} previously matched files no longer checked",
                            rule.target,
                        )
                    )
        selection = checksum({"files": matched})
        reports.append(
            (
                RuleResult(rule.id, rule.decision, rule.target, status, len(matched), selection),
                issues,
            )
        )
    return reports
