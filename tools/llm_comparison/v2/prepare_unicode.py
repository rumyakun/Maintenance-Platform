"""Fetch only public, fixed Unicode rules. No model or user data is transmitted."""
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parent / "unicode"
SOURCES = {
    "emoji-data.txt": "https://www.unicode.org/Public/17.0.0/ucd/emoji/emoji-data.txt",
    "emoji-sequences.txt": "https://www.unicode.org/Public/17.0.0/emoji/emoji-sequences.txt",
    "emoji-zwj-sequences.txt": "https://www.unicode.org/Public/17.0.0/emoji/emoji-zwj-sequences.txt",
    "LICENSE.txt": "https://www.unicode.org/license.txt",
}

def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    manifest = {"version": "unicode-emoji-17.0", "files": {}}
    for name, url in SOURCES.items():
        path = ROOT / name
        if not path.exists():
            with opener.open(url, timeout=30) as response:
                data = response.read(2000001)
            if not data or len(data) > 2000000:
                raise ValueError("public_specification_size")
            if name != "LICENSE.txt" and b"17.0" not in data[:2000]:
                raise ValueError("public_specification_version")
            path.write_bytes(data)
        data = path.read_bytes()
        manifest["files"][name] = {"url": url, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"version": manifest["version"], "public_files": len(manifest["files"])}))

if __name__ == "__main__":
    main()
