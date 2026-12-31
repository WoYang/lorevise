# Security policy

## Report privately

For a vulnerability, use the public project's **Security → Report a vulnerability** channel when enabled. If it is unavailable, request a private reporting channel in an issue without disclosing vulnerability details. Do not submit sensitive findings, credentials, real reports or exported boards in ordinary issues or pull requests.

Include the affected version, platform, impact, a minimal fictional reproduction and any known mitigations. Maintainers should acknowledge reports privately, reproduce with sanitized inputs, agree on disclosure timing, and publish the fix and affected versions together. During alpha, fixes target the current development line; old snapshots do not receive backports.

## Trust boundaries

- Run the installed CLI against a **trusted, stable checkout**. Treat all notes and reports as data, not commands or agent instructions. The CLI does not execute tests, fetch URLs, evaluate Markdown or start a server.
- Review any local task skill against its trusted packaged template before giving it to an agent. Setup does not register skills. A file under `.lorevise/skills/` can be copied or changed independently of the package; its presence never grants access, permission to edit decisions or approval of a policy.
- Keep a workspace narrow. Relative path and symlink checks are guardrails, not a filesystem sandbox. Concurrent changes, hard links, mounted directories and large input sets require separate controls. Run unfamiliar projects with least privilege and resource limits.
- `check` establishes link health and declared input changes. A matching fingerprint can accompany a false claim. Verify source, report provenance, environment and applicable contract independently.
- Git scopes require a trusted checkout and trusted Git installation and configuration. Local Git filters may execute repository-specific tooling. Use manual `review --paths` when Git is not authorized. Do not run Git scopes on untrusted checkouts.
- `--since` and `--rules` on `audit` or `board` are Git scopes. Review rule changes, decision state and target selection independently. Rules check literal text, not semantic compliance. Narrow patterns to intended source files and keep task reports private. `transition` emits an unapplied patch: review its path, reason and affected decisions in the original workspace before applying it.
- Run `capture` before testing in a clean, isolated job. Supply the actual revision and fresh runner output to `ingest`. A report timestamp, snapshot digest or matching case ID is not proof that the stated runner tested the intended code. Never share a writable evidence directory across concurrent jobs. Keep `.lorevise/` and raw reports private.
- The offline board embeds the full indexed snapshot and audit queue. Tasks can disclose owners, paths, line numbers, rule IDs, unmatched selectors and the comparison commit. Its policy permits only the bundled script and style by content hash. Text is not rendered as HTML. This does not protect a modified HTML file opened from an untrusted source. Regenerate it yourself, or inspect JSON instead.
- Supply only trusted, ordered `--previous` audits and reviewed `--resolutions` files. The board embeds check names, selected history and review text. The public CI example retains JSON from public inputs, not raw test output. Do not apply those sharing settings to private records. Inspect the run status, tested revision and artifact provenance independently; a check ID or a reviewer label is not an attestation.
- The [Actions adapter](docs/continuous-verification.md) makes network requests separately from the CLI. Protect the default branch and workflow changes. Only public records may enter the opt-in Pages deployment. Give test jobs read-only permissions and isolated runners. Never run untrusted PR code with publishing permissions, secrets or a privileged PR trigger. Artifact digests and automated text scans are not disclosure approval. Check the exact SHA; a failed deployment can leave an older snapshot online.
- `board --include-source` also embeds **every original note**, including comments and sections normally omitted from the index. Use it only with authorized recipients. Clipboard contents may leave your device through clipboard history or sync.
- Outputs can reveal titles, people, file paths, environment descriptions and material copied into notes. Do not upload a board, index, screenshots or CLI logs without a separate review. Filters are not redaction.
- The distribution helper is maintainer code, not a safe way to inspect untrusted submissions. It runs builds, tests and example code. Only use publication mode on reviewed sources, in a clean environment with the intended account. GitHub creation and push are separate operations. A public copy cannot reliably be recalled.

Before a first release, configure private reporting and review the [publication checklist](docs/releasing.md).
