"""
Integration tests for Flask web application endpoints.
"""

import pytest
import json
import io
from pathlib import Path
from unittest.mock import patch, Mock
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from web_app import app


class TestWebAppRoutes:
    """Test cases for web application routes."""
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_index_route(self, flask_client):
        """Test main index page."""
        response = flask_client.get('/')
        
        assert response.status_code == 200
        assert b'IFC' in response.data  # Should contain IFC-related content
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_upload_no_file(self, flask_client):
        """Test upload with no file selected."""
        response = flask_client.post('/upload', data={})
        
        assert response.status_code == 302  # Redirect
        # Should redirect to index with error message
        
        # Follow redirect and check for error message
        response = flask_client.post('/upload', data={}, follow_redirects=True)
        assert b'No file selected' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_upload_invalid_file_type(self, flask_client):
        """Test upload with invalid file type."""
        data = {
            'file': (io.BytesIO(b'fake content'), 'test.txt')
        }
        
        response = flask_client.post('/upload', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Invalid file type' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    def test_upload_valid_ifc_file(self, mock_extractor_class, flask_client, sample_wall_info):
        """Test successful IFC file upload."""
        # Setup mock
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = [sample_wall_info]
        mock_extractor.get_building_elements_summary.return_value = {"IfcWall": 1}
        mock_extractor.get_model_info.return_value = {"project_name": "Test"}
        mock_extractor_class.return_value = mock_extractor
        
        # Create mock IFC file
        ifc_content = b"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('test.ifc','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('1ABC123',$,'Test Project',$,$,$,$,$,$);
#2=IFCWALL('2DEF456',$,'Test Wall',$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;"""
        
        data = {
            'file': (io.BytesIO(ifc_content), 'test.ifc')
        }
        
        response = flask_client.post('/upload', data=data)
        
        assert response.status_code == 302  # Redirect to analysis page
        assert b'/analyze/' in response.location.encode()
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_upload_file_too_large(self, flask_client):
        """Test upload with file too large."""
        # Create large content (simulate large file)
        large_content = b'x' * (101 * 1024 * 1024)  # 101MB
        
        data = {
            'file': (io.BytesIO(large_content), 'large.ifc')
        }
        
        response = flask_client.post('/upload', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'File too large' in response.data or response.status_code == 413
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    def test_analyze_file_route(self, mock_extractor_class, flask_client, multiple_wall_info, 
                               sample_building_summary, sample_model_info):
        """Test file analysis route."""
        # Setup mock
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor.get_building_elements_summary.return_value = sample_building_summary
        mock_extractor.get_model_info.return_value = sample_model_info
        mock_extractor_class.return_value = mock_extractor
        
        # Mock file existence
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/analyze/test_file.ifc')
        
        assert response.status_code == 200
        assert b'Test Building Project' in response.data  # Model info
        assert b'Exterior Wall' in response.data  # Wall data
        assert b'Brick' in response.data  # Material info
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_analyze_nonexistent_file(self, flask_client):
        """Test analyzing non-existent file."""
        response = flask_client.get('/analyze/nonexistent.ifc', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'File not found' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    def test_analyze_file_with_error(self, mock_extractor_class, flask_client):
        """Test file analysis with processing error."""
        mock_extractor_class.side_effect = Exception("Processing error")
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/analyze/error_file.ifc', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Error analyzing file' in response.data
    
    @pytest.mark.integration
    @pytest.mark.api
    @patch('web_app.IFCExtractor')
    def test_api_analyze_endpoint(self, mock_extractor_class, flask_client, multiple_wall_info,
                                 sample_building_summary, sample_model_info):
        """Test API analysis endpoint."""
        # Setup mock
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor.get_building_elements_summary.return_value = sample_building_summary
        mock_extractor.get_model_info.return_value = sample_model_info
        mock_extractor_class.return_value = mock_extractor
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/api/analyze/test_file.ifc')
        
        assert response.status_code == 200
        assert response.content_type == 'application/json'
        
        data = json.loads(response.data)
        
        assert 'model_info' in data
        assert 'building_elements' in data
        assert 'walls' in data
        assert 'statistics' in data
        
        # Check walls data structure
        assert len(data['walls']) == 3
        assert data['walls'][0]['global_id'] == "1ABC123456789012345678901234"
        
        # Check statistics
        assert data['statistics']['total_walls'] == 3
        assert data['statistics']['walls_with_material'] == 2
    
    @pytest.mark.integration
    @pytest.mark.api
    def test_api_analyze_nonexistent_file(self, flask_client):
        """Test API endpoint with non-existent file."""
        response = flask_client.get('/api/analyze/nonexistent.ifc')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
        assert data['error'] == 'File not found'
    
    @pytest.mark.integration
    @pytest.mark.api
    @patch('web_app.IFCExtractor')
    def test_api_analyze_with_error(self, mock_extractor_class, flask_client):
        """Test API endpoint with processing error."""
        mock_extractor_class.side_effect = Exception("API processing error")
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/api/analyze/error_file.ifc')
        
        assert response.status_code == 500
        data = json.loads(response.data)
        assert 'error' in data
        assert data['error'] == "API processing error"
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    @patch('web_app.CSVExporter')
    def test_export_csv(self, mock_csv_exporter, mock_extractor_class, flask_client, multiple_wall_info):
        """Test CSV export functionality."""
        # Setup mocks
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor_class.return_value = mock_extractor
        
        mock_csv_exporter.export_walls_csv.return_value = None
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            with patch('web_app.send_file') as mock_send_file:
                mock_send_file.return_value = "CSV file content"
                
                response = flask_client.get('/export/test_file.ifc/csv')
        
        assert response.status_code == 200
        mock_csv_exporter.export_walls_csv.assert_called_once()
        mock_send_file.assert_called_once()
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    @patch('web_app.OutputFormatter')
    def test_export_json(self, mock_formatter, mock_extractor_class, flask_client, multiple_wall_info):
        """Test JSON export functionality."""
        # Setup mocks
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor_class.return_value = mock_extractor
        
        mock_formatter.format_detailed_walls_json.return_value = '{"walls": []}'
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            with patch('web_app.send_file') as mock_send_file:
                mock_send_file.return_value = "JSON file content"
                
                with patch('builtins.open', create=True) as mock_open:
                    response = flask_client.get('/export/test_file.ifc/json')
        
        assert response.status_code == 200
        mock_formatter.format_detailed_walls_json.assert_called_once()
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    @patch('web_app.ReportGenerator')
    def test_export_report(self, mock_report_gen, mock_extractor_class, flask_client, multiple_wall_info,
                          sample_building_summary, sample_model_info):
        """Test report export functionality."""
        # Setup mocks
        mock_extractor = Mock()
        mock_extractor.get_detailed_wall_info.return_value = multiple_wall_info
        mock_extractor.get_building_elements_summary.return_value = sample_building_summary
        mock_extractor.get_model_info.return_value = sample_model_info
        mock_extractor_class.return_value = mock_extractor
        
        mock_report_gen.generate_comprehensive_report.return_value = "Comprehensive Report Content"
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            with patch('web_app.send_file') as mock_send_file:
                mock_send_file.return_value = "Report file content"
                
                with patch('builtins.open', create=True) as mock_open:
                    response = flask_client.get('/export/test_file.ifc/report')
        
        assert response.status_code == 200
        mock_report_gen.generate_comprehensive_report.assert_called_once()
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_export_invalid_format(self, flask_client):
        """Test export with invalid format."""
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/export/test_file.ifc/invalid_format')
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert data['error'] == 'Invalid export format'
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_export_nonexistent_file(self, flask_client):
        """Test export with non-existent file."""
        response = flask_client.get('/export/nonexistent.ifc/csv')
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
        assert data['error'] == 'File not found'
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_batch_upload_page(self, flask_client):
        """Test batch upload page."""
        response = flask_client.get('/batch')
        
        assert response.status_code == 200
        assert b'batch' in response.data.lower()  # Should contain batch-related content
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_batch_upload_no_files(self, flask_client):
        """Test batch upload with no files."""
        response = flask_client.post('/batch/upload', data={}, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'No files selected' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_batch_upload_mixed_files(self, flask_client):
        """Test batch upload with mixed valid and invalid files."""
        # Mock IFC file content
        ifc_content = b"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('test.ifc','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('1ABC123',$,'Test Project',$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;"""
        
        data = {
            'files': [
                (io.BytesIO(ifc_content), 'valid.ifc'),
                (io.BytesIO(b'invalid content'), 'invalid.txt')
            ]
        }
        
        response = flask_client.post('/batch/upload', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        # Should show success for valid file and error for invalid
        assert b'Successfully uploaded 1 files' in response.data
        assert b'Invalid file type' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.BatchProcessor')
    def test_batch_analyze_route(self, mock_batch_processor, flask_client):
        """Test batch analysis route."""
        # Setup mock
        mock_processor = Mock()
        mock_results = [
            {"success": True, "file_name": "file1.ifc", "wall_count": 5},
            {"success": True, "file_name": "file2.ifc", "wall_count": 8}
        ]
        mock_processor.process_files.return_value = mock_results
        mock_processor.generate_summary_report.return_value = "Batch Summary Report"
        mock_batch_processor.return_value = mock_processor
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/batch/analyze/file1.ifc,file2.ifc')
        
        assert response.status_code == 200
        assert b'file1.ifc' in response.data
        assert b'file2.ifc' in response.data
        assert b'Batch Summary Report' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_batch_analyze_no_valid_files(self, flask_client):
        """Test batch analysis with no valid files."""
        response = flask_client.get('/batch/analyze/nonexistent1.ifc,nonexistent2.ifc', 
                                  follow_redirects=True)
        
        assert response.status_code == 200
        assert b'No valid files found' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.BatchProcessor')
    def test_batch_analyze_with_error(self, mock_batch_processor, flask_client):
        """Test batch analysis with processing error."""
        mock_processor = Mock()
        mock_processor.process_files.side_effect = Exception("Batch processing error")
        mock_batch_processor.return_value = mock_processor
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            response = flask_client.get('/batch/analyze/file1.ifc', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Error processing batch' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_404_error_handler(self, flask_client):
        """Test 404 error handler."""
        response = flask_client.get('/nonexistent-route')
        
        assert response.status_code == 404
        assert b'Page not found' in response.data or b'404' in response.data
    
    @pytest.mark.integration
    @pytest.mark.web
    @patch('web_app.IFCExtractor')
    def test_500_error_handler(self, mock_extractor_class, flask_client):
        """Test 500 error handler."""
        # Force a server error by making the extractor raise an exception
        mock_extractor_class.side_effect = Exception("Internal server error")
        
        with patch('web_app.Path') as mock_path:
            mock_path.return_value.exists.return_value = True
            
            # This should trigger a 500 error during processing
            response = flask_client.get('/analyze/error_file.ifc')
        
        # The error should be caught and redirected with flash message
        # or handled by the error handler
        assert response.status_code in [302, 500]  # Either redirect or error page


class TestWebAppUtilityFunctions:
    """Test utility functions in the web app."""
    
    @pytest.mark.integration
    def test_allowed_file_function(self):
        """Test allowed_file utility function."""
        from web_app import allowed_file
        
        assert allowed_file('test.ifc') is True
        assert allowed_file('test.IFC') is True  # Case insensitive
        assert allowed_file('test.txt') is False
        assert allowed_file('building.ifc') is True
        assert allowed_file('') is False
    
    @pytest.mark.integration
    def test_get_file_size_mb(self, temp_ifc_file):
        """Test get_file_size_mb utility function."""
        from web_app import get_file_size_mb
        
        size = get_file_size_mb(temp_ifc_file)
        
        assert isinstance(size, float)
        assert size > 0  # File should have some size
    
    @pytest.mark.integration
    def test_get_wall_statistics(self, multiple_wall_info):
        """Test get_wall_statistics utility function."""
        from web_app import get_wall_statistics
        
        stats = get_wall_statistics(multiple_wall_info)
        
        assert stats['total'] == 3
        assert stats['with_names'] == 2  # Two walls have names
        assert stats['with_materials'] == 2  # Two walls have materials
        assert stats['with_openings'] == 2  # Two walls have openings
        
        # Check dimensions arrays
        assert 'dimensions' in stats
        assert len(stats['dimensions']['heights']) == 2  # Two walls have heights
        assert len(stats['dimensions']['widths']) == 2   # Two walls have widths
        assert len(stats['dimensions']['areas']) == 2    # Two walls have areas
    
    @pytest.mark.integration
    def test_get_wall_statistics_empty(self):
        """Test get_wall_statistics with empty list."""
        from web_app import get_wall_statistics
        
        stats = get_wall_statistics([])
        
        assert stats == {}
    
    @pytest.mark.integration
    def test_get_material_distribution(self, multiple_wall_info):
        """Test get_material_distribution utility function."""
        from web_app import get_material_distribution
        
        distribution = get_material_distribution(multiple_wall_info)
        
        assert len(distribution) == 2  # Two different materials
        
        # Should be sorted by count (descending)
        materials = {item['name']: item for item in distribution}
        
        assert 'Brick' in materials
        assert 'Drywall' in materials
        
        # Check structure
        brick_item = materials['Brick']
        assert brick_item['count'] == 1
        assert brick_item['percentage'] == pytest.approx(33.3, rel=0.1)  # 1/3 walls
        
        drywall_item = materials['Drywall']
        assert drywall_item['count'] == 1
        assert drywall_item['percentage'] == pytest.approx(33.3, rel=0.1)  # 1/3 walls
    
    @pytest.mark.integration
    def test_get_storey_distribution(self, multiple_wall_info):
        """Test get_storey_distribution utility function."""
        from web_app import get_storey_distribution
        
        distribution = get_storey_distribution(multiple_wall_info)
        
        assert len(distribution) == 1  # Only "Ground Floor" has walls
        
        ground_floor = distribution[0]
        assert ground_floor['name'] == 'Ground Floor'
        assert ground_floor['count'] == 2  # Two walls on ground floor
        assert ground_floor['percentage'] == pytest.approx(66.7, rel=0.1)  # 2/3 walls
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_security_file_upload_validation(self, flask_client):
        """Test security aspects of file upload."""
        # Test with malicious filename
        malicious_filenames = [
            '../../../etc/passwd.ifc',
            '..\\..\\windows\\system32\\config\\sam.ifc',
            'test<script>alert("xss")</script>.ifc'
        ]
        
        for filename in malicious_filenames:
            data = {
                'file': (io.BytesIO(b'fake content'), filename)
            }
            
            response = flask_client.post('/upload', data=data)
            
            # Should either reject or sanitize the filename
            assert response.status_code in [302, 400, 413]
            
            # If redirected, check that dangerous characters are handled
            if response.status_code == 302:
                # The filename should be sanitized by werkzeug's secure_filename
                assert '../' not in response.location
                assert '<script>' not in response.location
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_content_type_validation(self, flask_client):
        """Test content type validation for uploads."""
        # Test with correct extension but wrong content
        fake_ifc_content = b'This is not actually an IFC file'
        
        data = {
            'file': (io.BytesIO(fake_ifc_content), 'fake.ifc')
        }
        
        response = flask_client.post('/upload', data=data)
        
        # Should accept based on extension (content validation happens later)
        assert response.status_code == 302
    
    @pytest.mark.integration
    @pytest.mark.web
    def test_concurrent_uploads(self, flask_client):
        """Test handling of concurrent file uploads."""
        import threading
        import time
        
        results = []
        
        def upload_file(filename):
            ifc_content = b"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('""" + filename.encode() + b"""','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('1ABC123',$,'Test Project',$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;"""
            
            data = {
                'file': (io.BytesIO(ifc_content), filename)
            }
            
            response = flask_client.post('/upload', data=data)
            results.append(response.status_code)
        
        # Create multiple threads for concurrent uploads
        threads = []
        for i in range(3):
            thread = threading.Thread(target=upload_file, args=(f'concurrent_{i}.ifc',))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # All uploads should succeed (or at least not crash)
        assert len(results) == 3
        assert all(status in [200, 302] for status in results)