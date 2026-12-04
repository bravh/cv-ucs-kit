#!/usr/bin/env python3
"""Cabinet Vision UCS kit live tool (optional).  Usage: python tools/live.py <command> ...

Reads the scripts and the job tree of the Cabinet Vision system on this machine, and makes
safe copies of scripts to edit. The lookup tool (tools/ucs.py) works without it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cvlive.cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(cvlive.cli.main(sys.argv[1:]))
