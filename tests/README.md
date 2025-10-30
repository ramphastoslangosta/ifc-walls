# IFC Walls Test Suite

This directory contains a comprehensive test suite for the IFC Walls project, providing thorough coverage of all components including unit tests, integration tests, CLI tests, and performance benchmarks.

## Overview

The test suite is organized into several categories:

- **Unit Tests** (`tests/unit/`) - Test individual functions and classes
- **Integration Tests** (`tests/integration/`) - Test web application endpoints and workflows  
- **CLI Tests** (`tests/cli/`) - Test command-line interface functionality
- **Performance Tests** (`tests/performance/`) - Benchmark performance and memory usage
- **Test Fixtures** (`tests/fixtures/`) - Sample data and mock IFC files

## Quick Start

### Install Test Dependencies

```bash
pip install -r requirements-test.txt
```

### Run All Tests

```bash
# Using the test runner script
python run_tests.py

# Or using pytest directly
pytest
```

### Run Specific Test Categories

```bash
# Unit tests only
python run_tests.py unit

# Integration tests only  
python run_tests.py integration

# CLI tests only
python run_tests.py cli

# Performance benchmarks only
python run_tests.py performance
```

### Run Tests with Coverage

```bash
# Generate coverage report
python run_tests.py --coverage

# Generate HTML coverage report
python run_tests.py --coverage --html-cov
```

### Run Fast Tests (Skip Slow Tests)

```bash
python run_tests.py --fast
```

## Test Structure

### Unit Tests (`tests/unit/`)

Tests individual components in isolation:

- `test_ifc_extractor.py` - Tests for IFCExtractor class and WallInfo dataclass
- `test_formatters.py` - Tests for OutputFormatter, CSVExporter, and ReportGenerator
- `test_batch_processor.py` - Tests for BatchProcessor class

**Key Features:**
- Comprehensive mocking of external dependencies
- Edge case testing
- Error handling validation
- Data structure verification

### Integration Tests (`tests/integration/`)

Tests complete workflows and web application functionality:

- `test_web_app.py` - Tests for Flask web application routes and API endpoints

**Key Features:**
- Full web application testing with Flask test client
- File upload and processing workflows
- API endpoint validation
- Error handling and security testing
- Concurrent request handling

### CLI Tests (`tests/cli/`)

Tests command-line interface functionality:

- `test_main_cli.py` - Tests for main.py CLI interface
- `test_main_cli_edge_cases.py` - Edge cases and error scenarios

**Key Features:**
- Subprocess-based CLI testing
- Command-line argument validation
- Output format testing (JSON, CSV, table)
- File processing workflows
- Error handling and edge cases

### Performance Tests (`tests/performance/`)

Benchmark performance and resource usage:

- `test_benchmarks.py` - Performance benchmarks using pytest-benchmark

**Key Features:**
- Processing speed benchmarks
- Memory usage monitoring
- Scalability testing
- Format comparison benchmarks
- Concurrent processing tests

### Test Fixtures (`tests/fixtures/`)

Sample data and utilities for consistent testing:

- `test_data_generator.py` - Generates mock IFC files and sample data
- Various sample JSON files with test data
- Mock IFC files of different sizes
- Corrupted files for error testing

## Test Configuration

### pytest.ini

The `pytest.ini` file configures:
- Test discovery patterns
- Coverage settings
- Test markers for categorization
- Output formatting
- Warning filters

### conftest.py

The `tests/conftest.py` file provides:
- Shared fixtures for all tests
- Mock data generators
- Utility functions
- Flask application setup
- Temporary file management

## Running Tests

### Test Runner Script

The `run_tests.py` script provides a convenient interface:

```bash
# Basic usage
python run_tests.py [category] [options]

# Examples
python run_tests.py unit --verbose
python run_tests.py integration --coverage
python run_tests.py performance --benchmark
python run_tests.py --fast --html-cov
```

### Direct pytest Usage

You can also run pytest directly:

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/unit/test_ifc_extractor.py

# Run tests with specific marker
pytest -m unit
pytest -m integration
pytest -m performance

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test function
pytest tests/unit/test_ifc_extractor.py::TestIFCExtractor::test_get_wall_ids
```

### Test Markers

Tests are marked with categories for selective execution:

- `@pytest.mark.unit` - Unit tests
- `@pytest.mark.integration` - Integration tests  
- `@pytest.mark.cli` - CLI tests
- `@pytest.mark.performance` - Performance benchmarks
- `@pytest.mark.slow` - Slow-running tests
- `@pytest.mark.web` - Web interface tests
- `@pytest.mark.api` - API tests

## Coverage Reports

### Terminal Coverage

```bash
pytest --cov=src --cov-report=term-missing
```

### HTML Coverage

```bash
pytest --cov=src --cov-report=html
open htmlcov/index.html
```

### Coverage Configuration

Coverage is configured to:
- Cover the `src/` directory
- Generate HTML and terminal reports
- Fail if coverage drops below 80%
- Exclude test files from coverage

## Performance Benchmarks

### Running Benchmarks

```bash
# Run all performance tests
pytest tests/performance/ --benchmark-only

