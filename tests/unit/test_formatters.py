"""
Unit tests for formatters module - OutputFormatter, CSVExporter, and ReportGenerator.
"""

import pytest
import json
import csv
from io import StringIO
from pathlib import Path
from unittest.mock import patch, mock_open
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from formatters import OutputFormatter, CSVExporter, ReportGenerator
from ifc_extractor import WallInfo


class TestOutputFormatter:
    """Test cases for OutputFormatter class."""
    
    @pytest.mark.unit
    def test_format_wall_ids(self):
        """Test formatting wall IDs as a list."""
        wall_ids = ["1ABC123", "2DEF456", "3GHI789"]
        result = OutputFormatter.format_wall_ids(wall_ids)
        
        assert "Found 3 walls:" in result
        assert "1. 1ABC123" in result
        assert "2. 2DEF456" in result
        assert "3. 3GHI789" in result
    
    @pytest.mark.unit
    def test_format_wall_ids_with_title(self):
        """Test formatting wall IDs with custom title."""
        wall_ids = ["1ABC123", "2DEF456"]
        title = "Test Building Walls"
        result = OutputFormatter.format_wall_ids(wall_ids, title)
        
        assert title in result
        assert "1. 1ABC123" in result
        assert "2. 2DEF456" in result
    
    @pytest.mark.unit
    def test_format_wall_ids_empty(self):
        """Test formatting empty wall IDs list."""
        wall_ids = []
        result = OutputFormatter.format_wall_ids(wall_ids)
        
        assert "Found 0 walls:" in result
        assert "No walls found in the IFC file." in result
    
    @pytest.mark.unit
    def test_format_wall_ids_json(self):
        """Test formatting wall IDs as JSON."""
        wall_ids = ["1ABC123", "2DEF456"]
        result = OutputFormatter.format_wall_ids_json(wall_ids)
        
        data = json.loads(result)
        assert data["wall_ids"] == wall_ids
        assert data["count"] == 2
    
    @pytest.mark.unit
    def test_format_wall_ids_json_empty(self):
        """Test formatting empty wall IDs as JSON."""
        wall_ids = []
        result = OutputFormatter.format_wall_ids_json(wall_ids)
        
        data = json.loads(result)
        assert data["wall_ids"] == []
        assert data["count"] == 0
    
    @pytest.mark.unit
    def test_format_detailed_walls_table(self, multiple_wall_info):
        """Test formatting detailed walls as table."""
        result = OutputFormatter.format_detailed_walls_table(multiple_wall_info)
        
        assert "Found 3 walls:" in result
        assert "GlobalId" in result
        assert "Name" in result
        assert "Type" in result
        assert "Height" in result
        assert "Width" in result
        assert "Material" in result
        assert "Storey" in result
        
        # Check specific wall data
        assert "Exterior Wall - North" in result
        assert "Interior Wall - Kitchen" in result
        assert "Brick" in result
        assert "Drywall" in result
    
    @pytest.mark.unit
    def test_format_detailed_walls_table_empty(self):
        """Test formatting empty walls list as table."""
        result = OutputFormatter.format_detailed_walls_table([])
        
        assert "No walls found in the IFC file." in result
    
    @pytest.mark.unit
    def test_format_detailed_walls_json(self, multiple_wall_info):
        """Test formatting detailed walls as JSON."""
        result = OutputFormatter.format_detailed_walls_json(multiple_wall_info)
        
        data = json.loads(result)
        assert "walls" in data
        assert "count" in data
        assert "summary" in data
        
        assert data["count"] == 3
        assert len(data["walls"]) == 3
        
        # Check first wall
        first_wall = data["walls"][0]
        assert first_wall["global_id"] == "1ABC123456789012345678901234"
        assert first_wall["name"] == "Exterior Wall - North"
        assert first_wall["material"] == "Brick"
        
        # Check dimensions structure
        assert "dimensions" in first_wall
        assert first_wall["dimensions"]["height"] == 3.5
        assert first_wall["dimensions"]["width"] == 0.2
        
        # Check summary
        assert data["summary"]["total_walls"] == 3
        assert data["summary"]["walls_with_material"] == 2  # Two walls have materials
        assert data["summary"]["walls_with_openings"] == 2   # Two walls have openings
    
    @pytest.mark.unit
    def test_format_building_summary(self, sample_building_summary, sample_model_info):
        """Test formatting building elements summary."""
        result = OutputFormatter.format_building_summary(sample_building_summary, sample_model_info)
        
        assert "IFC Model Summary:" in result
        assert "Test Building Project" in result
        assert "IFC4" in result
        assert "2.5 MB" in result
        assert "1250" in result
        
        # Check building elements
        assert "Wall" in result
        assert "25" in result  # Wall count
        assert "Window" in result
        assert "15" in result  # Window count
        assert "Door" in result
        assert "10" in result  # Door count
    
    @pytest.mark.unit
    def test_format_wall_statistics(self, multiple_wall_info):
        """Test formatting wall statistics."""
        result = OutputFormatter.format_wall_statistics(multiple_wall_info)
        
        assert "Wall Statistics:" in result
        assert "Total Walls: 3" in result
        assert "Named Walls: 2" in result  # Two walls have names
        assert "With Material: 2" in result  # Two walls have materials
        assert "With Openings: 2" in result  # Two walls have openings
        
        # Check material distribution
        assert "Material Distribution:" in result
        assert "Brick" in result
        assert "Drywall" in result
        
        # Check storey distribution
        assert "Storey Distribution:" in result
        assert "Ground Floor" in result
    
    @pytest.mark.unit
    def test_format_wall_statistics_empty(self):
        """Test formatting statistics for empty walls list."""
        result = OutputFormatter.format_wall_statistics([])
        
        assert "No walls found for statistical analysis." in result
    
    @pytest.mark.unit
    def test_format_wall_statistics_with_dimensions(self, multiple_wall_info):
        """Test wall statistics with dimensional data."""
        result = OutputFormatter.format_wall_statistics(multiple_wall_info)
        
        # Should include height statistics for walls with height data
        assert "Height Statistics" in result
        assert "Width Statistics" in result
        assert "Area Statistics" in result
        
        # Check that it shows count of walls with data
        assert "n=2" in result  # Two walls have dimensional data
    
    @pytest.mark.unit  
    def test_format_wall_statistics_percentages(self, multiple_wall_info):
        """Test that statistics show correct percentages."""
        result = OutputFormatter.format_wall_statistics(multiple_wall_info)
        
        # 2 out of 3 walls have names = 66.7%
        assert "66.7%" in result or "66.8%" in result  # Allow for rounding
        
        # 2 out of 3 walls have materials = 66.7%  
        assert "Material Distribution:" in result
        
        # Each material appears once, so should show percentage based on total walls
        lines = result.split('\n')
        material_lines = [line for line in lines if 'Brick' in line or 'Drywall' in line]
        assert len(material_lines) >= 2


