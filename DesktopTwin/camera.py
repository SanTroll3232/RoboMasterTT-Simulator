"""Run the reference camera bridge until its desktop parent exits."""

import os
import sys
import threading

from .relay import REFERENCE


def main():
    os.chdir(REFERENCE / "vision")
    sys.path.insert(0, os.getcwd())
    from bridge.app import main as run_bridge

    def wait_for_parent():
        os.read(sys.stdin.fileno(), 1)
        os._exit(0)

    threading.Thread(target=wait_for_parent, daemon=True).start()
    run_bridge()


if __name__ == "__main__":
    main()
