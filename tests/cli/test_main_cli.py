"""
CLI tests for main.py command line interface.
"""

import pytest
import subprocess
import json
import csv
from pathlib import Path
from io import StringIO
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))


class TestMainCLI:
    """Test cases for main.py CLI interface."""
    
    @pytest.fixture
    def main_script_path(self):
        """Get path to main.py script."""
        return Path(__file__).parent.parent.parent / "src" / "main.py"
    
    @pytest.fixture
    def cli_test_file(self, temp_directory):
        """Create a test IFC file for CLI testing."""
        test_file = temp_directory / "cli_test.ifc"
        
        ifc_content = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('cli_test.ifc','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('1ABC123456789012345678901234',$,'CLI Test Project',$,$,$,$,$,$);
#2=IFCWALL('2DEF123456789012345678901234',$,'Test Wall 1',$,$,$,$,$,$);
#3=IFCWALL('3GHI123456789012345678901234',$,'Test Wall 2',$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;"""
        
        with open(test_file, 'w') as f:
            f.write(ifc_content)
        
        return test_file
    
    def run_cli_command(self, main_script_path, args, timeout=30):
        """Helper to run CLI command and capture output."""
        cmd = [sys.executable, str(main_script_path)] + args
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=main_script_path.parent
            )
            return result
        except subprocess.TimeoutExpired:
            pytest.fail(f"Command timed out after {timeout}s: {' '.join(cmd)}")
        except Exception as e:
            pytest.fail(f"Failed to run command {' '.join(cmd)}: {e}")
    
    @pytest.mark.cli
    def test_cli_help_command(self, main_script_path):
        """Test CLI help output."""
        result = self.run_cli_command(main_script_path, ["--help"])
        
        assert result.returncode == 0
        assert "IFC building elements extractor" in result.stdout
        assert "--detailed" in result.stdout
        assert "--analysis" in result.stdout
        assert "--summary" in result.stdout
        assert "--report" in result.stdout
        assert "--format" in result.stdout
        assert "--export" in result.stdout
        assert "Examples:" in result.stdout
    
    @pytest.mark.cli
    def test_cli_nonexistent_file(self, main_script_path):
        """Test CLI with non-existent file."""
        result = self.run_cli_command(main_script_path, ["nonexistent.ifc"])
        
        assert result.returncode == 1
        assert "does not exist" in result.stdout
    
    @pytest.mark.cli
    def test_cli_invalid_file_extension(self, main_script_path, temp_directory):
        """Test CLI with non-IFC file extension."""
        txt_file = temp_directory / "test.txt"
        txt_file.write_text("Not an IFC file")
        
        result = self.run_cli_command(main_script_path, [str(txt_file)])
        
        # Should show warning but still try to process
        assert "does not have .ifc extension" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_basic_wall_list(self, main_script_path, cli_test_file):
        """Test basic wall ID listing (default mode)."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file)])
        
        assert result.returncode == 0
        assert "Found 2 walls" in result.stdout
        assert "2DEF123456789012345678901234" in result.stdout
        assert "3GHI123456789012345678901234" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_detailed_mode(self, main_script_path, cli_test_file):
        """Test detailed wall information mode."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--detailed"])
        
        assert result.returncode == 0
        assert "Found 2 walls" in result.stdout
        assert "GlobalId" in result.stdout
        assert "Name" in result.stdout
        assert "Type" in result.stdout
        assert "Height" in result.stdout
        assert "Test Wall 1" in result.stdout
        assert "Test Wall 2" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_analysis_mode(self, main_script_path, cli_test_file):
        """Test statistical analysis mode."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--analysis"])
        
        assert result.returncode == 0
        assert "Wall Statistics:" in result.stdout
        assert "Total Walls: 2" in result.stdout
        assert "Named Walls:" in result.stdout
        assert "With Material:" in result.stdout
        assert "With Openings:" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_summary_mode(self, main_script_path, cli_test_file):
        """Test building elements summary mode."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--summary"])
        
        assert result.returncode == 0
        assert "IFC Model Summary:" in result.stdout
        assert "CLI Test Project" in result.stdout
        assert "Building Elements:" in result.stdout
        assert "Wall" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_report_mode(self, main_script_path, cli_test_file):
        """Test comprehensive report mode."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--report"])
        
        assert result.returncode == 0
        assert "COMPREHENSIVE IFC ANALYSIS REPORT" in result.stdout
        assert "Model Information" in result.stdout
        assert "Building Elements Summary" in result.stdout
        assert "Wall Analysis" in result.stdout
        assert "CLI Test Project" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_json_format(self, main_script_path, cli_test_file):
        """Test JSON output format."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--format", "json"])
        
        assert result.returncode == 0
        
        # Should be valid JSON
        try:
            data = json.loads(result.stdout)
            assert "wall_ids" in data
            assert "count" in data
            assert data["count"] == 2
            assert len(data["wall_ids"]) == 2
        except json.JSONDecodeError:
            pytest.fail("Output is not valid JSON")
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_detailed_json_format(self, main_script_path, cli_test_file):
        """Test detailed information in JSON format."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--detailed", "--format", "json"])
        
        assert result.returncode == 0
        
        try:
            data = json.loads(result.stdout)
            assert "walls" in data
            assert "count" in data
            assert "summary" in data
            assert data["count"] == 2
            assert len(data["walls"]) == 2
            
            # Check wall structure
            wall = data["walls"][0]
            assert "global_id" in wall
            assert "name" in wall
            assert "dimensions" in wall
        except json.JSONDecodeError:
            pytest.fail("Detailed JSON output is not valid")
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_csv_format(self, main_script_path, cli_test_file):
        """Test CSV output format."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--detailed", "--format", "csv"])
        
        assert result.returncode == 0
        
        # Should be valid CSV
        try:
            reader = csv.DictReader(StringIO(result.stdout))
            rows = list(reader)
            assert len(rows) == 2
            
            # Check CSV headers
            expected_headers = ['GlobalId', 'Name', 'Description', 'WallType', 'Height', 'Width']
            for header in expected_headers:
                assert header in reader.fieldnames
            
            # Check data
            assert rows[0]['GlobalId'] == "2DEF123456789012345678901234"
            assert rows[0]['Name'] == "Test Wall 1"
        except Exception as e:
            pytest.fail(f"CSV output is not valid: {e}")
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_limit_option(self, main_script_path, cli_test_file):
        """Test --limit option."""
        result = self.run_cli_command(main_script_path, [str(cli_test_file), "--limit", "1"])
        
        assert result.returncode == 0
        assert "Found 1 wall" in result.stdout  # Should limit to 1 wall
        
        # Should contain only one wall ID
        lines = [line for line in result.stdout.split('\n') if '.' in line and 'DEF' in line or 'GHI' in line]
        assert len(lines) == 1
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_export_csv(self, main_script_path, cli_test_file, temp_directory):
        """Test CSV export functionality."""
        export_file = temp_directory / "exported_walls.csv"
        
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--export", str(export_file)
        ])
        
        assert result.returncode == 0
        assert f"Exported detailed wall data to: {export_file}" in result.stdout
        
        # Check that file was created and has content
        assert export_file.exists()
        
        with open(export_file, 'r') as f:
            content = f.read()
            assert "GlobalId" in content
            assert "2DEF123456789012345678901234" in content
            assert "3GHI123456789012345678901234" in content
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_analysis_json(self, main_script_path, cli_test_file):
        """Test analysis mode with JSON output."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--analysis", 
            "--format", "json"
        ])
        
        assert result.returncode == 0
        
        try:
            data = json.loads(result.stdout)
            assert "total_walls" in data
            assert "walls_with_material" in data
            assert "walls_with_openings" in data
            assert "materials" in data
            assert "storeys" in data
            assert data["total_walls"] == 2
        except json.JSONDecodeError:
            pytest.fail("Analysis JSON output is not valid")
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_summary_json(self, main_script_path, cli_test_file):
        """Test summary mode with JSON output."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--summary", 
            "--format", "json"
        ])
        
        assert result.returncode == 0
        
        try:
            data = json.loads(result.stdout)
            assert "model_info" in data
            assert "building_elements" in data
            assert data["model_info"]["project_name"] == "CLI Test Project"
            assert "IfcWall" in data["building_elements"]
        except json.JSONDecodeError:
            pytest.fail("Summary JSON output is not valid")
    
    @pytest.mark.cli
    def test_cli_mutually_exclusive_options(self, main_script_path, cli_test_file):
        """Test that mutually exclusive options are handled correctly."""
        # Test combining --detailed and --analysis (should fail)
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--detailed", 
            "--analysis"
        ])
        
        assert result.returncode != 0
        assert "not allowed" in result.stderr.lower() or "mutually exclusive" in result.stderr.lower()
    
    @pytest.mark.cli
    def test_cli_invalid_format(self, main_script_path, cli_test_file):
        """Test invalid format option."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--format", "invalid"
        ])
        
        assert result.returncode != 0
        assert "invalid choice" in result.stderr.lower()
    
    @pytest.mark.cli
    def test_cli_invalid_limit(self, main_script_path, cli_test_file):
        """Test invalid limit value."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--limit", "invalid"
        ])
        
        assert result.returncode != 0
        assert "invalid" in result.stderr.lower()
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_limit_with_export(self, main_script_path, cli_test_file, temp_directory):
        """Test limit option with export."""
        export_file = temp_directory / "limited_export.csv"
        
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--limit", "1",
            "--export", str(export_file)
        ])
        
        assert result.returncode == 0
        
        # Check export file has only one wall
        with open(export_file, 'r') as f:
            reader = csv.reader(f)
            rows = list(reader)
            assert len(rows) == 2  # Header + 1 data row
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_table_format_detailed(self, main_script_path, cli_test_file):
        """Test table format for detailed output."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--detailed",
            "--format", "table"
        ])
        
        assert result.returncode == 0
        
        # Should have table formatting
        assert "GlobalId" in result.stdout
        assert "Name" in result.stdout
        assert "===" in result.stdout  # Table separator
        assert "Test Wall 1" in result.stdout
        assert "Test Wall 2" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_list_format_basic(self, main_script_path, cli_test_file):
        """Test list format for basic output."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file), 
            "--format", "list"
        ])
        
        assert result.returncode == 0
        
        # Should have numbered list
        assert "1." in result.stdout
        assert "2." in result.stdout
        assert "2DEF123456789012345678901234" in result.stdout
        assert "3GHI123456789012345678901234" in result.stdout
    
    @pytest.mark.cli
    def test_cli_no_arguments(self, main_script_path):
        """Test CLI with no arguments (should show help or error)."""
        result = self.run_cli_command(main_script_path, [])
        
        assert result.returncode != 0
        assert "required" in result.stderr.lower() or "usage:" in result.stderr.lower()
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_complex_command(self, main_script_path, cli_test_file, temp_directory):
        """Test complex CLI command with multiple options."""
        export_file = temp_directory / "complex_export.csv"
        
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file),
            "--detailed",
            "--format", "table",
            "--limit", "2",
            "--export", str(export_file)
        ])
        
        assert result.returncode == 0
        
        # Should show table output
        assert "GlobalId" in result.stdout
        assert "Test Wall" in result.stdout
        
        # Should create export file
        assert export_file.exists()
        
        # Should show export message
        assert f"Exported detailed wall data to: {export_file}" in result.stdout
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_error_handling_corrupted_file(self, main_script_path, temp_directory):
        """Test CLI error handling with corrupted IFC file."""
        corrupted_file = temp_directory / "corrupted.ifc"
        corrupted_file.write_text("This is not a valid IFC file content")
        
        result = self.run_cli_command(main_script_path, [str(corrupted_file)])
        
        assert result.returncode == 1
        assert "Error processing IFC file" in result.stdout
    
    @pytest.mark.cli
    def test_cli_version_or_info(self, main_script_path):
        """Test if CLI provides version or software info."""
        # Try common version flags
        for flag in ["--version", "-V"]:
            result = self.run_cli_command(main_script_path, [flag])
            
            # May or may not be implemented, but shouldn't crash
            if result.returncode == 0:
                assert len(result.stdout.strip()) > 0
                break
        else:
            # If no version flag is implemented, that's also fine
            pass
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_performance_with_limit(self, main_script_path, cli_test_file):
        """Test CLI performance with different limits."""
        import time
        
        # Test without limit
        start_time = time.time()
        result1 = self.run_cli_command(main_script_path, [str(cli_test_file)])
        time1 = time.time() - start_time
        
        # Test with limit
        start_time = time.time()
        result2 = self.run_cli_command(main_script_path, [str(cli_test_file), "--limit", "1"])
        time2 = time.time() - start_time
        
        assert result1.returncode == 0
        assert result2.returncode == 0
        
        # Limited version should not take significantly longer
        assert time2 < time1 + 5  # Allow 5 second tolerance
    
    @pytest.mark.cli
    @pytest.mark.slow  
    def test_cli_large_limit_value(self, main_script_path, cli_test_file):
        """Test CLI with limit larger than available walls."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file),
            "--limit", "100"  # More than the 2 walls available
        ])
        
        assert result.returncode == 0
        assert "Found 2 walls" in result.stdout  # Should still show all available walls
    
    @pytest.mark.cli
    @pytest.mark.slow
    def test_cli_zero_limit(self, main_script_path, cli_test_file):
        """Test CLI with zero limit."""
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file),
            "--limit", "0"
        ])
        
        assert result.returncode == 0
        # Should show no walls or handle gracefully
        assert "Found 0 walls" in result.stdout or result.stdout.count("DEF") == 0
    
    @pytest.mark.cli
    def test_cli_export_to_readonly_directory(self, main_script_path, cli_test_file):
        """Test export to read-only directory (should handle error gracefully)."""
        # Try to export to root directory (likely read-only)
        result = self.run_cli_command(main_script_path, [
            str(cli_test_file),
            "--export", "/readonly_export.csv"
        ])
        
        # Should either succeed or fail gracefully without crashing
        if result.returncode != 0:
            assert "Error" in result.stdout or "Permission" in result.stdout
        else:
            # If it succeeds, that's also fine (system-dependent)
            pass


class TestMainCLIEdgeCases:
    """Test edge cases and error scenarios for CLI."""
    
    @pytest.fixture
    def main_script_path(self):
        """Get path to main.py script."""
        return Path(__file__).parent.parent.parent / "src" / "main.py"
    
    def run_cli_command(self, main_script_path, args, timeout=10):
        """Helper to run CLI command and capture output."""
        cmd = [sys.executable, str(main_script_path)] + args
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=main_script_path.parent
            )
            return result
        except subprocess.TimeoutExpired:
            pytest.fail(f"Command timed out after {timeout}s: {' '.join(cmd)}")
        except Exception as e:
            pytest.fail(f"Failed to run command {' '.join(cmd)}: {e}")
    
    @pytest.mark.cli
    def test_cli_empty_ifc_file(self, main_script_path, temp_directory):
        """Test CLI with empty IFC file."""
        empty_file = temp_directory / "empty.ifc"
        empty_file.write_text("")
        
        result = self.run_cli_command(main_script_path, [str(empty_file)])
        
        assert result.returncode == 1
        assert "Error processing IFC file" in result.stdout
    
    @pytest.mark.cli
    def test_cli_binary_file(self, main_script_path, temp_directory):
        """Test CLI with binary file that has .ifc extension."""
        binary_file = temp_directory / "binary.ifc"
        binary_file.write_bytes(b'\x00\x01\x02\x03\xFF\xFE\xFD')
        
        result = self.run_cli_command(main_script_path, [str(binary_file)])
        
        assert result.returncode == 1
        assert "Error processing IFC file" in result.stdout
    
    @pytest.mark.cli
    def test_cli_very_long_filename(self, main_script_path, temp_directory):
        """Test CLI with very long filename."""
        long_name = "a" * 200 + ".ifc"  # Very long filename
        long_file = temp_directory / long_name
        
        try:
            long_file.write_text("Not IFC content")
            
            result = self.run_cli_command(main_script_path, [str(long_file)])
            
            # Should handle the long filename without crashing
            assert result.returncode in [0, 1]  # Either success or graceful failure
        except OSError:
            # If OS can't create file with long name, skip test
            pytest.skip("OS doesn't support very long filenames")
    
    @pytest.mark.cli
    def test_cli_special_characters_in_path(self, main_script_path, temp_directory):
        """Test CLI with special characters in file path."""
        special_chars = "test file with spaces & symbols!@#.ifc"
        special_file = temp_directory / special_chars
        special_file.write_text("Not IFC content")
        
        result = self.run_cli_command(main_script_path, [str(special_file)])
        
        # Should handle special characters in path
        assert result.returncode in [0, 1]
        # Should reference the file correctly in error message
        assert special_chars in result.stdout or "Error processing" in result.stdout