class TestCSVExporter:
    """Test cases for CSVExporter class."""
    
    @pytest.mark.unit
    def test_get_walls_csv_string(self, multiple_wall_info):
        """Test getting walls as CSV string."""
        result = CSVExporter.get_walls_csv_string(multiple_wall_info)
        
        # Check CSV headers
        assert "GlobalId" in result
        assert "Name" in result
        assert "Description" in result
        assert "WallType" in result
        assert "Height" in result
        assert "Material" in result
        
        # Check CSV data
        assert "1ABC123456789012345678901234" in result
        assert "Exterior Wall - North" in result
        assert "Brick" in result
        assert "2DEF123456789012345678901234" in result
        assert "Interior Wall - Kitchen" in result
        assert "Drywall" in result
    
    @pytest.mark.unit
    def test_get_walls_csv_string_empty(self):
        """Test getting CSV string for empty walls list."""
        result = CSVExporter.get_walls_csv_string([])
        
        # Should still have headers
        assert "GlobalId" in result
        assert "Name" in result
        
        # Should have minimal content (just headers)
        lines = result.strip().split('\n')
        assert len(lines) == 1  # Only header line
    
    @pytest.mark.unit
    @patch("builtins.open", new_callable=mock_open)
    def test_export_walls_csv(self, mock_file, multiple_wall_info, temp_directory):
        """Test exporting walls to CSV file."""
        file_path = temp_directory / "test_walls.csv"
        
        CSVExporter.export_walls_csv(multiple_wall_info, file_path)
        
        # Verify file was opened for writing
        mock_file.assert_called_once_with(file_path, 'w', newline='', encoding='utf-8')
        
        # Verify CSV content was written
        handle = mock_file()
        written_content = ''.join(call.args[0] for call in handle.write.call_args_list)
        
        assert "GlobalId" in written_content
        assert "1ABC123456789012345678901234" in written_content
        assert "Exterior Wall - North" in written_content
    
    @pytest.mark.unit
    def test_csv_content_structure(self, sample_wall_info):
        """Test CSV content structure and data integrity."""
        result = CSVExporter.get_walls_csv_string([sample_wall_info])
        
        # Parse CSV to verify structure
        reader = csv.DictReader(StringIO(result))
        rows = list(reader)
        
        assert len(rows) == 1
        row = rows[0]
        
        assert row['GlobalId'] == "1ABC123456789012345678901234"
        assert row['Name'] == "Interior Wall - Type A"
        assert row['Description'] == "Standard interior partition wall"
        assert row['WallType'] == "BasicWall:Interior-135mm"
        assert row['Height'] == "3.0"
        assert row['Width'] == "0.135"
        assert row['Material'] == "Concrete Block"
        assert row['Storey'] == "Level 1"
        assert "Door-001" in row['RelatedOpenings']
        assert "Room-101" in row['RelatedSpaces']
    
    @pytest.mark.unit
    def test_csv_with_none_values(self, multiple_wall_info):
        """Test CSV export handles None values properly."""
        # The third wall in multiple_wall_info has mostly None values
        result = CSVExporter.get_walls_csv_string(multiple_wall_info)
        
        reader = csv.DictReader(StringIO(result))
        rows = list(reader)
        
        # Find the wall with mostly None values
        none_wall = next(row for row in rows if row['GlobalId'] == "3GHI123456789012345678901234")
        
        assert none_wall['Name'] == ""
        assert none_wall['Description'] == ""
        assert none_wall['WallType'] == ""
        assert none_wall['Height'] == ""
        assert none_wall['Material'] == ""


