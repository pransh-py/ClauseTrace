"""Lock exactly the inference path and scorer independently from web UI changes."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "benchmark/protocol.lock.json"
FILES = [*sorted((ROOT / "benchmark").glob("*.py")),
         *(ROOT / "clausetrace" / name for name in (
             "__init__.py","answer.py","retrieval.py","engine.py","prepare.py","models.lock.json","graph.py","config.py")),
         ROOT/"requirements.txt",ROOT/"compose.yaml", ROOT/"benchmark/pins.json", Path(__file__).resolve()]


def fingerprint():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in FILES}


if __name__ == "__main__":
    current = fingerprint()
    if sys.argv[1:] == ["--check"]:
        expected = json.loads(LOCK.read_text())
        if expected != current:
            raise SystemExit("Protocol drift: " + str(sorted(set(expected.items()) ^ set(current.items()))))
        print("Matched frozen comparison", hashlib.sha256(LOCK.read_bytes()).hexdigest())
    elif sys.argv[1:] == ["--freeze"] and not LOCK.exists():
        LOCK.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n")
    else:
        raise SystemExit("Use --check. --freeze is allowed once before a new registered experiment.")
