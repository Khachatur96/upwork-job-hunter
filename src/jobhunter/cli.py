"""Command line: `jobhunter index-profile`, `jobhunter scan`, `jobhunter serve`."""

import argparse
import logging
from dataclasses import asdict

from jobhunter.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(prog="jobhunter")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index-profile", help="Embed ./profile/*.md into ChromaDB")
    sub.add_parser("scan", help="Run one scan (use cron / EventBridge to schedule)")
    serve = sub.add_parser("serve", help="Run the API")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = get_settings()

    if args.cmd == "serve":
        import uvicorn
        uvicorn.run("jobhunter.api:api", port=args.port)
        return

    from jobhunter.wiring import build_app

    app = build_app(settings)
    if args.cmd == "index-profile":
        n = app.store.index_directory(settings.profile_dir)
        print(f"Indexed {n} chunks from {settings.profile_dir}")
    elif args.cmd == "scan":
        from jobhunter.pipeline import run_scan

        try:
            result = run_scan(app.source, app.session_factory, settings, app.store, app.judge, app.notifier)
        except TypeError as e:
            if "authentication" not in str(e):
                raise
            raise SystemExit(
                "No Claude credentials found. Set ANTHROPIC_API_KEY=sk-ant-... in .env "
                "(get a key at console.anthropic.com), or run `ant auth login`."
            )
        print(asdict(result))


if __name__ == "__main__":
    main()
