"""Download fixed public assets only; never accepts inference text or credentials."""
import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

GIB = 1024 ** 3
MANIFEST = Path(__file__).with_name("assets.json")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--asset-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.asset_dir.resolve()
    allowed = Path("C:/Users/Public/Documents/ESTsoft/CreatorTemp").resolve()
    if root == allowed or allowed not in root.parents:
        raise ValueError("Use a dedicated subdirectory of the writable temporary root")
    root.mkdir(parents=True, exist_ok=True)
    assets = json.loads(MANIFEST.read_text(encoding="utf-8"))["assets"]
    if sum(asset["bytes"] for asset in assets) > 6 * GIB:
        raise ValueError("Download budget exceeded")
    if shutil.disk_usage(root).free < 12 * GIB:
        raise ValueError("Insufficient disk space")
    for asset in assets:
        path = root / asset["filename"]
        if not path.exists():
            partial = path.with_suffix(path.suffix + ".partial")
            print("Downloading " + asset["filename"], flush=True)
            subprocess.run([
                "curl.exe", "--fail", "--location", "--silent", "--show-error",
                "--connect-timeout", "30", "--max-time", "1200",
                "--output", str(partial), asset["url"],
            ], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            if partial.stat().st_size != asset["bytes"] or digest(partial) != asset["sha256"]:
                raise ValueError("Asset verification failed: " + asset["filename"])
            partial.replace(path)
        if path.stat().st_size != asset["bytes"] or digest(path) != asset["sha256"]:
            raise ValueError("Existing asset verification failed: " + asset["filename"])
        print("Verified " + asset["filename"], flush=True)
    runtime = root / "runtime"
    runtime.mkdir(exist_ok=True)
    extracted_bytes = 0
    for asset in assets:
        if asset["kind"] != "runtime":
            continue
        with zipfile.ZipFile(root / asset["filename"]) as archive:
            for info in archive.infolist():
                target = (runtime / info.filename).resolve()
                if runtime not in target.parents and target != runtime:
                    raise ValueError("Invalid archive path")
                extracted_bytes += info.file_size
            if sum(a["bytes"] for a in assets) + extracted_bytes > 8 * GIB:
                raise ValueError("Asset storage budget exceeded")
            archive.extractall(runtime)
    servers = list(runtime.rglob("llama-server.exe"))
    if len(servers) != 1:
        raise ValueError("Expected one runtime executable")
    print(json.dumps({"server": str(servers[0]), "download_bytes": sum(a["bytes"] for a in assets),
                      "storage_bytes": sum(a["bytes"] for a in assets) + extracted_bytes}), flush=True)


if __name__ == "__main__":
    main()
