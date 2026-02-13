#!/usr/bin/env python3
"""
Entry point for running backend tests.

Usage:
    cd backend
    source /opt/ros/humble/setup.bash
    python3 -m . tests/

This allows the relative imports in the modules to work correctly.
"""

import subprocess
import sys
import os

if __name__ == '__main__':
    # Run pytest with the tests
    sys.exit(subprocess.run([sys.executable, '-m', 'pytest'] + sys.argv[1:]).returncode)
