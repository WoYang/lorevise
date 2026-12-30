# Source release checklist

[Home](../README.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md)

The normal command **only builds locally**. The opt-in command creates a **new public GitHub repository**. It does not push an existing checkout, publish a package to a registry, create a tag, post a release or upload local artifacts. Do not use it to update an existing repository.

## Updating an existing repository

1. In a pull request, align the package version, both README introductions, quick start and changelog. Add `docs/releases/vVERSION.md` to `public-files.txt`. Distinguish development milestones from releases. Check that the proposed tag and release do not already exist.
2. Follow the local build and content review below. Verify the installed wheel's `lorevise --version` outside the checkout. Review the tested SHA, matrix, decision report, coverage reductions and offline preview in CI. Do not publish a pull request build.
3. After merge, review the actual default-branch run and its comparison source. For incomplete history investigate the exact predecessor and rerun the full workflow if necessary. If Pages is enabled, check the live board's SHA and audit against the run; a notice or a stale page is not a verified deployment. See [continuous verification](continuous-verification.md).
4. Rebuild from a clean checkout of the reviewed SHA. Inspect the artifacts and verify `SHA256SUMS`. Obtain explicit approval before creating and pushing the stable `vX.Y.Z` tag at that SHA. The three numeric parts must match `pyproject.toml`. If the candidate changes, review it again. Tag creation starts verification; it is not approval to publish.
5. Before posting a release, verify the **Checks** run for that new tag tested the intended SHA and the `release` job **passed**. Linux, Windows, review and build must pass before macOS starts. A missing, queued, skipped, cancelled or incomplete result is not approval. For unavailable capacity rerun the original tag run, not **Run workflow**. Branches, PRs, manual dispatches and prerelease tags do not test macOS. Never move an existing tag. CI neither publishes nor prevents an out-of-band manual publication. Registry publication is separate. Never use the bootstrap command for an update.

Inspect the `macos` job and its **Check macOS compatibility** step. `macos-15-intel` covers x86_64 only. A rerun uses the workflow at the original tag; changing the runner requires a newly reviewed revision, package version and tag.

## First publication and local checks

### 1. Establish a trusted environment

Use a clean machine or isolated environment with Python 3.11+, Git for temporary test repositories and Node.js supporting `node --test`. Install the development extras in a fresh virtual environment. An authenticated GitHub CLI (`gh`) is needed only for first publication. Do not hand a publishing credential to an untrusted build or a pull request.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,browser]"
python -m playwright install chromium
python tools/browser_smoke.py
python tools/release.py
```

The release helper accepts only sorted, unique paths from [public-files.txt](../public-files.txt). It rejects symlinks, unexpected hidden paths, malformed or oversized files and common patterns for credentials, email addresses and local home directories. It normalizes text to LF, fixes ZIP metadata and assembles a new directory. The browser check is separate from the release command.

The local gate runs lint, formatting, types, coverage and tests, both example runtimes, a JavaScript syntax check, builds and a wheel smoke check. It prints a digest after verifying that the staged sources did not change. No Git repository is needed for this step.

| Artifact under `dist/` | Use |
| --- | --- |
| `lorevise-public.zip` | Full reviewed source tree including docs, tests and workflows. **This** digest controls first publication. |
| `lorevise-*.whl` | Python installation package and built-in UI assets. |
| `lorevise-*.tar.gz` | Python source distribution, not the complete contributor tree. |
| `SHA256SUMS` | Digests for this build. Verify with `shasum -a 256 -c SHA256SUMS` from `dist/`, or a compatible checksum tool. |

Existing unrelated files in `dist/` are not release inputs. Never upload the directory wholesale. The source ZIP is deterministic for identical normalized inputs. Python artifacts can depend on build tool versions. Checksums are not signatures.

For a private vocabulary check, add `--deny-file PATH` to **both** local build and publication commands. Supply a UTF-8 file outside the project with one forbidden literal substring per line. The helper scans public filenames and text case-insensitively and stops without printing a matching term. It does not copy the list. The PNG gate rejects unexpected metadata chunks; you still need to inspect the pixels. Do not put the private list or its contents in the repository, CI configuration or shell command arguments.

### 2. Review before authorizing

- Confirm rights to all text, code, examples, artwork and dependencies. Confirm the proposed MIT license, project name, distribution name, version and GitHub namespace. A local package name is not a registry reservation.
- Review every path **and content** in the ZIP, including hidden files, workflows, examples, history described in prose, PNG pixels and metadata. Check for private terms, identifying details, external endpoints and tokens with your own private checklist. Keep the checklist outside the source tree. The helper cannot recognize every sensitive string.
- Extract the ZIP in a new directory. Follow both README quick starts, exercise a stale-report case and inspect the offline board. Test a second local build; the ZIP digest should match. Inspect Python packages separately before redistributing them.
- Inspect the owner and active account with `gh auth status --hostname github.com` and `gh api user --jq .login`. Use a dedicated public identity if needed. The repository owner, commit time and account activity can identify the publisher. This is **not anonymous** publishing. Check permission to create the repository and push workflows. Check the intended repository does not exist.
- Record the inspected **ZIP** SHA-256 outside the tree. Never pipe a newly computed digest straight into publication. If any file changes, rebuild and review again.

### 3. Explicit one-command bootstrap

Replace the owner and digest only when ready for public disclosure. This command is for first publication only, not for updating a release or deploying a board:

```sh
python tools/release.py --publish OWNER/lorevise --approve REVIEWED_ZIP_SHA256
```

Both options are required together. The helper rebuilds and compares the source digest, repeats the local gates, and writes only the reviewed bytes into a fresh temporary directory. It stages named files, checks the staged paths, and commits to `main`. The initial author and committer are `Lorevise contributors` with an empty email and UTC timestamps. No existing Git history, remotes or global Git identity are imported. The GitHub account authenticates the creation of the **public** repository and the HTTPS push without force. This does not change the identity used for later commits.

Creation and push are not atomic. If creation fails, the helper will not push. If push fails after creation, an empty public repository may remain. Stop, inspect ownership and remote contents, and resolve the cause manually. Do not retry against an existing repository or use force. A policy requiring signed commits or a different default branch may require a separate reviewed release procedure.

### 4. Verify the public result

1. Verify repository visibility, account attribution, default branch, first commit and the exact tree from a fresh checkout. Rebuild the reviewed ZIP and compare its digest.
2. Enable private vulnerability reporting, repository security alerts and branch protections as appropriate. Ensure the security reporting channel works before announcing the project.
3. Confirm all configured CI jobs pass, including the browser smoke test. Assign independent reviewers for workflow and release changes.
4. For later changes use ordinary reviewed pull requests in the public repository. Tagging, release notes, signing, package registry publication and credential rotation are separate maintainer decisions.
