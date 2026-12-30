# Contributing to Lorevise

Start with a review question. A useful report includes a small fictional workspace, the command you ran, what you observed and what you expected. For security concerns use [private reporting](SECURITY.md). Participation follows our [code of conduct](CODE_OF_CONDUCT.md).

For a feature proposal, use the [product principles](docs/product-principles.md) to describe one review task before and after the change. Show how a new maintainer could check the claim without a model or the original conversation. Include the cost of keeping the records and evidence current.

## Development

Use Python 3.11+, Git for isolated fixture repositories, a recent Node.js with `node --test --test-reporter=junit`, and a virtual environment. No JavaScript package installation is required. From the source root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy src
lorevise check --strict
```

For a UI change, also install `python -m pip install -e ".[browser]"`, run `python -m playwright install chromium`, then `python tools/browser_smoke.py`. Use `--executable PATH` to select an existing Chromium. Use `--screenshot` only when deliberately updating `docs/board.png`; inspect the resulting image before submission. Test keyboard use, both interface languages, long labels and resizing between split windows and wide desktop displays.

Run `python tools/release.py` for the local distribution checks. It exercises the allowlisted copy rather than the original directory. This executes tests and example programs: use an isolated environment without credentials when reviewing unfamiliar changes. No publication rights are required.

## Pull request checklist

- Keep changes focused. Discuss new public formats, automation defaults and dependencies before implementation.
- Add a failing example first for regressions. Cover both useful results and misleading inputs. Keep fixtures original, fictional and small. Do not submit logs, exported boards or local machine identifiers.
- Use type annotations in the core. Keep project-specific adapters out of the model and UI. Preserve deterministic ordering and read-only queries. Do not add automatic model calls, telemetry or remote browser assets.
- Update [the reference](docs/reference.md), both introductions and [the changelog](CHANGELOG.md) for user-facing changes. If a design choice changes, add a decision and link its predecessor. Explain compatibility and migration for schema changes.
- Add intended public files explicitly to `public-files.txt`, in ascending path order. Review the diff and the source ZIP. Only contribute material you are entitled to distribute under [MIT](LICENSE).
- State what you verified and what remains untested. A maintainer should review any changes to publishing, security boundaries or evidence semantics before merge. Never run the publication option as part of a pull request.

The [architecture guide](docs/architecture.md) maps the code and the [pilot protocol](evaluation/README.md) describes how to evaluate workflow claims.
