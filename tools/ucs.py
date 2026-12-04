#!/usr/bin/env python3
"""Cabinet Vision UCS kit lookup tool.  Usage: python tools/ucs.py <command> ..."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cvucs.cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(cvucs.cli.main(sys.argv[1:]))
