"""Build and run the presentation demo on this PC."""

import argparse
import os
import subprocess
import sys

from serve import ROOT, build_frontend, check_port, clear_research_environment, port_number


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=port_number, default=8082)
    parser.add_argument("--skip-build", action="store_true", help="Reuse the presentation UI build")
    parser.add_argument("--check", action="store_true", help="Check the existing build and port without starting")
    parser.add_argument("--live-llm", action="store_true", help="Use the configured local EXAONE runtime and existing call ledger")
    args = parser.parse_args()
    args.live_llm = args.live_llm or bool(os.environ.get("MAINTENANCE_EXAONE_SERVER"))
    host = "127.0.0.1"
    try:
        if sys.version_info[:2] != (3, 12):
            raise RuntimeError("Use backend/.venv Python 3.12 (Start-Presentation-Demo.cmd selects it automatically).")
        check_port(host, args.port)
        if args.live_llm:
            os.environ.pop("MAINTENANCE_SYNTHETIC_CATALOG_DB", None)
        else:
            clear_research_environment()
        sys.path.insert(0, str(ROOT / "backend" / "src"))
        import uvicorn
        from maintenance_platform.interpretation.runtime import ExaoneAdapter, adapter_from_environment
        from maintenance_platform.presentation_demo import create_presentation_app

        adapter = adapter_from_environment() if args.live_llm else None
        if args.live_llm and (not isinstance(adapter, ExaoneAdapter) or not adapter.budget.limit):
            raise RuntimeError("Configure the existing EXAONE runtime and approved call limit, or start in simulated mode.")
        if isinstance(adapter, ExaoneAdapter):
            adapter.verify_assets()
        if not args.skip_build and not args.check:
            build_frontend("--config", "vite.presentation.config.ts")
        application = create_presentation_app(live_adapter=adapter)
        mode = "local EXAONE with the configured call ledger" if adapter else "simulated inference"
        if args.check:
            print(f"Presentation checks passed at {host}:{args.port} ({mode}). Server was not started.", flush=True)
            return 0
        print(f"Presentation demo: http://{host}:{args.port}/ ({mode}). Press Ctrl+C to stop.", flush=True)
        uvicorn.run(application, host=host, port=args.port, workers=1,
                    access_log=False, proxy_headers=False, timeout_graceful_shutdown=5)
        return 0
    except (OSError, ImportError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Presentation demo could not start: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