class TestReportGenerator:
    """Test cases for ReportGenerator class."""
    
    @pytest.mark.unit
    def test_generate_comprehensive_report(self, multiple_wall_info, sample_building_summary, sample_model_info):
        """Test generating comprehensive analysis report."""
        result = ReportGenerator.generate_comprehensive_report(
            multiple_wall_info, sample_building_summary, sample_model_info
        )
        
        assert "COMPREHENSIVE IFC ANALYSIS REPORT" in result
        assert "Model Information" in result
        assert "Building Elements Summary" in result
        assert "Wall Analysis" in result
        assert "Detailed Wall Information" in result
        
        # Check model info
        assert "Test Building Project" in result
        assert "IFC4" in result
        
        # Check building elements
        assert "Total Elements: 108" in result  # Sum of all elements in sample
        
        # Check wall analysis
        assert "Total Walls: 3" in result
        assert "Material Distribution:" in result
        assert "Storey Distribution:" in result
        
        # Check detailed walls
        assert "Exterior Wall - North" in result
        assert "Interior Wall - Kitchen" in result
    
    @pytest.mark.unit
    def test_generate_comprehensive_report_empty(self, sample_building_summary, sample_model_info):
        """Test comprehensive report with no walls."""
        result = ReportGenerator.generate_comprehensive_report(
            [], sample_building_summary, sample_model_info
        )
        
        assert "COMPREHENSIVE IFC ANALYSIS REPORT" in result
        assert "No walls found in the model." in result
        assert "Model Information" in result
        assert "Building Elements Summary" in result
    
    @pytest.mark.unit
    def test_generate_summary_report(self, multiple_wall_info, sample_model_info):
        """Test generating summary report."""
        result = ReportGenerator.generate_summary_report(multiple_wall_info, sample_model_info)
        
        assert "IFC ANALYSIS SUMMARY" in result
        assert "Model: Test Building Project" in result
        assert "Total Walls: 3" in result
        assert "Walls with Material: 2" in result
        assert "Walls with Openings: 2" in result
        
        # Check top materials
        assert "Top Materials:" in result
        assert "Brick" in result
        assert "Drywall" in result
    
    @pytest.mark.unit
    def test_generate_executive_summary(self, multiple_wall_info, sample_building_summary, sample_model_info):
        """Test generating executive summary."""
        result = ReportGenerator.generate_executive_summary(
            multiple_wall_info, sample_building_summary, sample_model_info
        )
        
        assert "EXECUTIVE SUMMARY" in result
        assert "Project: Test Building Project" in result
        assert "Schema: IFC4" in result
        assert "File Size: 2.5 MB" in result
        assert "Total Building Elements: 108" in result
        
        # Should include key findings
        assert "Key Findings:" in result
        assert "walls identified" in result.lower()
        assert "different materials" in result.lower()
    
    @pytest.mark.unit
    def test_format_report_section(self):
        """Test formatting report sections."""
        title = "Test Section"
        content = "This is test content\nWith multiple lines"
        
        result = ReportGenerator._format_section(title, content)
        
        assert title in result
        assert "=" in result  # Section separator
        assert content in result
        assert result.endswith("\n\n")  # Proper spacing
    
    @pytest.mark.unit
    def test_format_statistics_table(self, multiple_wall_info):
        """Test formatting statistics as table."""
        stats = {
            "Total": len(multiple_wall_info),
            "With Material": len([w for w in multiple_wall_info if w.material]),
            "With Openings": len([w for w in multiple_wall_info if w.related_openings])
        }
        
        result = ReportGenerator._format_statistics_table(stats)
        
        assert "Total" in result
        assert "3" in result  # Total walls
        assert "With Material" in result
        assert "2" in result  # Walls with material
        assert "With Openings" in result
        
        # Should be formatted as a table
        assert ":" in result  # Key-value separator
    
    @pytest.mark.unit
    def test_material_distribution_formatting(self, multiple_wall_info):
        """Test material distribution formatting in reports."""
        result = ReportGenerator.generate_comprehensive_report(
            multiple_wall_info, {}, {}
        )
        
        # Should show material counts and percentages
        material_section = [line for line in result.split('\n') if 'Brick' in line or 'Drywall' in line]
        
        assert len(material_section) >= 2
        for line in material_section:
            if line.strip():
                # Each material line should have count and percentage
                assert ":" in line
                assert "(" in line and ")" in line  # Percentage in parentheses
    
    @pytest.mark.unit
    def test_report_timestamp(self, multiple_wall_info, sample_building_summary, sample_model_info):
        """Test that report includes timestamp."""
        result = ReportGenerator.generate_comprehensive_report(
            multiple_wall_info, sample_building_summary, sample_model_info
        )
        
        # Should include some timestamp information
        assert "Generated on:" in result or "Report Date:" in result
        # Should include current year
        import datetime
        current_year = str(datetime.datetime.now().year)
        assert current_year in result