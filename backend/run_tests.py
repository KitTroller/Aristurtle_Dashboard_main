#!/usr/bin/env python3
"""
Test runner that correctly sets up imports for the backend.

Usage:
    python3 run_tests.py                    # Run all tests
    python3 run_tests.py -v                 # Verbose output
    python3 run_tests.py tests/test_*.py    # Run specific test files
    python3 run_tests.py --list             # List all tests
"""

import os
import sys
import subprocess
import argparse

# Get the backend directory
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BACKEND_DIR, 'src')

def run_tests(test_pattern=None, verbose=False, collect_only=False):
    """Run tests with correct Python path."""

    # Build environment with correct PYTHONPATH
    env = os.environ.copy()

    # Prepend src to PYTHONPATH (keep existing path for site-packages)
    existing_pythonpath = env.get('PYTHONPATH', '')
    if existing_pythonpath:
        env['PYTHONPATH'] = f"{SRC_DIR}:{existing_pythonpath}"
    else:
        env['PYTHONPATH'] = SRC_DIR

    # Build pytest command
    cmd = [sys.executable, '-m', 'pytest']

    if collect_only:
        cmd.append('--collect-only')
    elif verbose:
        cmd.extend(['-v', '--tb=short', '-x'])
    else:
        cmd.extend(['-v', '--tb=short'])

    # Add test file pattern or directory
    if test_pattern:
        cmd.append(test_pattern)
    else:
        cmd.append('tests/')

    print(f"Running: {' '.join(cmd)}")
    print(f"PYTHONPATH: {env['PYTHONPATH']}")
    print("-" * 80)

    # Run pytest from backend directory
    result = subprocess.run(cmd, cwd=BACKEND_DIR, env=env)
    return result.returncode

def list_all_tests():
    """List all available tests."""
    print("=" * 80)
    print("Available Backend Tests")
    print("=" * 80)

    test_dir = os.path.join(BACKEND_DIR, 'tests')

    for filename in sorted(os.listdir(test_dir)):
        if filename.startswith('test_') and filename.endswith('.py'):
            test_name = filename[:-3]  # Remove .py
            print(f"\n{test_name}:")
            run_tests(os.path.join('tests', filename), collect_only=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run backend tests')
    parser.add_argument('--list', action='store_true', help='List all available tests')
    parser.add_argument('--collect', action='store_true', help='Collect tests only (dry run)')
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')
    parser.add_argument('test', nargs='?', help='Specific test file or pattern (e.g., tests/test_database.py)')

    args = parser.parse_args()

    if args.list:
        list_all_tests()
    else:
        sys.exit(run_tests(args.test, args.verbose, args.collect))
