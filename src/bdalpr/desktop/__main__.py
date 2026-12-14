"""Run BD-ALPR as a desktop application with python -m bdalpr.desktop."""

import multiprocessing

multiprocessing.freeze_support()

from bdalpr.desktop.app import main

raise SystemExit(main())
