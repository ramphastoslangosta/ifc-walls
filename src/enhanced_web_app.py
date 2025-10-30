"""
Enhanced web application for IFC Walls analysis with advanced features.

This module provides an enhanced Flask web application with comprehensive
analysis capabilities including geometric analysis, comparison tools,
trend analysis, and quality reporting.
"""

import os
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
import uuid

from flask import Flask, request, jsonify, render_template, send_file, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
import structlog

from core.enhanced_ifc_extractor import EnhancedIFCExtractor, ElementInfo
from core.geometric_analyzer import GeometricAnalyzer, GeometricAnalysisResult
from core.comparison_engine import ComparisonEngine, ComparisonResult
from core.trend_analyzer import TrendAnalyzer, ProjectData, TrendAnalysisResult
from core.quality_reporter import QualityReporter, QualityAssessment, QualityReport
from security import (
    SecureFileHandlingExtension, validate_and_save_upload, 
    create_secure_result_file, get_storage_statistics
)

logger = structlog.get_logger()


class EnhancedIFCAnalysisApp:
    """Enhanced IFC analysis web application."""
    
    def __init__(self, config=None):
        """Initialize enhanced web application."""
        self.app = Flask(__name__)
        
        # Configure app
        if config:
            self.app.config.from_object(config)
        else:
            self.app.config.from_envvar('IFC_WALLS_CONFIG', silent=True)
        
        # Set default config if not provided
        self._set_default_config()
        
        # Initialize security
        self.secure_files = SecureFileHandlingExtension(self.app)
        
        # Initialize analysis engines
        self.ifc_extractor = EnhancedIFCExtractor(enable_geometry=True)
        self.geometric_analyzer = GeometricAnalyzer()
        self.comparison_engine = ComparisonEngine(enable_geometry=True)
        self.trend_analyzer = TrendAnalyzer()
        self.quality_reporter = QualityReporter()
        
        # Analysis cache
        self.analysis_cache = {}  # file_id -> analysis results
        self.project_cache = {}   # project_id -> ProjectData
        
        # Setup routes
        self._setup_routes()
        
        logger.info("Enhanced IFC Analysis App initialized")
    
    def _set_default_config(self):
        """Set default configuration values."""
        defaults = {
            'SECRET_KEY': 'dev-secret-key-change-in-production',
            'UPLOAD_FOLDER': 'uploads',
            'RESULTS_FOLDER': 'results',
            'TEMP_FOLDER': 'temp',
            'QUARANTINE_FOLDER': 'quarantine',
            'MAX_CONTENT_LENGTH': 100 * 1024 * 1024,  # 100MB
            'ALLOWED_EXTENSIONS': {'.ifc'},
            'FILE_RETENTION_DAYS': 7,
            'FILE_CLEANUP_INTERVAL': 3600,
            'TEMP_FILE_RETENTION_HOURS': 24
        }
        
        for key, value in defaults.items():
            if key not in self.app.config:
                self.app.config[key] = value
    
    def _setup_routes(self):
        """Set up all application routes."""
        
        # Basic routes
        @self.app.route('/')
        def index():
            """Main dashboard page."""
            try:
                stats = get_storage_statistics()
                recent_analyses = self._get_recent_analyses()
                
                return render_template('enhanced_dashboard.html',
                                     storage_stats=stats,
                                     recent_analyses=recent_analyses)
            except Exception as e:
                logger.error(f"Error loading dashboard: {str(e)}")
                return render_template('error.html', error=str(e)), 500
        
        @self.app.route('/upload', methods=['GET', 'POST'])
        def upload_file():
            """Enhanced file upload with immediate analysis options."""
            if request.method == 'GET':
                return render_template('enhanced_upload.html')
            
            try:
                if 'file' not in request.files:
                    return jsonify({'error': 'No file uploaded'}), 400
                
                file = request.files['file']
                if file.filename == '':
                    return jsonify({'error': 'No file selected'}), 400
                
                # Get analysis options from form
                analysis_options = {
                    'geometric_analysis': request.form.get('geometric_analysis') == 'on',
                    'quality_assessment': request.form.get('quality_assessment') == 'on',
                    'extract_all_elements': request.form.get('extract_all_elements') == 'on'
                }
                
                # Project metadata
                project_metadata = {
                    'project_name': request.form.get('project_name', file.filename),
                    'project_type': request.form.get('project_type', 'unknown'),
                    'project_size': request.form.get('project_size', 'unknown'),
                    'design_phase': request.form.get('design_phase', 'unknown')
                }
                
                # Validate and save file
                file_info = validate_and_save_upload(file)
                
                # Perform immediate analysis if requested
                analysis_result = None
                if any(analysis_options.values()):
                    analysis_result = self._perform_analysis(file_info, analysis_options, project_metadata)
                
                response_data = {
                    'success': True,
                    'file_info': file_info,
                    'analysis_result': analysis_result
                }
                
                if request.headers.get('Content-Type') == 'application/json':
                    return jsonify(response_data)
                else:
                    return redirect(url_for('analysis_result', file_id=file_info['file_id']))
                    
            except Exception as e:
                logger.error(f"Error uploading file: {str(e)}")
                error_response = {'error': str(e)}
                
                if request.headers.get('Content-Type') == 'application/json':
                    return jsonify(error_response), 500
                else:
                    flash(f'Upload failed: {str(e)}', 'error')
                    return redirect(url_for('upload_file'))
        
        # Enhanced analysis endpoints
        @self.app.route('/api/analyze/<file_id>', methods=['POST'])
        def analyze_file(file_id):
            """Perform comprehensive analysis on uploaded file."""
            try:
                options = request.get_json() or {}
                
                # Get file info
                from security import get_file_handler
                file_handler = get_file_handler()
                file_info = file_handler.get_file_info(file_id)
                
                if not file_info:
                    return jsonify({'error': 'File not found'}), 404
                
                # Perform analysis
                result = self._perform_comprehensive_analysis(file_info, options)
                
                return jsonify({
                    'success': True,
                    'analysis_id': result['analysis_id'],
                    'results': result
                })
                
            except Exception as e:
                logger.error(f"Error analyzing file {file_id}: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/elements/<file_id>')
        def get_elements(file_id):
            """Get all elements from IFC file with filtering options."""
            try:
                # Get query parameters
                element_type = request.args.get('type')
                limit = request.args.get('limit', type=int)
                include_geometry = request.args.get('geometry', 'false').lower() == 'true'
                
                # Load and extract elements
                elements = self._get_cached_elements(file_id)
                if elements is None:
                    elements = self._extract_elements(file_id)
                
                # Filter by type if specified
                if element_type and element_type in elements:
                    filtered_elements = {element_type: elements[element_type]}
                else:
                    filtered_elements = elements
                
                # Apply limit
                if limit:
                    for elem_type in filtered_elements:
                        filtered_elements[elem_type] = filtered_elements[elem_type][:limit]
                
                # Convert to JSON-serializable format
                result = self._serialize_elements(filtered_elements, include_geometry)
                
                return jsonify({
                    'success': True,
                    'elements': result,
                    'total_count': sum(len(elem_list) for elem_list in filtered_elements.values())
                })
                
            except Exception as e:
                logger.error(f"Error getting elements for {file_id}: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/geometric-analysis/<file_id>')
        def geometric_analysis(file_id):
            """Perform geometric analysis on file elements."""
            try:
                # Check cache first
                if file_id in self.analysis_cache and 'geometric' in self.analysis_cache[file_id]:
                    result = self.analysis_cache[file_id]['geometric']
                else:
                    elements = self._get_cached_elements(file_id)
                    if elements is None:
                        elements = self._extract_elements(file_id)
                    
                    result = self.geometric_analyzer.analyze_elements(elements)
                    
                    # Cache result
                    if file_id not in self.analysis_cache:
                        self.analysis_cache[file_id] = {}
                    self.analysis_cache[file_id]['geometric'] = result
                
                # Convert to JSON-serializable format
                serialized_result = self._serialize_geometric_analysis(result)
                
                return jsonify({
                    'success': True,
                    'analysis': serialized_result
                })
                
            except Exception as e:
                logger.error(f"Error in geometric analysis for {file_id}: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/compare', methods=['POST'])
        def compare_files():
            """Compare two or more IFC files."""
            try:
                data = request.get_json()
                file_ids = data.get('file_ids', [])
                
                if len(file_ids) < 2:
                    return jsonify({'error': 'At least 2 files required for comparison'}), 400
                
                if len(file_ids) == 2:
                    # Single comparison
                    result = self._compare_two_files(file_ids[0], file_ids[1])
                    return jsonify({
                        'success': True,
                        'comparison_type': 'single',
                        'result': self._serialize_comparison_result(result)
                    })
                else:
                    # Multiple comparisons
                    results = self._compare_multiple_files(file_ids)
                    return jsonify({
                        'success': True,
                        'comparison_type': 'multiple',
                        'results': {k: self._serialize_comparison_result(v) for k, v in results.items()}
                    })
                    
            except Exception as e:
                logger.error(f"Error comparing files: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/trends/analyze', methods=['POST'])
        def analyze_trends():
            """Perform trend analysis across multiple projects."""
            try:
                data = request.get_json()
                project_ids = data.get('project_ids', [])
                
                if len(project_ids) < 3:
                    return jsonify({'error': 'At least 3 projects required for trend analysis'}), 400
                
                # Prepare project data
                projects = []
                for project_id in project_ids:
                    if project_id in self.project_cache:
                        projects.append(self.project_cache[project_id])
                    else:
                        # Try to create project data from cached analysis
                        project_data = self._create_project_data_from_cache(project_id)
                        if project_data:
                            projects.append(project_data)
                            self.project_cache[project_id] = project_data
                
                if len(projects) < 3:
                    return jsonify({'error': 'Insufficient project data for trend analysis'}), 400
                
                # Perform trend analysis
                self.trend_analyzer.add_projects(projects)
                result = self.trend_analyzer.analyze_trends()
                
                # Serialize result
                serialized_result = self._serialize_trend_analysis(result)
                
                return jsonify({
                    'success': True,
                    'trend_analysis': serialized_result
                })
                
            except Exception as e:
                logger.error(f"Error in trend analysis: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/quality/assess/<file_id>')
        def assess_quality(file_id):
            """Perform quality assessment on a project."""
            try:
                # Get or create project data
                project_data = self._get_project_data(file_id)
                if not project_data:
                    return jsonify({'error': 'Could not create project data'}), 400
                
                # Get geometric analysis if available
                geometric_analysis = None
                if file_id in self.analysis_cache and 'geometric' in self.analysis_cache[file_id]:
                    geometric_analysis = self.analysis_cache[file_id]['geometric']
                
                # Perform quality assessment
                assessment = self.quality_reporter.assess_project_quality(
                    project_data, geometric_analysis
                )
                
                # Serialize result
                serialized_assessment = self._serialize_quality_assessment(assessment)
                
                return jsonify({
                    'success': True,
                    'quality_assessment': serialized_assessment
                })
                
            except Exception as e:
                logger.error(f"Error in quality assessment for {file_id}: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/quality/report', methods=['POST'])
        def generate_quality_report():
            """Generate comprehensive quality report."""
            try:
                data = request.get_json()
                project_ids = data.get('project_ids', [])
                report_type = data.get('report_type', 'standard')
                
                if not project_ids:
                    return jsonify({'error': 'No projects specified'}), 400
                
                # Perform quality assessments
                assessments = []
                for project_id in project_ids:
                    project_data = self._get_project_data(project_id)
                    if project_data:
                        geometric_analysis = None
                        if project_id in self.analysis_cache and 'geometric' in self.analysis_cache[project_id]:
                            geometric_analysis = self.analysis_cache[project_id]['geometric']
                        
                        assessment = self.quality_reporter.assess_project_quality(
                            project_data, geometric_analysis
                        )
                        assessments.append(assessment)
                
                if not assessments:
                    return jsonify({'error': 'No valid projects for quality report'}), 400
                
                # Generate report
                report = self.quality_reporter.generate_quality_report(
                    assessments, report_type=report_type
                )
                
                # Save report
                report_path = Path(self.app.config['RESULTS_FOLDER']) / f"{report.report_id}.html"
                if report.html_content:
                    with open(report_path, 'w', encoding='utf-8') as f:
                        f.write(report.html_content)
                
                # Serialize result
                serialized_report = self._serialize_quality_report(report)
                
                return jsonify({
                    'success': True,
                    'report': serialized_report,
                    'download_url': url_for('download_report', report_id=report.report_id)
                })
                
            except Exception as e:
                logger.error(f"Error generating quality report: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        # Utility endpoints
        @self.app.route('/api/projects')
        def list_projects():
            """List all available projects."""
            try:
                projects = []
                for project_id, project_data in self.project_cache.items():
                    projects.append({
                        'project_id': project_id,
                        'project_name': project_data.project_name,
                        'project_type': project_data.project_type,
                        'analysis_date': project_data.analysis_date.isoformat(),
                        'element_count': sum(project_data.element_counts.values())
                    })
                
                return jsonify({
                    'success': True,
                    'projects': projects
                })
                
            except Exception as e:
                logger.error(f"Error listing projects: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/statistics')
        def get_statistics():
            """Get application statistics."""
            try:
                storage_stats = get_storage_statistics()
                
                app_stats = {
                    'cached_analyses': len(self.analysis_cache),
                    'cached_projects': len(self.project_cache),
                    'storage': storage_stats
                }
                
                return jsonify({
                    'success': True,
                    'statistics': app_stats
                })
                
            except Exception as e:
                logger.error(f"Error getting statistics: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        # Download endpoints
        @self.app.route('/download/report/<report_id>')
        def download_report(report_id):
            """Download quality report."""
            try:
                report_path = Path(self.app.config['RESULTS_FOLDER']) / f"{report_id}.html"
                if report_path.exists():
                    return send_file(str(report_path), as_attachment=True)
                else:
                    return jsonify({'error': 'Report not found'}), 404
                    
            except Exception as e:
                logger.error(f"Error downloading report {report_id}: {str(e)}")
                return jsonify({'error': str(e)}), 500
        
        # Error handlers
        @self.app.errorhandler(404)
        def not_found_error(error):
            return render_template('error.html', 
                                 error='Page not found',
                                 error_code=404), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            return render_template('error.html',
                                 error='Internal server error',
                                 error_code=500), 500
    
    def _perform_analysis(self, file_info: Dict, options: Dict, metadata: Dict) -> Optional[Dict]:
        """Perform immediate analysis on uploaded file."""
        try:
            file_id = file_info['file_id']
            results = {}
            
            # Load IFC model
            file_path = Path(file_info['file_path'])
            if not self.ifc_extractor.load_model(file_path):
                return None
            
            # Extract elements if requested
            if options.get('extract_all_elements'):
                elements = self.ifc_extractor.extract_all_elements()
                self.analysis_cache[file_id] = {'elements': elements}
                results['elements'] = {
                    'total_count': sum(len(elem_list) for elem_list in elements.values()),
                    'types': list(elements.keys())
                }
            
            # Geometric analysis if requested
            if options.get('geometric_analysis'):
                if 'elements' not in self.analysis_cache.get(file_id, {}):
                    elements = self.ifc_extractor.extract_all_elements()
                    if file_id not in self.analysis_cache:
                        self.analysis_cache[file_id] = {}
                    self.analysis_cache[file_id]['elements'] = elements
                
                geometric_result = self.geometric_analyzer.analyze_elements(
                    self.analysis_cache[file_id]['elements']
                )
                self.analysis_cache[file_id]['geometric'] = geometric_result
                results['geometric_analysis'] = {
                    'analyzed_elements': geometric_result.analyzed_elements,
                    'validation_issues': len(geometric_result.validation_issues),
                    'clashes': len(geometric_result.clashes),
                    'quality_score': geometric_result.quality_metrics.get('overall_quality_score', 0)
                }
            
            # Quality assessment if requested
            if options.get('quality_assessment'):
                project_data = self._create_project_data(file_info, metadata)
                geometric_analysis = self.analysis_cache.get(file_id, {}).get('geometric')
                
                assessment = self.quality_reporter.assess_project_quality(
                    project_data, geometric_analysis
                )
                results['quality_assessment'] = {
                    'overall_score': assessment.overall_score,
                    'grade': assessment.grade,
                    'critical_issues': len(assessment.critical_issues)
                }
                
                # Cache project data
                self.project_cache[file_id] = project_data
            
            return results
            
        except Exception as e:
            logger.error(f"Error performing analysis: {str(e)}")
            return None
    
    def _perform_comprehensive_analysis(self, file_info: Dict, options: Dict) -> Dict:
        """Perform comprehensive analysis with all available tools."""
        file_id = file_info['file_id']
        analysis_id = str(uuid.uuid4())
        
        # Load model and extract elements
        file_path = Path(file_info['file_path'])
        if not self.ifc_extractor.load_model(file_path):
            raise ValueError("Failed to load IFC model")
        
        elements = self.ifc_extractor.extract_all_elements()
        
        # Geometric analysis
        geometric_result = self.geometric_analyzer.analyze_elements(elements)
        
        # Create project data for quality assessment
        project_data = ProjectData(
            project_id=file_id,
            project_name=file_info.get('original_name', 'Unknown'),
            file_path=str(file_path),
            analysis_date=datetime.now(),
            elements=elements,
            element_counts={elem_type: len(elem_list) for elem_type, elem_list in elements.items()},
            quality_metrics=geometric_result.quality_metrics,
            geometric_metrics=geometric_result.quality_metrics,
            geometric_analysis=geometric_result
        )
        
        # Quality assessment
        quality_assessment = self.quality_reporter.assess_project_quality(
            project_data, geometric_result
        )
        
        # Cache results
        self.analysis_cache[file_id] = {
            'elements': elements,
            'geometric': geometric_result,
            'quality': quality_assessment
        }
        self.project_cache[file_id] = project_data
        
        return {
            'analysis_id': analysis_id,
            'file_id': file_id,
            'elements_summary': {
                'total_count': sum(len(elem_list) for elem_list in elements.values()),
                'types': list(elements.keys())
            },
            'geometric_analysis': self._serialize_geometric_analysis(geometric_result),
            'quality_assessment': self._serialize_quality_assessment(quality_assessment)
        }
    
    def _get_cached_elements(self, file_id: str) -> Optional[Dict]:
        """Get cached elements for a file."""
        return self.analysis_cache.get(file_id, {}).get('elements')
    
    def _extract_elements(self, file_id: str) -> Dict:
        """Extract elements from IFC file."""
        from security import get_file_handler
        file_handler = get_file_handler()
        file_info = file_handler.get_file_info(file_id)
        
        if not file_info:
            raise ValueError("File not found")
        
        file_path = Path(file_info['file_path'])
        if not self.ifc_extractor.load_model(file_path):
            raise ValueError("Failed to load IFC model")
        
        elements = self.ifc_extractor.extract_all_elements()
        
        # Cache elements
        if file_id not in self.analysis_cache:
            self.analysis_cache[file_id] = {}
        self.analysis_cache[file_id]['elements'] = elements
        
        return elements
    
    def _compare_two_files(self, file_id1: str, file_id2: str) -> ComparisonResult:
        """Compare two IFC files."""
        from security import get_file_handler
        file_handler = get_file_handler()
        
        file_info1 = file_handler.get_file_info(file_id1)
        file_info2 = file_handler.get_file_info(file_id2)
        
        if not file_info1 or not file_info2:
            raise ValueError("One or both files not found")
        
        return self.comparison_engine.compare_files(
            file_info1['file_path'],
            file_info2['file_path']
        )
    
    def _compare_multiple_files(self, file_ids: List[str]) -> Dict:
        """Compare multiple IFC files."""
        from security import get_file_handler
        file_handler = get_file_handler()
        
        file_paths = []
        for file_id in file_ids:
            file_info = file_handler.get_file_info(file_id)
            if file_info:
                file_paths.append(file_info['file_path'])
        
        if len(file_paths) < len(file_ids):
            raise ValueError("Some files not found")
        
        return self.comparison_engine.compare_multiple_files(file_paths)
    
    def _get_project_data(self, project_id: str) -> Optional[ProjectData]:
        """Get or create project data."""
        if project_id in self.project_cache:
            return self.project_cache[project_id]
        
        # Try to create from cached analysis
        return self._create_project_data_from_cache(project_id)
    
    def _create_project_data(self, file_info: Dict, metadata: Dict) -> ProjectData:
        """Create project data from file info and metadata."""
        file_id = file_info['file_id']
        
        # Get elements from cache or extract
        elements = self._get_cached_elements(file_id)
        if elements is None:
            elements = self._extract_elements(file_id)
        
        return ProjectData(
            project_id=file_id,
            project_name=metadata.get('project_name', file_info.get('original_name', 'Unknown')),
            file_path=file_info['file_path'],
            analysis_date=datetime.now(),
            project_type=metadata.get('project_type', 'unknown'),
            project_size=metadata.get('project_size', 'unknown'),
            design_phase=metadata.get('design_phase', 'unknown'),
            elements=elements,
            element_counts={elem_type: len(elem_list) for elem_type, elem_list in elements.items()}
        )
    
    def _create_project_data_from_cache(self, project_id: str) -> Optional[ProjectData]:
        """Create project data from cached analysis results."""
        if project_id not in self.analysis_cache:
            return None
        
        cache = self.analysis_cache[project_id]
        elements = cache.get('elements', {})
        
        if not elements:
            return None
        
        from security import get_file_handler
        file_handler = get_file_handler()
        file_info = file_handler.get_file_info(project_id)
        
        if not file_info:
            return None
        
        geometric_analysis = cache.get('geometric')
        quality_metrics = geometric_analysis.quality_metrics if geometric_analysis else {}
        
        return ProjectData(
            project_id=project_id,
            project_name=file_info.get('original_name', 'Unknown'),
            file_path=file_info['file_path'],
            analysis_date=datetime.now(),
            elements=elements,
            element_counts={elem_type: len(elem_list) for elem_type, elem_list in elements.items()},
            quality_metrics=quality_metrics,
            geometric_analysis=geometric_analysis
        )
    
    def _get_recent_analyses(self) -> List[Dict]:
        """Get recent analysis results for dashboard."""
        recent = []
        for file_id, cache in list(self.analysis_cache.items())[-10:]:  # Last 10
            from security import get_file_handler
            file_handler = get_file_handler()
            file_info = file_handler.get_file_info(file_id)
            
            if file_info:
                analysis_info = {
                    'file_id': file_id,
                    'filename': file_info.get('original_name', 'Unknown'),
                    'upload_date': file_info.get('timestamp', datetime.now()).isoformat(),
                    'has_geometric': 'geometric' in cache,
                    'has_quality': 'quality' in cache,
                    'element_count': sum(len(elem_list) for elem_list in cache.get('elements', {}).values())
                }
                recent.append(analysis_info)
        
        return recent
    
    # Serialization methods for JSON responses
    def _serialize_elements(self, elements: Dict, include_geometry: bool = False) -> Dict:
        """Serialize elements for JSON response."""
        result = {}
        for elem_type, elem_list in elements.items():
            serialized_elements = []
            for element in elem_list:
                elem_data = {
                    'guid': element.guid,
                    'name': element.name,
                    'description': element.description,
                    'element_type': element.element_type,
                    'ifc_type': element.ifc_type,
                    'material': element.material,
                    'properties': element.properties
                }
                
                if include_geometry and element.geometry.center_point:
                    elem_data['geometry'] = {
                        'center_point': element.geometry.center_point,
                        'width': element.geometry.width,
                        'height': element.geometry.height,
                        'depth': element.geometry.depth,
                        'volume': element.geometry.volume,
                        'area': element.geometry.area
                    }
                
                serialized_elements.append(elem_data)
            
            result[elem_type] = serialized_elements
        
        return result
    
    def _serialize_geometric_analysis(self, result: GeometricAnalysisResult) -> Dict:
        """Serialize geometric analysis result."""
        return {
            'total_elements': result.total_elements,
            'analyzed_elements': result.analyzed_elements,
            'validation_issues': [
                {
                    'element_guid': issue.element_guid,
                    'issue_type': issue.issue_type,
                    'severity': issue.severity,
                    'description': issue.description,
                    'suggested_fix': issue.suggested_fix
                }
                for issue in result.validation_issues
            ],
            'clashes': [
                {
                    'element1_guid': clash.element1_guid,
                    'element2_guid': clash.element2_guid,
                    'element1_type': clash.element1_type,
                    'element2_type': clash.element2_type,
                    'clash_type': clash.clash_type,
                    'severity': clash.severity,
                    'distance': clash.distance,
                    'overlap_volume': clash.overlap_volume,
                    'description': clash.description
                }
                for clash in result.clashes
            ],
            'quality_metrics': result.quality_metrics,
            'statistics': result.statistics
        }
    
    def _serialize_comparison_result(self, result: ComparisonResult) -> Dict:
        """Serialize comparison result."""
        return {
            'summary': {
                'file1_path': result.summary.file1_path,
                'file2_path': result.summary.file2_path,
                'total_elements_file1': result.summary.total_elements_file1,
                'total_elements_file2': result.summary.total_elements_file2,
                'added_elements': result.summary.added_elements,
                'removed_elements': result.summary.removed_elements,
                'modified_elements': result.summary.modified_elements,
                'unchanged_elements': result.summary.unchanged_elements,
                'similarity_score': result.summary.similarity_score,
                'change_ratio': result.summary.change_ratio
            },
            'element_changes': [
                {
                    'element_guid': change.element_guid,
                    'change_type': change.change_type.value,
                    'element_type': change.element_type,
                    'significance': change.significance,
                    'impact_score': change.impact_score,
                    'property_changes': len(change.property_changes),
                    'geometric_changes': len(change.geometric_changes)
                }
                for change in result.element_changes[:100]  # Limit for performance
            ],
            'recommendations': result.recommendations
        }
    
    def _serialize_trend_analysis(self, result: TrendAnalysisResult) -> Dict:
        """Serialize trend analysis result."""
        return {
            'total_projects': result.total_projects,
            'analyzed_projects': result.analyzed_projects,
            'trends': [
                {
                    'pattern_type': trend.pattern_type,
                    'description': trend.description,
                    'confidence': trend.confidence,
                    'strength': trend.strength,
                    'trend_direction': trend.trend_direction,
                    'correlation': trend.correlation,
                    'p_value': trend.p_value
                }
                for trend in result.trends
            ],
            'correlations': result.correlations,
            'outliers': result.outliers,
            'recommendations': result.recommendations,
            'summary_stats': result.summary_stats
        }
    
    def _serialize_quality_assessment(self, assessment: QualityAssessment) -> Dict:
        """Serialize quality assessment."""
        return {
            'project_id': assessment.project_id,
            'project_name': assessment.project_name,
            'assessment_date': assessment.assessment_date.isoformat(),
            'overall_score': assessment.overall_score,
            'weighted_score': assessment.weighted_score,
            'grade': assessment.grade,
            'category_scores': assessment.category_scores,
            'critical_issues': assessment.critical_issues,
            'warnings': assessment.warnings,
            'recommendations': assessment.recommendations,
            'metrics': [
                {
                    'name': metric.name,
                    'description': metric.description,
                    'score': metric.score,
                    'category': metric.category
                }
                for metric in assessment.metrics
            ]
        }
    
    def _serialize_quality_report(self, report: QualityReport) -> Dict:
        """Serialize quality report (excluding HTML content)."""
        return {
            'report_id': report.report_id,
            'report_title': report.report_title,
            'generation_date': report.generation_date.isoformat(),
            'report_type': report.report_type,
            'summary_stats': report.summary_stats,
            'assessment_count': len(report.assessments),
            'charts_available': len(report.charts) > 0
        }
    
    def run(self, host='127.0.0.1', port=5000, debug=False):
        """Run the enhanced web application."""
        self.app.run(host=host, port=port, debug=debug)


def create_app(config=None):
    """Create and configure the enhanced Flask application."""
    app_instance = EnhancedIFCAnalysisApp(config)
    return app_instance.app


if __name__ == '__main__':
    app = EnhancedIFCAnalysisApp()
    app.run(debug=True)