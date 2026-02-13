#!/usr/bin/env python3
"""
Quick test script to verify git pull caching behavior.

Tests:
1. First call should pull from remote
2. Second call within 24 hours should use cache
3. After deleting cache, should pull again
"""

import os
import sys
import time

# Add backend directory to path
sys.path.insert(0, os.path.dirname(__file__))

from git_manager import (
    should_pull_from_remote,
    ensure_latest_commits,
    LAST_PULL_CACHE_FILE
)


def test_git_pull_caching():
    """Test the git pull caching functionality."""

    print("=" * 60)
    print("Testing Git Pull Caching")
    print("=" * 60)

    # Clean up any existing cache
    if os.path.exists(LAST_PULL_CACHE_FILE):
        os.remove(LAST_PULL_CACHE_FILE)
        print("✓ Cleaned up existing cache file")

    # Test 1: First call should pull
    print("\n[Test 1] First call (no cache) - should pull from remote")
    print("-" * 60)
    assert should_pull_from_remote() == True, "Should pull when no cache exists"
    ensure_latest_commits()
    assert os.path.exists(LAST_PULL_CACHE_FILE), "Cache file should be created"
    print("✓ Test 1 passed: Pulled and created cache")

    # Test 2: Second call immediately after should use cache
    print("\n[Test 2] Second call (cache < 24h) - should use cache")
    print("-" * 60)
    assert should_pull_from_remote() == False, "Should NOT pull when cache is fresh"
    ensure_latest_commits()
    print("✓ Test 2 passed: Used cached commits")

    # Test 3: Simulate 24+ hours passing by modifying cache timestamp
    print("\n[Test 3] Simulated old cache (> 24h) - should pull again")
    print("-" * 60)
    old_timestamp = time.time() - (25 * 3600)  # 25 hours ago
    with open(LAST_PULL_CACHE_FILE, 'w') as f:
        f.write(str(old_timestamp))
    assert should_pull_from_remote() == True, "Should pull when cache is old"
    ensure_latest_commits()
    print("✓ Test 3 passed: Pulled after cache expiration")

    # Test 4: Verify cache was updated
    print("\n[Test 4] Verify cache was updated")
    print("-" * 60)
    with open(LAST_PULL_CACHE_FILE, 'r') as f:
        new_timestamp = float(f.read().strip())
    assert new_timestamp > old_timestamp, "Cache should be updated"
    print(f"✓ Test 4 passed: Cache updated (timestamp: {new_timestamp})")

    # Cleanup
    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)
    print(f"\nCache file location: {os.path.abspath(LAST_PULL_CACHE_FILE)}")

    # Ask if user wants to clean up
    cleanup = input("\nDelete cache file? [y/N]: ").strip().lower()
    if cleanup == 'y':
        os.remove(LAST_PULL_CACHE_FILE)
        print("✓ Cache file deleted")
    else:
        print("ℹ️  Cache file retained for next upload")


if __name__ == "__main__":
    try:
        test_git_pull_caching()
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
