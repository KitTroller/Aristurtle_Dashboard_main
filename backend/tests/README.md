# ROS2 Rosbag Manager - Test Suite

Comprehensive test suite covering all features implemented across TODO-GIT-INTEGRATION, TODO-BULK-UPLOAD-DOWNLOAD, and TODO-REORGANIZATION.

## Quick Start

### Install Test Dependencies

```bash
cd /home/iason/workbench/serverRosbag/backend
pip install -r tests/requirements-test.txt
```

### Run All Tests

```bash
pytest tests/ -v
```

### Run Specific Test Files

```bash
# Unit tests (fast)
pytest tests/test_utils.py -v

# Integration tests (slower)
pytest tests/test_duplicate_detection.py -v
pytest tests/test_hierarchical_storage.py -v
```

### Run Tests by Marker

```bash
# Only unit tests
pytest tests/ -m unit -v

# Only integration tests
pytest tests/ -m integration -v

# Skip slow tests
pytest tests/ -m "not slow" -v
```

## Test Coverage

### Current Test Files

✅ **test_utils.py** - Utils module tests (70+ tests)
- Car determination from date
- Academic year calculation
- Mission type normalization
- String similarity
- Metadata extraction

✅ **test_duplicate_detection.py** - Duplicate rejection tests (10+ tests)
- Database-level duplicate detection
- API-level duplicate rejection
- Bulk upload duplicate handling
- Edge cases

✅ **test_hierarchical_storage.py** - Directory organization tests (15+ tests)
- Year/Car/Mission hierarchy
- Mission normalization in paths
- No ID prefix verification
- Car transition boundaries
- Academic year transitions

### Planned Test Files (from TEST-PLAN.md)

⬜ **test_git_manager.py** - Git operations
⬜ **test_database.py** - Database CRUD operations
⬜ **test_models.py** - Pydantic models
⬜ **test_rosbag_parsing.py** - Rosbag name parsing
⬜ **test_upload_single.py** - Single directory upload
⬜ **test_upload_bulk.py** - Bulk ZIP upload
⬜ **test_mission_normalization.py** - Mission normalization in upload
⬜ **test_download.py** - Download as ZIP
⬜ **test_delete.py** - Delete operations
⬜ **test_migration.py** - Migration script
⬜ **test_api_endpoints.py** - Full API integration

## Test Structure

```
tests/
├── __init__.py
├── README.md (this file)
├── TEST-PLAN.md (comprehensive test plan)
├── requirements-test.txt (test dependencies)
├── conftest.py (pytest fixtures)
├── fixtures/ (test data - to be created)
│   ├── sample_rosbags/
│   └── test_bulk.zip
├── test_utils.py ✅
├── test_duplicate_detection.py ✅
├── test_hierarchical_storage.py ✅
└── [more test files to be added]
```

## Key Fixtures (from conftest.py)

### Database & Storage
- `clean_database` - Fresh test database for each test
- `clean_storage` - Clean storage directory

### Sample Rosbags
- `sample_rosbag_dir` - Valid autoX rosbag (2025-07-19)
- `acc_rosbag_dir` - Valid rosbag with 'acc' mission
- `trackd_rosbag_dir` - Valid rosbag with 'trackD' mission
- `invalid_rosbag_no_metadata` - Invalid (missing metadata.yaml)
- `invalid_rosbag_no_db3` - Invalid (missing .db3)
- `unparseable_rosbag_dir` - Unparseable name format

### ZIP Files
- `bulk_zip_file` - ZIP with multiple valid rosbags
- `nested_zip_file` - ZIP with nested directory structure
- `empty_zip_file` - ZIP with no rosbags

### API Testing
- `client` - FastAPI test client
- `client_with_clean_db` - Client with clean database & storage

## Running Tests with Coverage

```bash
# Run with coverage report
pytest tests/ --cov=. --cov-report=html --cov-report=term

# View HTML report
firefox htmlcov/index.html  # or your browser
```

## Writing New Tests

### Test File Template

```python
"""
Brief description of what this module tests.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Your imports here

class TestFeatureName:
    """Test feature description."""

    def test_basic_functionality(self):
        """Test basic case."""
        # Arrange
        ...

        # Act
        result = function_to_test()

        # Assert
        assert result == expected_value

    @pytest.mark.asyncio
    async def test_async_functionality(self, clean_database):
        """Test async case with database."""
        # Use fixtures
        ...

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
```

### Best Practices

1. **Descriptive test names** - Test names should describe what they test
2. **AAA pattern** - Arrange, Act, Assert
3. **One assertion per test** - Keep tests focused
4. **Use fixtures** - Don't repeat setup code
5. **Mark tests appropriately** - Use `@pytest.mark.unit` or `@pytest.mark.integration`
6. **Clean up** - Close files, remove temp data
7. **Async tests** - Use `@pytest.mark.asyncio` decorator

## Troubleshooting

### Import Errors

If you get import errors, make sure you're in the backend directory:

```bash
cd /home/iason/workbench/serverRosbag/backend
pytest tests/
```

### Database Locked Errors

If you get "database is locked" errors, ensure tests are using the `clean_database` fixture.

### Async Errors

Make sure to use `@pytest.mark.asyncio` for async tests and install `pytest-asyncio`.

## CI/CD Integration

To integrate with CI/CD pipelines:

```yaml
# Example .github/workflows/test.yml
- name: Run tests
  run: |
    cd backend
    pip install -r requirements.txt
    pip install -r tests/requirements-test.txt
    pytest tests/ -v --cov=. --cov-report=xml

- name: Upload coverage
  uses: codecov/codecov-action@v3
  with:
    files: ./coverage.xml
```

## Test Progress

- ✅ Phase 1-5: Implementation complete
- ✅ Test infrastructure: conftest.py, fixtures
- ✅ Core tests: utils, duplicate detection, hierarchical storage
- ⬜ Phase 7: Complete remaining test files (from TEST-PLAN.md)

## Next Steps

1. Review existing tests: `pytest tests/test_utils.py -v`
2. Run all current tests: `pytest tests/ -v`
3. Implement remaining test files from TEST-PLAN.md
4. Achieve >85% code coverage
5. Add integration with CI/CD

---

**Last Updated:** 2026-01-06
**Status:** Test infrastructure ready, core tests implemented
