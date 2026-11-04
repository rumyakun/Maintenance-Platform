"""Read-only hash verification of a preparation snapshot; never opens its gates."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "docs/report-workflow/evaluation-v1/preparation-r2/manifest.json"


def verify(path=DEFAULT):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    changed = []
    for relative, expected in manifest["hashes"].items():
        file = (ROOT / relative).resolve()
        if not file.is_relative_to(ROOT.resolve()) or not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            changed.append(relative)
    metadata_valid = manifest.get("version") == "report-evaluation-v1-frozen-preparation" and manifest.get("actual_evaluation_gate_open") is False and manifest.get("human_review") == "pending" and manifest.get("approved_calls") == 0
    return {"files_checked": len(manifest["hashes"]), "changed_or_missing": changed, "preparation_metadata_valid": metadata_valid,
        "hashes_match": not changed, "actual_evaluation_gate_open": manifest["actual_evaluation_gate_open"],
        "human_review": manifest["human_review"], "approved_calls": manifest["approved_calls"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT)
    args = parser.parse_args()
    result = verify(args.manifest)
    print(json.dumps(result, ensure_ascii=True))
    if not result["hashes_match"] or not result["preparation_metadata_valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
