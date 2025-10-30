"""
Unit tests for BatchProcessor class.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
from concurrent.futures import Future
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from batch_processor import BatchProcessor


class TestBatchProcessor:
    """Test cases for BatchProcessor class."""
    
    @pytest.mark.unit
    def test_batch_processor_initialization(self):
        """Test BatchProcessor initialization."""
        processor = BatchProcessor(max_workers=2)
        
        assert processor.max_workers == 2
        assert processor.results == []
    
    @pytest.mark.unit
    def test_batch_processor_default_workers(self):
        """Test BatchProcessor with default max_workers."""
        processor = BatchProcessor()
        
        assert processor.max_workers == 4  # Default value
    
    @pytest.mark.unit
    @patch('batch_processor.IFCExtractor')
    def test_process_file_success(self, mock_extractor_class, temp_ifc_file, sample_wall_info):
        """Test successful file processing."""
        # Setup mock extractor
        mock_extractor = Mock()
        mock_extractor.get_wall_ids.return_value = ["wall1", "wall2"]
        mock_extractor.get_detailed_wall_info.return_value = [sample_wall_info]
        mock_extractor.get_building_elements_summary.return_value = {"IfcWall": 1}
        mock_extractor.get_model_info.return_value = {"file_path": str(temp_ifc_file)}
        mock_extractor_class.return_value = mock_extractor
        
        processor = BatchProcessor()
        result = processor.process_file(temp_ifc_file)
        
        assert result["success"] is True
        assert result["file_path"] == str(temp_ifc_file)
        assert result["file_name"] == temp_ifc_file.name
        assert result["wall_count"] == 1
        assert result["materials"] == {"Concrete Block": 1}
        assert result["walls_with_material"] == 1
        assert result["walls_with_openings"] == 1
    
    @pytest.mark.unit
    @patch('batch_processor.IFCExtractor')
    def test_process_file_failure(self, mock_extractor_class, temp_ifc_file):
        """Test file processing with exception."""
        mock_extractor_class.side_effect = Exception("Test error")
        
        processor = BatchProcessor()
        result = processor.process_file(temp_ifc_file)
        
        assert result["success"] is False
        assert result["file_path"] == str(temp_ifc_file)
        assert result["file_name"] == temp_ifc_file.name
        assert "error" in result
        assert result["error"] == "Test error"
    
    @pytest.mark.unit
    @patch('batch_processor.IFCExtractor')
    def test_process_file_materials_aggregation(self, mock_extractor_class, temp_ifc_file, multiple_wall_info):
        """Test material aggregation in file processing."""
        mock_extractor = Mock()
        mock_extractor.get_wall_ids.return_value = []
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor.get_building_elements_summary.return_value = {}
        mock_extractor.get_model_info.return_value = {}
        mock_extractor_class.return_value = mock_extractor
        
        processor = BatchProcessor()
        result = processor.process_file(temp_ifc_file)
        
        assert result["success"] is True
        assert result["materials"] == {"Brick": 1, "Drywall": 1}
        assert result["wall_count"] == 3
        assert result["walls_with_material"] == 2  # Two walls have materials
        assert result["walls_with_openings"] == 2  # Two walls have openings
    
    @pytest.mark.unit
    @patch('batch_processor.ThreadPoolExecutor')
    @patch('batch_processor.BatchProcessor.process_file')
    def test_process_files(self, mock_process_file, mock_executor_class, temp_directory):
        """Test processing multiple files."""
        # Create test files
        test_files = [
            temp_directory / "test1.ifc",
            temp_directory / "test2.ifc"
        ]
        
        for file in test_files:
            file.touch()
        
        # Setup mock results
        mock_results = [
            {"success": True, "file_name": "test1.ifc"},
            {"success": True, "file_name": "test2.ifc"}
        ]
        
        # Setup mock executor
        mock_executor = Mock()
        mock_executor_class.return_value.__enter__.return_value = mock_executor
        
        # Setup mock futures
        mock_futures = []
        for i, result in enumerate(mock_results):
            mock_future = Mock()
            mock_future.result.return_value = result
            mock_futures.append(mock_future)
        
        mock_executor.submit.side_effect = mock_futures
        
        # Mock as_completed to return futures in order
        with patch('batch_processor.as_completed', return_value=mock_futures):
            processor = BatchProcessor(max_workers=2)
            results = processor.process_files(test_files)
        
        assert len(results) == 2
        assert all(r["success"] for r in results)
        
        # Verify executor was called correctly
        mock_executor_class.assert_called_once_with(max_workers=2)
        assert mock_executor.submit.call_count == 2
    
    @pytest.mark.unit
    @patch('batch_processor.ThreadPoolExecutor')
    @patch('batch_processor.BatchProcessor.process_file')
    def test_process_files_with_exceptions(self, mock_process_file, mock_executor_class, temp_directory):
        """Test processing files with some failing."""
        test_files = [temp_directory / "test1.ifc"]
        test_files[0].touch()
        
        # Setup mock executor
        mock_executor = Mock()
        mock_executor_class.return_value.__enter__.return_value = mock_executor
        
        # Setup mock future that raises exception
        mock_future = Mock()
        mock_future.result.side_effect = Exception("Processing failed")
        
        mock_executor.submit.return_value = mock_future
        
        with patch('batch_processor.as_completed', return_value=[mock_future]):
            processor = BatchProcessor()
            results = processor.process_files(test_files)
        
        assert len(results) == 1
        assert results[0]["success"] is False
        assert results[0]["error"] == "Processing failed"
    
    @pytest.mark.unit
    @patch('batch_processor.ThreadPoolExecutor')
    def test_process_directory(self, mock_executor_class, temp_directory):
        """Test processing all files in a directory."""
        # Create test IFC files
        test_files = [
            temp_directory / "building1.ifc",
            temp_directory / "building2.ifc",
            temp_directory / "other.txt"  # Should be ignored
        ]
        
        for file in test_files[:2]:  # Only create IFC files
            file.touch()
        test_files[2].touch()  # Create non-IFC file
        
        # Setup mock executor and results
        mock_executor = Mock()
        mock_executor_class.return_value.__enter__.return_value = mock_executor
        
        mock_results = [
            {"success": True, "file_name": "building1.ifc"},
            {"success": True, "file_name": "building2.ifc"}
        ]
        
        mock_futures = []
        for result in mock_results:
            mock_future = Mock()
            mock_future.result.return_value = result
            mock_futures.append(mock_future)
        
        mock_executor.submit.side_effect = mock_futures
        
        with patch('batch_processor.as_completed', return_value=mock_futures):
            processor = BatchProcessor()
            results = processor.process_directory(temp_directory)
        
        assert len(results) == 2  # Only IFC files processed
        assert all(r["success"] for r in results)
        
        # Verify only IFC files were submitted
        assert mock_executor.submit.call_count == 2
    
    @pytest.mark.unit
    def test_process_directory_no_files(self, temp_directory):
        """Test processing directory with no IFC files."""
        processor = BatchProcessor()
        results = processor.process_directory(temp_directory)
        
        assert results == []
    
    @pytest.mark.unit
    def test_generate_summary_report_success(self):
        """Test generating summary report from successful results."""
        results = [
            {
                "success": True,
                "file_name": "building1.ifc",
                "wall_count": 10,
                "materials": {"Concrete": 5, "Steel": 3, "Wood": 2},
                "building_elements": {"IfcWall": 10, "IfcDoor": 5},
                "model_info": {
                    "file_size_mb": 2.5,
                    "ifc_schema": "IFC4"
                }
            },
            {
                "success": True,
                "file_name": "building2.ifc", 
                "wall_count": 8,
                "materials": {"Concrete": 3, "Brick": 5},
                "building_elements": {"IfcWall": 8, "IfcWindow": 4},
                "model_info": {
                    "file_size_mb": 1.8,
                    "ifc_schema": "IFC2X3"
                }
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        assert "BATCH PROCESSING SUMMARY REPORT" in report
        assert "Total Files Processed: 2" in report
        assert "Successful: 2 (100.0%)" in report
        assert "Failed: 0 (0.0%)" in report
        assert "Total Walls Found: 18" in report
        assert "Average Walls per File: 9.0" in report
        
        # Check material aggregation
        assert "Material Distribution:" in report
        assert "Concrete" in report  # Should show combined count (8)
        assert "Steel" in report
        assert "Brick" in report
        
        # Check building elements
        assert "Building Elements Summary:" in report
        assert "Wall" in report
        assert "18" in report  # Total walls
        
        # Check file details
        assert "File Details:" in report
        assert "building1.ifc" in report
        assert "building2.ifc" in report
    
    @pytest.mark.unit
    def test_generate_summary_report_with_failures(self):
        """Test summary report with some failed files."""
        results = [
            {
                "success": True,
                "file_name": "building1.ifc",
                "wall_count": 5,
                "materials": {"Concrete": 5},
                "building_elements": {"IfcWall": 5},
                "model_info": {"file_size_mb": 1.0, "ifc_schema": "IFC4"}
            },
            {
                "success": False,
                "file_name": "corrupted.ifc",
                "error": "File is corrupted"
            },
            {
                "success": False,
                "file_name": "missing.ifc", 
                "error": "File not found"
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        assert "Total Files Processed: 3" in report
        assert "Successful: 1 (33.3%)" in report
        assert "Failed: 2 (66.7%)" in report
        
        # Check failed files section
        assert "Failed Files:" in report
        assert "corrupted.ifc: File is corrupted" in report
        assert "missing.ifc: File not found" in report
        
        # Should still show statistics for successful files
        assert "Total Walls Found: 5" in report
    
    @pytest.mark.unit
    def test_generate_summary_report_all_failures(self):
        """Test summary report with all failed files."""
        results = [
            {
                "success": False,
                "file_name": "bad1.ifc",
                "error": "Error 1"
            },
            {
                "success": False,
                "file_name": "bad2.ifc",
                "error": "Error 2"
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        assert "Total Files Processed: 2" in report
        assert "Successful: 0 (0.0%)" in report
        assert "Failed: 2 (100.0%)" in report
        assert "Failed Files:" in report
        
        # Should not have material or element statistics
        lines = report.split('\n')
        summary_section = False
        for line in lines:
            if "Building Elements Summary:" in line:
                summary_section = True
                break
        
        assert not summary_section
    
    @pytest.mark.unit
    def test_material_aggregation_in_summary(self):
        """Test correct material aggregation across files."""
        results = [
            {
                "success": True,
                "file_name": "file1.ifc",
                "wall_count": 10,
                "materials": {"Concrete": 6, "Steel": 4},
                "building_elements": {"IfcWall": 10},
                "model_info": {"file_size_mb": 2.0, "ifc_schema": "IFC4"}
            },
            {
                "success": True,
                "file_name": "file2.ifc",
                "wall_count": 8,
                "materials": {"Concrete": 3, "Wood": 5},
                "building_elements": {"IfcWall": 8},
                "model_info": {"file_size_mb": 1.5, "ifc_schema": "IFC4"}
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        # Concrete should be aggregated: 6 + 3 = 9
        # Check that the percentages are calculated correctly
        total_walls = 18
        
        # Find material distribution section
        lines = report.split('\n')
        in_material_section = False
        concrete_found = False
        
        for line in lines:
            if "Material Distribution:" in line:
                in_material_section = True
                continue
            elif in_material_section and line.strip() == "":
                break
            elif in_material_section and "Concrete" in line:
                concrete_found = True
                # Should show count 9 and percentage 50.0% (9/18)
                assert "9" in line
                assert "50.0%" in line or "50%" in line
        
        assert concrete_found
    
    @pytest.mark.unit
    def test_summary_report_material_limit(self):
        """Test that summary report limits materials shown."""
        # Create result with many materials
        materials = {f"Material{i}": 1 for i in range(15)}  # 15 different materials
        
        results = [
            {
                "success": True,
                "file_name": "complex.ifc",
                "wall_count": 15,
                "materials": materials,
                "building_elements": {"IfcWall": 15},
                "model_info": {"file_size_mb": 3.0, "ifc_schema": "IFC4"}
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        # Should show only top 10 materials and indicate there are more
        assert "... and 5 more materials" in report
        
        # Count material lines in the distribution section
        lines = report.split('\n')
        in_material_section = False
        material_count = 0
        
        for line in lines:
            if "Material Distribution:" in line:
                in_material_section = True
                continue
            elif in_material_section and line.strip() == "":
                break
            elif in_material_section and "Material" in line and ":" in line:
                material_count += 1
        
        assert material_count == 10  # Should show exactly 10 materials
    
    @pytest.mark.unit
    def test_file_details_formatting(self):
        """Test file details table formatting in summary report."""
        results = [
            {
                "success": True,
                "file_name": "very_long_filename_test.ifc",
                "wall_count": 25,
                "materials": {},
                "building_elements": {"IfcWall": 25, "IfcDoor": 10, "IfcWindow": 15},
                "model_info": {
                    "file_size_mb": 4.75,
                    "ifc_schema": "IFC4X1"
                }
            }
        ]
        
        processor = BatchProcessor()
        report = processor.generate_summary_report(results)
        
        # Check file details section exists and is formatted correctly
        assert "File Details:" in report
        lines = report.split('\n')
        
        # Find the file details table
        in_details = False
        header_found = False
        data_found = False
        
        for line in lines:
            if "File Details:" in line:
                in_details = True
                continue
            elif in_details:
                if "File" in line and "Walls" in line and "Elements" in line:
                    header_found = True
                elif "very_long_filename_test" in line[:24]:  # Should be truncated
                    data_found = True
                    # Check data formatting
                    assert "25" in line  # Wall count
                    assert "50" in line  # Total elements (25+10+15)
                    assert "4.75" in line  # File size
                    assert "IFC4X" in line  # Schema (truncated)
        
        assert header_found
        assert data_found