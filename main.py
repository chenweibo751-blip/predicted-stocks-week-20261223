"""Sandbox entrypoint (program/v1): copy PREDICTED.json to /output.

Live trading runs outside the sandbox (python/bot.py); the sandbox has no
network and takes no secrets.
"""

import os
import shutil
import sys


def main() -> int:
    bot_dir = os.environ.get("MAKEFUN_BOT_DIR", "/bot")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    src = os.path.join(bot_dir, "PREDICTED.json")
    try:
        shutil.copyfile(src, os.path.join(output_dir, "PREDICTED.json"))
    except OSError as exc:
        print(f"PREDICTED.json could not be copied from {bot_dir}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