# Compare performance across changes
pytest tests/performance/ --benchmark-compare

# Save benchmark results
pytest tests/performance/ --benchmark-save=baseline
```

### Benchmark Categories

- **Object Creation** - WallInfo object instantiation
- **Data Processing** - Large dataset processing
- **Format Generation** - Output format performance
- **Memory Usage** - Memory consumption monitoring
- **Scalability** - Performance with increasing data sizes

## Writing New Tests

### Unit Test Example

```python
import pytest
from unittest.mock import Mock, patch
from ifc_extractor import IFCExtractor

class TestIFCExtractor:
    @pytest.mark.unit
    def test_get_wall_ids(self, mock_ifc_model):
        # Test implementation
        pass
```

### Integration Test Example

```python
import pytest

class TestWebApp:
    @pytest.mark.integration
    @pytest.mark.web
    def test_upload_file(self, flask_client):
        # Test implementation
        pass
```

### CLI Test Example

```python
import pytest
import subprocess

class TestMainCLI:
    @pytest.mark.cli
    def test_basic_usage(self, main_script_path, test_file):
        result = subprocess.run([
            'python', str(main_script_path), str(test_file)
        ], capture_output=True, text=True)
        
        assert result.returncode == 0
```

### Performance Test Example

```python
import pytest

class TestPerformance:
    @pytest.mark.performance
    def test_format_performance(self, benchmark, test_data):
        result = benchmark(format_function, test_data)
        assert len(result) > 0
```

## Fixtures and Test Data

### Available Fixtures

- `sample_wall_info` - Single WallInfo object
- `multiple_wall_info` - List of WallInfo objects
- `temp_ifc_file` - Temporary IFC file
- `flask_client` - Flask test client
- `performance_test_data` - Large dataset for performance tests

### Test Data Generator

The `test_data_generator.py` module provides:

```python
from tests.fixtures.test_data_generator import IFCTestDataGenerator

# Generate wall data
walls = IFCTestDataGenerator.generate_wall_dataset(100)

# Create test IFC file
IFCTestDataGenerator.create_test_ifc_file(path, wall_count=50)

# Generate building summary
summary = IFCTestDataGenerator.generate_building_elements_summary()
```

## Continuous Integration

### GitHub Actions Configuration

Create `.github/workflows/tests.yml`:

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: [3.8, 3.9, "3.10", "3.11"]
    
    steps:
    - uses: actions/checkout@v3
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v3
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install -r requirements-test.txt
    
    - name: Run tests
      run: python run_tests.py --coverage
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all dependencies are installed via `requirements-test.txt`
2. **Path Issues**: Run tests from the project root directory
3. **Mock Issues**: Check that mocks are properly configured in conftest.py
4. **Slow Tests**: Use `--fast` flag to skip slow tests during development

### Debug Mode

Run tests with maximum verbosity:

```bash
pytest -vvv --tb=long tests/unit/test_ifc_extractor.py::specific_test
```

### Test Data Issues

Regenerate test fixtures if needed:

```bash
cd tests/fixtures/
python test_data_generator.py
```

## Best Practices

1. **Test Isolation** - Each test should be independent
2. **Meaningful Names** - Use descriptive test function names
3. **Arrange-Act-Assert** - Structure tests clearly
4. **Mock External Dependencies** - Use mocks for file I/O, network calls, etc.
5. **Test Edge Cases** - Include error conditions and boundary values
6. **Performance Awareness** - Mark slow tests appropriately
7. **Documentation** - Document complex test setups

## Contributing

When adding new tests:

1. Follow the existing test structure and naming conventions
2. Add appropriate test markers (`@pytest.mark.unit`, etc.)
3. Update this README if adding new test categories
4. Ensure tests pass locally before committing
5. Add fixtures to `conftest.py` if needed by multiple tests
6. Consider both positive and negative test cases

## Resources

- [pytest Documentation](https://docs.pytest.org/)
- [pytest-benchmark Documentation](https://pytest-benchmark.readthedocs.io/)
- [Flask Testing Documentation](https://flask.palletsprojects.com/en/2.0.x/testing/)
- [unittest.mock Documentation](https://docs.python.org/3/library/unittest.mock.html)