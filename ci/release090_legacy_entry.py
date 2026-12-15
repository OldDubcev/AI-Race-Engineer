"""Signed ARE 0.9 entrypoint for published Launcher 1.8.1 compatibility.

The existing signed 0.8.4 update worker verifies that installed versions
contain an entry named race.py. This tiny alias delegates into the NEW 0.9
application, not the old 0.8.4 Race Control. It only exists in the separately
signed 0.9 release bundle; 0.8.4 source bytes remain unchanged.
"""
from production_bootstrap_090 import main

if __name__ == "__main__":
    raise SystemExit(main())
