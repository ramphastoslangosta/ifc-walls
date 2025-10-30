#!/usr/bin/env python3
"""
IFC Walls Test Runner

A comprehensive test runner script that provides different test execution modes
and generates detailed reports.
"""

import argparse
import sys
import subprocess
from pathlib import Path


def run_command(cmd, description):
    """Run a command and return success status."""
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=False)
        print(f"\n✅ {description} - PASSED")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n❌ {description} - FAILED (exit code: {e.returncode})")
        return False
    except Exception as e:
        print(f"\n❌ {description} - ERROR: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Run IFC Walls test suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Test Categories:
  unit         Unit tests for core functions
  integration  Integration tests for web endpoints  
  cli          CLI testing framework
  performance  Performance benchmarks
  all          All tests (default)
  
Examples:
  python run_tests.py                    # Run all tests
  python run_tests.py unit               # Run only unit tests
  python run_tests.py performance        # Run only performance tests
  python run_tests.py --coverage         # Run with coverage report
  python run_tests.py --fast             # Skip slow tests
  python run_tests.py --verbose          # Verbose output
        """
    )
    
    parser.add_argument(
        'category',
        nargs='?',
        default='all',
        choices=['unit', 'integration', 'cli', 'performance', 'all'],
        help='Test category to run (default: all)'
    )
    
    parser.add_argument(
        '--coverage',
        action='store_true',
        help='Generate coverage report'
    )
    
    parser.add_argument(
        '--fast',
        action='store_true',
        help='Skip slow tests'
    )
    
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Verbose test output'
    )
    
    parser.add_argument(
        '--html-cov',
        action='store_true',
        help='Generate HTML coverage report'
    )
    
    parser.add_argument(
        '--benchmark',
        action='store_true',
        help='Run performance benchmarks'
    )
    
    args = parser.parse_args()
    
    # Change to project directory
    project_root = Path(__file__).parent
    print(f"Project root: {project_root}")
    
    # Build pytest command
    pytest_cmd = ['python', '-m', 'pytest']
    
    # Add verbosity
    if args.verbose:
        pytest_cmd.append('-v')
    else:
        pytest_cmd.append('--tb=short')
    
    # Add coverage options
    if args.coverage:
        pytest_cmd.extend(['--cov=src', '--cov-report=term-missing'])
        if args.html_cov:
            pytest_cmd.append('--cov-report=html')
    
    # Add speed options
    if args.fast:
        pytest_cmd.extend(['-m', 'not slow'])
    
    # Add benchmark options
    if args.benchmark:
        pytest_cmd.append('--benchmark-only')
    
    # Determine which tests to run
    test_paths = []
    
    if args.category == 'unit':
        test_paths.append('tests/unit/')
    elif args.category == 'integration':
        test_paths.append('tests/integration/')
    elif args.category == 'cli':
        test_paths.append('tests/cli/')
    elif args.category == 'performance':
        test_paths.append('tests/performance/')
    elif args.category == 'all':
        test_paths.extend([
            'tests/unit/',
            'tests/integration/', 
            'tests/cli/',
            'tests/performance/'
        ])
    
    pytest_cmd.extend(test_paths)
    
    # Run the tests
    success = run_command(
        pytest_cmd, 
        f"IFC Walls {args.category} tests"
    )
    
    if success:
        print(f"\n🎉 All {args.category} tests passed!")
        
        if args.coverage:
            print("\n📊 Coverage report generated")
            if args.html_cov:
                print("📄 HTML coverage report: htmlcov/index.html")
        
        if args.benchmark:
            print("\n⚡ Performance benchmarks completed")
    else:
        print(f"\n💥 Some {args.category} tests failed!")
        sys.exit(1)


if __name__ == '__main__':
    main()