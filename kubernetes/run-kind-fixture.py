import sys
import argparse
import json
import subprocess
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd() / "scripts"))

import test_qdrant_failover as runner

parser = argparse.ArgumentParser()
parser.add_argument("--phase", required=True,
    choices=["setup", "seed-existing", "baseline",
             "degraded", "recovered"])
parser.add_argument("--evidence-dir", required=True, type=Path)
args = parser.parse_args()

context = subprocess.check_output(
    ["kubectl", "config", "current-context"], text=True
).strip()

if context != "kind-vcd2105":
    raise SystemExit("STOP: wrong Kubernetes context")

evidence = args.evidence_dir.resolve()
evidence.mkdir(parents=True, exist_ok=False)
counter = 0

def request(base, path, *, method="GET", body=None, timeout=8):
    global counter
    counter += 1

    shell = r'''
set -eu
method="$1"
url="$2"
duration="$3"

if [ "$4" = "1" ]; then
    payload="$(cat)"
    set -- --data-binary "$payload"
else
    set --
fi

printf 'header = "api-key: %s"\n' \
    "$(cat /lab/auth/api-key)" |
curl --config - --noproxy "*" --fail-with-body -sS \
    --connect-timeout 5 --max-time "$duration" \
    --cacert /lab/ca/ca.crt \
    -H "Content-Type: application/json" \
    -X "$method" "$@" "$url"
'''

    result = subprocess.run(
        ["kubectl", "-n", "qdrant", "exec", "-i",
         "vcd2105-netprobe", "--", "sh", "-c", shell,
         "sh", method, base + path, str(timeout),
         "1" if body is not None else "0"],
        input=json.dumps(body) if body is not None else "",
        text=True,
        capture_output=True,
        timeout=timeout + 20
    )

    (evidence / f"response-{counter:04d}.json").write_text(
        json.dumps({
            "method": method,
            "url": base + path,
            "exit_code": result.returncode,
            "response": result.stdout,
            "error": result.stderr
        }, indent=2)
    )

    if result.returncode:
        raise OSError(result.stderr)

    return result.stdout if path == "/readyz" \
        else json.loads(result.stdout)

runner.request = request

sys.argv = [
    "runner",
    "--phase", args.phase,
    "--failed-endpoint",
    "https://qdrant-2.qdrant-headless:6333",
    "--collection", "vcd2105_k8s_v1",
    "--endpoints", ",".join(
        f"https://qdrant-{i}.qdrant-headless:6333"
        for i in range(3)
    ),
    "--timeout", "90"
]

sys.exit(runner.main())
