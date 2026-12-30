if [ "$(git rev-parse HEAD)" != "$revision" ]; then
  echo 'Checkout does not match the CI revision.' >&2
  exit 2
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
case "${LOREVISE_WHEEL_URL:-}" in
  *[!a-zA-Z0-9._:/-]*) echo 'Use a plain URL without credentials or query parameters.' >&2; exit 2 ;;
  https://*/lorevise-0.7.14-py3-none-any.whl) ;;
  *) echo 'Set LOREVISE_WHEEL_URL to the trusted HTTPS URL of the 0.7.14 wheel.' >&2; exit 2 ;;
esac
cat > "$work/requirements.txt" <<'REQUIREMENTS'
${LOREVISE_WHEEL_URL} --hash=sha256:8c95c54b658064c0876cc3348b7bc4fe4768a78d3f359857654c0e5c48ebe417
PyYAML==6.0.5 --hash=sha256:16aa9de7f6e3f71936a4bd131b00fe968a35c5964ae7a2af6395c69686860426 --hash=sha256:aabd838ca752102019b47c6306198daae637831f1baa181ffbeb6d4f14ac612d
REQUIREMENTS
python -I -m venv "$work/venv"
python="$work/venv/bin/python"
"$python" -I -m pip --isolated install --disable-pip-version-check --no-cache-dir --quiet \
  --require-hashes --only-binary=:all: -r "$work/requirements.txt"
"$python" -I - "$revision" "$base" <<'PY'
import json
import os
import subprocess
import sys

def run(command, *args):
    result = subprocess.run(
        [sys.executable, "-I", "-m", "lorevise", command, *args, "--json"],
        capture_output=True,
    )
    if result.returncode not in (0, 1) or not result.stdout:
        print(f"{command}: incomplete; rerun locally in the same checkout.")
        sys.exit(2)
    return result.returncode, json.loads(result.stdout)

revision, base = sys.argv[1:]
print(f"Lorevise: {revision}. No project tests executed.")
health, diagnosis = run("doctor", "--strict")
print(f"doctor: decisions={diagnosis['decisions']} findings={len(diagnosis['findings'])}")
options = []
if base:
    _, review = run("review", "--base", base)
    options.extend(["--since", review["base"]])
    print(f"review: base={review['base']} affected={len(review['decisions'])} "
          f"unmapped={len(review['unmapped'])} reductions={len(review['reductions'])}")
else:
    print("review: snapshot only; no change comparison.")
if os.environ.get("LOREVISE_RULES"):
    options.extend(["--rules", os.environ["LOREVISE_RULES"]])
findings, audit = run("audit", "--strict", *options)
tasks = audit["tasks"]
warnings = sum(task["severity"] == "warning" for task in tasks)
errors = sum(task["severity"] == "error" for task in tasks)
print(f"audit: tasks={len(tasks)} warnings={warnings} errors={errors} rules={len(audit['rules'])}")
if health or findings:
    print("Inspect doctor --strict and audit --strict locally with the same base and rules.")
sys.exit(max(health, findings))
PY
