# Lorevise · engineering milestones

**[Product direction · LV-04](docs/decisions/18-positioning.md):** Software teams should be able to preserve design intent, trace decision changes and check implementation evidence without an AI model. Evaluate optional agent assistance separately.

Apply the [five product questions](docs/product-principles.md) before adding a milestone. Identify the decision under review, the sources a future maintainer can inspect and how to measure the benefit over the same records and CI reports without AI.

This is a sequence of acceptance gates, not a public release history. Check [changes](CHANGELOG.md) and the installed version for available commands. A local build is not a tag, publication or measured field result.

| Version | Deliverable | Gate |
| --- | --- | --- |
| 0.1 | Offline catalog and seven views | Rebuild the allowlisted tree, verify digests and preserve the original format-1 fixture. |
| 0.2 | Decision review | A changed byte, an unreported defect and a bound failure have distinct outcomes. Never suppress an accepted constraint during review. |
| 0.3 | Change review | Resolve old and new paths, distinguish direct and indirect effects, surface unmapped paths and separate snapshots. |
| 0.4 | Test evidence | Attribute an actual failure to a named case; reject mismatched runs. Never infer a pass from a file. |
| 0.5 | Behavioral contracts | Explain per-target gaps and mixed case outcomes for one behavior. |
| 0.6 | Agent workflow | Compare an independent assessment with scoped history and test results; no automatic decisions. |
| 0.7 | Adoption | Initialize a second workspace, write opt-in proposals, diagnose gaps, and remove the tool without losing records. |
| 0.7.1 | Focused change review | Expand required checks first, retain deferred matches and allow a complete handoff on request. |
| 0.7.2 | Decision reader | Separate intent, rationale, implementation, relationships and evolution. Keep unindexed source opt-in. |
| 0.7.3 | Explicit citations | Preview one or more selected records without including the catalog or treating history as a constraint. |
| 0.7.4 | Proposal drafts | Round-trip new, reassessment and replacement drafts through the parser without changing effective decisions. |
| 0.7.5 | Decision lifecycle | Follow a record across all seven views; distinguish a review request from an effective replacement and keep adoption manual. |
| 0.7.6 | Existing ADR archives | Inspect before configuration, match explicit vocabularies and attach stable implementation links without rewriting original decisions or inferring approval. |
| 0.7.7–0.7.9 | Self-verification | Bind accepted technical decisions to behaviors, compare obligations across changes and retain independent CI outcomes. |
| 0.7.10–0.7.12 | Review and retest | Distinguish a missing check, review note, expired exception, recovery and recurrence across selected runs. |
| 0.7.13 | Integrated acceptance | Exercise the [failure scenarios](docs/verification.md) without an assistant. Keep the seven views. Require human review of the proposed policy and CI before adoption. |
| 0.7.14 | Continuous verification | [Rehearse trusted pushes](docs/continuous-verification.md), including failures, recovery, recurrence, missing history, PR isolation and stale deployment prevention. Local fixtures are not hosted acceptance. |
| 0.7.15–0.7.16 | Guided project setup | [Preview and confirm setup](docs/releases/v0.7.16.md), leave existing ADRs untouched, and draft CI checks without activating them. Preserve non-interactive workflows. |
| 0.7.17 | Replayable onboarding | [Revisit choices](docs/decisions/27-replayable-setup.md) in an existing checkout. Explain skipped prompts to agents and keep blocked plans read-only. |
| 0.7.18 | [Optional task review](docs/decisions/28-task-review.md) | Preview on-demand or experimental proactive skills. Preserve independent assessment, human confirmation and manual pre-commit checks. No agent activation at setup. |
| 0.8 | Field validation | [Compare Lorevise with plain ADRs](evaluation/README.md) without AI on authorized, independently graded tasks. Include upkeep and stop for new harmful misses. The optional [timing experiment](docs/decisions/23-review-timing.md) cannot satisfy this gate or change defaults. |
| 0.9 | Release candidate | Test upgrades, backward compatibility, rollback, large inputs, packaging, supported platforms and distribution privacy. |
| 1.0 | Stable interfaces | Require reproducible net benefit without lower quality in independent workspaces, documented support and migrations, and independent release review. |

## Development rules

Keep commands read-only unless explicitly generating an artifact or draft. Inspect code, current contracts and counterexamples before consulting history. Preserve Markdown even if the tool is removed. Test results are claims about identified inputs, not proof of correctness. No model, network service or framework is required. Use fictional data in public fixtures. Never copy field notes into a release.

Keep format 1 readable and preserve the default query and exit codes. Treat additive fields as optional for consumers; never reinterpret a previous fingerprint as covering new inputs. Document incompatible changes, introduce a new format before requiring them, and retain a clean source archive for rollback. Follow the [contribution checks](CONTRIBUTING.md) and [publication checklist](docs/releasing.md). New decision policy needs a linked record and human approval. Public release is separate from development.
