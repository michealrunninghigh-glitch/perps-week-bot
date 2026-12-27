"""Sandbox entrypoint for predicted-perps-week-01: copy PREDICTED.json to /output.

Live trading runs externally via python/main.py; this sandbox has no network.
"""
import os, shutil, sys
from pathlib import Path

def main() -> int:
    bot = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    out = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(bot / "PREDICTED.json", out / "PREDICTED.json")
    except OSError as exc:
        print(f"copy failed: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
