"""Run BD-ALPR as a desktop application with python -m bdalpr.desktop."""

import multiprocessing

from bdalpr.desktop.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
