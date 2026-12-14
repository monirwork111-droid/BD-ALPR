"""Run BD-ALPR as a desktop application with python -m bdalpr.desktop."""

import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from bdalpr.desktop.app import main

    raise SystemExit(main())
