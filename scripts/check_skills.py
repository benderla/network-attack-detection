import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs/agents/pocock-skill-hashes.json"


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expected = manifest["files"]
    actual = {
        str(path.relative_to(ROOT))
        for path in (ROOT / ".agents/skills").rglob("*.md")
    }
    errors = [f"Unexpected skill file: {path}" for path in sorted(actual - expected.keys())]
    for name, digest in expected.items():
        path = ROOT / name
        if not path.is_file():
            errors.append(f"Missing skill file: {name}")
            continue
        data = path.read_bytes()
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        if hashlib.sha1(blob).hexdigest() != digest:
            errors.append(f"Skill file differs from pinned upstream: {name}")
    source = (ROOT / "docs/agents/pocock-source.md").read_text(encoding="utf-8")
    if manifest["revision"] not in source:
        errors.append("Skill source revision does not match the manifest")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified {len(expected)} pinned skill files")


if __name__ == "__main__":
    main()
