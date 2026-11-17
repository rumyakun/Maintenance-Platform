"""Build and run the local demo using only existing project dependencies."""

from __future__ import annotations

import argparse
import importlib.metadata
import ipaddress
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
RUNTIME = Path.home() / ".cache" / "codex-runtimes" / "codex-primary-runtime" / "dependencies"


def ipv4(value: str) -> str:
    try:
        return str(ipaddress.IPv4Address(value))
    except ipaddress.AddressValueError as exc:
        raise argparse.ArgumentTypeError("Use an IPv4 address, e.g. 127.0.0.1 or 0.0.0.0.") from exc


def port_number(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Port must be an integer.") from exc
    if not 1024 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1024 and 65535.")
    return port


def executable(name: str, fallback: Path) -> Path:
    found = shutil.which(name)
    if found:
        return Path(found)
    if fallback.is_file():
        return fallback
    raise RuntimeError(f"{name} was not found. Ask IT to make the existing Node/pnpm tools available.")


def check_port(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind((host, port))


def build_frontend(*vite_args: str) -> None:
    node = executable("node", RUNTIME / "node" / "bin" / "node.exe")
    pnpm_name = "pnpm.cmd" if os.name == "nt" else "pnpm"
    pnpm = executable(pnpm_name, RUNTIME / "bin" / "fallback" / "pnpm.cmd")
    if not (FRONTEND / "node_modules" / ".bin").is_dir():
        raise RuntimeError("Frontend dependencies are missing. No automatic downloads are performed.")
    environment = os.environ.copy()
    environment["PATH"] = str(node.parent) + os.pathsep + environment.get("PATH", "")
    print("Building the demo UI with existing local dependencies...", flush=True)
    subprocess.run([str(pnpm), "run", "build", *vite_args], cwd=FRONTEND, env=environment, check=True)


def clear_research_environment() -> None:
    for key in ("MAINTENANCE_SYNTHETIC_CATALOG_DB", "MAINTENANCE_EXAONE_SERVER",
                "MAINTENANCE_EXAONE_MODEL", "MAINTENANCE_INTERPRETATION_LEDGER",
                "MAINTENANCE_INTERPRETATION_CALL_LIMIT"):
        os.environ.pop(key, None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=ipv4, default="127.0.0.1",
                        help="127.0.0.1: this PC only; 0.0.0.0: approved network access")
    parser.add_argument("--port", type=port_number, default=8080)
    parser.add_argument("--skip-build", action="store_true", help="Reuse the existing UI build")
    parser.add_argument("--check", action="store_true", help="Check the build/dependencies/port without starting")
    parser.add_argument("--live-llm", action="store_true", help="Use the configured local EXAONE runtime and existing call ledger")
    args = parser.parse_args()
    args.live_llm = args.live_llm or bool(os.environ.get("MAINTENANCE_EXAONE_SERVER"))
    try:
        if sys.version_info[:2] != (3, 12):
            raise RuntimeError("Use backend/.venv Python 3.12 (Start-Demo.cmd selects it automatically).")
        versions = {name: importlib.metadata.version(name) for name in ("fastapi", "uvicorn")}
        check_port(args.host, args.port)
        if not args.skip_build and not args.check:
            build_frontend()
        if args.live_llm:
            os.environ.pop("MAINTENANCE_SYNTHETIC_CATALOG_DB", None)
        else:
            clear_research_environment()
        sys.path.insert(0, str(ROOT / "backend" / "src"))
        from maintenance_platform.demo import create_demo_app
        from maintenance_platform.interpretation.runtime import ExaoneAdapter, adapter_from_environment
        import uvicorn

        adapter = adapter_from_environment() if args.live_llm else None
        if args.live_llm and (not isinstance(adapter, ExaoneAdapter) or not adapter.budget.limit):
            raise RuntimeError("Configure the existing EXAONE runtime and approved call limit, or omit --live-llm.")
        if isinstance(adapter, ExaoneAdapter):
            adapter.verify_assets()
        application = create_demo_app(live_adapter=adapter)
        print(f"Ready: Python {sys.version.split()[0]}, FastAPI {versions['fastapi']}, Uvicorn {versions['uvicorn']}", flush=True)
        if args.check:
            print(f"Checks passed. Bind address: {args.host}:{args.port}. Server was not started.", flush=True)
            return 0
        local_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
        print(f"Open on this PC: http://{local_host}:{args.port}/", flush=True)
        if args.host != "127.0.0.1":
            print("Network mode: use this PC's LAN IP, not 0.0.0.0, in the browser.", flush=True)
            print("Internet access still requires an approved VPN or IT-managed HTTPS gateway.", flush=True)
        mode = "Local EXAONE enabled for report intake." if adapter else "LLM disabled."
        print(f"Synthetic catalog only. {mode} Sessions are lost on restart.", flush=True)
        print("Keep this window open. Press Ctrl+C to stop and discard sessions.", flush=True)
        uvicorn.run(application, host=args.host, port=args.port, workers=1,
                    reload=False, access_log=False, proxy_headers=False,
                    timeout_graceful_shutdown=5)
        return 0
    except (OSError, RuntimeError, ValueError, importlib.metadata.PackageNotFoundError,
            subprocess.CalledProcessError) as exc:
        print(f"Demo could not start: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
