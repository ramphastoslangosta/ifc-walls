#!/usr/bin/env python3
"""
Database-Integrated Web Application for IFC Walls

This is the enhanced web application with:
- SQLite database integration
- User authentication and sessions
- Project management
- Analysis history tracking
- User preferences
- Export/import functionality
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from functools import wraps

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent))

from flask import (
    Flask, render_template, request, redirect, url_for, flash, session, 
    jsonify, make_response, send_file, abort
)
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash
import zipfile
import io

from database.models import db, init_database
from database.services import (
    UserService, ProjectService, FileService, AnalysisService, 
    PreferencesService, ExportService
)
from database.export_import import DataExporter, DataImporter

# Core IFC processing imports
from ifc_extractor import IFCExtractor
from formatters import OutputFormatter, CSVExporter, ReportGenerator

logger = logging.getLogger(__name__)

def create_database_app(config=None):
    """Create Flask application with database integration"""
    # Set template folder to be relative to project root, not src directory
    template_dir = str(Path(__file__).parent.parent / 'templates')
    app = Flask(__name__, template_folder=template_dir)
    
    # Configuration
    if config:
        app.config.update(config)
    else:
        app.config.update({
            'SECRET_KEY': os.environ.get('SECRET_KEY', 'dev-secret-change-in-production'),
            'SQLALCHEMY_DATABASE_URI': os.environ.get('DATABASE_URL', f'sqlite:///{Path(__file__).parent.parent / "ifc_walls.db"}'),
            'SQLALCHEMY_TRACK_MODIFICATIONS': False,
            'UPLOAD_FOLDER': 'database_uploads',
            'MAX_CONTENT_LENGTH': 100 * 1024 * 1024,  # 100MB max file size
            'PERMANENT_SESSION_LIFETIME': timedelta(hours=2)
        })
    
    # Initialize database
    init_database(app)
    
    # Create directories
    Path(app.config['UPLOAD_FOLDER']).mkdir(exist_ok=True)
    Path('exports').mkdir(exist_ok=True)
    
    # Authentication decorator
    def login_required(f):
        """Decorator for routes requiring authentication"""
        from functools import wraps
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated_function
    
    def get_current_user():
        """Get current user from session"""
        if 'user_id' in session:
            return UserService.get_user(session['user_id'])
        return None
    
    def _create_analysis(ifc_file, user, analysis_type, extractor):
        """Helper function to create analysis from IFC file"""
        start_time = datetime.now()
        
        # Perform analysis
        if analysis_type == 'walls_only':
            walls = extractor.get_detailed_wall_info()
            results = {'walls': [wall.to_dict() for wall in walls]}
            statistics = OutputFormatter.calculate_wall_statistics(walls)
            building_elements = {'IfcWall': len(walls)}
        else:
            # Comprehensive analysis
            walls = extractor.get_detailed_wall_info()
            building_summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            
            results = {'walls': [wall.to_dict() for wall in walls]}
            statistics = OutputFormatter.calculate_wall_statistics(walls)
            building_elements = building_summary
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Save analysis to database
        analysis = AnalysisService.create_analysis(
            user_id=user.id,
            project_id=ifc_file.project_id,
            ifc_file_id=ifc_file.id,
            analysis_type=analysis_type,
            results=results,
            statistics=statistics,
            building_elements=building_elements,
            model_info=model_info,
            processing_time=processing_time
        )
        
        return analysis
    
    # Authentication routes
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        """User login page"""
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            
            user = UserService.authenticate(username, password)
            if user:
                session['user_id'] = user.id
                session['username'] = user.username
                session.permanent = True
                flash(f'Welcome back, {user.full_name or user.username}!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password', 'error')
        
        return render_template('auth/login.html')
    
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        """User registration page"""
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')
            full_name = request.form.get('full_name')
            organization = request.form.get('organization')
            
            try:
                user = UserService.create_user(
                    username=username,
                    email=email,
                    password=password,
                    full_name=full_name,
                    organization=organization
                )
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('login'))
            except Exception as e:
                flash(f'Registration failed: {str(e)}', 'error')
        
        return render_template('auth/register.html')
    
    @app.route('/logout')
    def logout():
        """User logout"""
        session.clear()
        flash('You have been logged out', 'info')
        return redirect(url_for('login'))
    
    # Dashboard and main pages
    @app.route('/')
    @login_required
    def dashboard():
        """Main dashboard with user statistics and recent activity"""
        user = get_current_user()
        
        try:
            user_stats = UserService.get_user_statistics(user.id)
        except:
            user_stats = {'total_projects': 0, 'total_files': 0, 'total_analyses': 0, 'total_exports': 0}
        
        # Get user's recent projects
        try:
            recent_projects = ProjectService.get_user_projects(user.id)[:5]
        except:
            recent_projects = []
        
        # Get recent analyses - implement a simple version
        recent_analyses = []
        recent_exports = []
        
        # Get user preferences
        try:
            preferences = PreferencesService.get_preferences(user.id)
        except:
            preferences = {}
        
        return render_template('dashboard.html', 
                             user=user, 
                             stats=user_stats, 
                             recent_projects=recent_projects,
                             recent_analyses=recent_analyses,
                             recent_exports=recent_exports,
                             preferences=preferences)
    
    # Project management routes
    @app.route('/projects')
    @login_required
    def projects():
        """Projects list page"""
        user = get_current_user()
        status = request.args.get('status', 'active')
        
        try:
            user_projects = ProjectService.get_user_projects(user.id, status)
        except:
            user_projects = []
        
        return render_template('projects.html', 
                             projects=user_projects, 
                             current_status=status)
    
    @app.route('/projects/new', methods=['GET', 'POST'])
    @login_required
    def new_project():
        """Create new project"""
        if request.method == 'POST':
            user = get_current_user()
            
            # Get form data
            name = request.form.get('name')
            description = request.form.get('description')
            project_type = request.form.get('project_type')
            location = request.form.get('location')
            client = request.form.get('client')
            tags = request.form.get('tags', '').split(',')
            tags = [tag.strip() for tag in tags if tag.strip()]
            
            try:
                project = ProjectService.create_project(
                    owner_id=user.id,
                    name=name,
                    description=description,
                    project_type=project_type,
                    location=location,
                    client=client,
                    tags=tags
                )
                flash(f'Project "{name}" created successfully!', 'success')
                return redirect(url_for('project_detail', project_id=project.id))
            except Exception as e:
                flash(f'Error creating project: {str(e)}', 'error')
        
        return render_template('projects/new.html')
    
    @app.route('/projects/<int:project_id>')
    @login_required
    def project_detail(project_id):
        """Project detail page with files and analyses"""
        user = get_current_user()
        project = ProjectService.get_project(project_id)
        
        if not project or project.owner_id != user.id:
            abort(404)
        
        # Get project statistics
        project_stats = ProjectService.get_project_statistics(project_id)
        
        # Get project files and analyses
        project_files = FileService.get_project_files(project_id)
        project_analyses = AnalysisService.get_project_analyses(project_id)
        
        return render_template('projects/detail.html',
                             project=project,
                             stats=project_stats,
                             files=project_files,
                             analyses=project_analyses)
    
    @app.route('/projects/<int:project_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_project(project_id):
        """Edit project"""
        user = get_current_user()
        project = ProjectService.get_project(project_id)
        
        if not project or project.owner_id != user.id:
            abort(404)
        
        if request.method == 'POST':
            updates = {
                'name': request.form.get('name'),
                'description': request.form.get('description'),
                'project_type': request.form.get('project_type'),
                'location': request.form.get('location'),
                'client': request.form.get('client'),
                'tags': [tag.strip() for tag in request.form.get('tags', '').split(',') if tag.strip()]
            }
            
            try:
                ProjectService.update_project(project_id, **updates)
                flash('Project updated successfully!', 'success')
                return redirect(url_for('project_detail', project_id=project_id))
            except Exception as e:
                flash(f'Error updating project: {str(e)}', 'error')
        
        return render_template('projects/edit.html', project=project)
    
    # File upload and analysis routes
    
    @app.route('/files/<int:file_id>/analyze', methods=['POST'])
    @login_required
    def analyze_file(file_id):
        """Analyze IFC file"""
        user = get_current_user()
        ifc_file = FileService.get_file(file_id)
        
        if not ifc_file or ifc_file.project.owner_id != user.id:
            abort(403)
        
        try:
            start_time = datetime.now()
            
            # Perform analysis
            extractor = IFCExtractor(Path(ifc_file.file_path))
            
            # Get analysis type from request
            analysis_type = request.json.get('analysis_type', 'comprehensive')
            
            if analysis_type == 'walls_only':
                walls = extractor.get_detailed_wall_info()
                results = {'walls': [wall.to_dict() for wall in walls]}
                statistics = OutputFormatter.calculate_wall_statistics(walls)
                building_elements = {'IfcWall': len(walls)}
            else:
                # Comprehensive analysis
                walls = extractor.get_detailed_wall_info()
                building_summary = extractor.get_building_elements_summary()
                model_info = extractor.get_model_info()
                
                results = {'walls': [wall.to_dict() for wall in walls]}
                statistics = OutputFormatter.calculate_wall_statistics(walls)
                building_elements = building_summary
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Save analysis to database
            analysis = AnalysisService.create_analysis(
                user_id=user.id,
                project_id=ifc_file.project_id,
                ifc_file_id=file_id,
                analysis_type=analysis_type,
                results=results,
                statistics=statistics,
                building_elements=building_elements,
                model_info=extractor.get_model_info(),
                processing_time=processing_time
            )
            
            return jsonify({
                'success': True,
                'analysis_id': analysis.id,
                'processing_time': processing_time,
                'results': results,
                'statistics': statistics,
                'building_elements': building_elements
            })
            
        except Exception as e:
            logger.error(f"Analysis error: {e}")
            return jsonify({'error': str(e)}), 500
    
    # Analysis history and comparison routes
    @app.route('/analyses')
    @login_required
    def analyses_history():
        """Analysis history page"""
        user = get_current_user()
        
        # Get filters from query parameters
        project_id = request.args.get('project_id', type=int)
        analysis_type = request.args.get('type')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        # Convert date strings to datetime objects
        date_from_dt = datetime.fromisoformat(date_from) if date_from else None
        date_to_dt = datetime.fromisoformat(date_to) if date_to else None
        
        # Search analyses
        analyses = AnalysisService.search_analyses(
            user_id=user.id,
            project_id=project_id,
            analysis_type=analysis_type,
            date_from=date_from_dt,
            date_to=date_to_dt
        )
        
        # Get user's projects for filter dropdown
        user_projects = ProjectService.get_user_projects(user.id)
        
        return render_template('analyses/history.html',
                             analyses=analyses,
                             projects=user_projects,
                             filters={
                                 'project_id': project_id,
                                 'analysis_type': analysis_type,
                                 'date_from': date_from,
                                 'date_to': date_to
                             })
    
    @app.route('/analyses/<int:analysis_id>')
    @login_required
    def analysis_detail(analysis_id):
        """Analysis detail page"""
        user = get_current_user()
        analysis = AnalysisService.get_analysis(analysis_id)
        
        if not analysis or analysis.user_id != user.id:
            abort(404)
        
        return render_template('analyses/detail.html', analysis=analysis)
    
    # Export routes
    @app.route('/analyses/<int:analysis_id>/export/<format>')
    @login_required
    def export_analysis(analysis_id, format):
        """Export analysis in specified format"""
        user = get_current_user()
        analysis = AnalysisService.get_analysis(analysis_id)
        
        if not analysis or analysis.user_id != user.id:
            abort(404)
        
        try:
            exporter = DataExporter(user.id)
            
            if format == 'json':
                result = exporter.export_analysis_json(analysis_id, include_metadata=True)
            elif format == 'csv':
                result = exporter.export_analysis_csv(analysis_id)
            else:
                return jsonify({'error': 'Unsupported format'}), 400
            
            return send_file(
                result['file_path'],
                as_attachment=True,
                download_name=result['filename']
            )
            
        except Exception as e:
            logger.error(f"Export error: {e}")
            return jsonify({'error': str(e)}), 500
    
    @app.route('/projects/<int:project_id>/export')
    @login_required
    def export_project(project_id):
        """Export complete project"""
        user = get_current_user()
        project = ProjectService.get_project(project_id)
        
        if not project or project.owner_id != user.id:
            abort(404)
        
        try:
            exporter = DataExporter(user.id)
            include_files = request.args.get('include_files', 'false').lower() == 'true'
            
            result = exporter.export_project_complete(project_id, include_files)
            
            return send_file(
                result['file_path'],
                as_attachment=True,
                download_name=result['filename']
            )
            
        except Exception as e:
            logger.error(f"Project export error: {e}")
            return jsonify({'error': str(e)}), 500
    
    # File upload routes
    @app.route('/upload', methods=['GET', 'POST'])
    @login_required
    def upload_files_page():
        """File upload page"""
        user = get_current_user()
        
        if request.method == 'POST':
            # Handle file upload logic
            project_id = request.form.get('project_id')
            if not project_id:
                return jsonify({'success': False, 'message': 'Please select a project'}), 400
            
            try:
                project_id = int(project_id)
                project = ProjectService.get_project(project_id)
                
                if not project or project.owner_id != user.id:
                    return jsonify({'success': False, 'message': 'Access denied'}), 403
                
                # Handle multiple files
                if 'files' not in request.files:
                    return jsonify({'success': False, 'message': 'No files provided'}), 400
                
                files = request.files.getlist('files')
                uploaded_files = []
                
                for file in files:
                    if file.filename == '' or not file.filename.lower().endswith('.ifc'):
                        continue
                    
                    try:
                        # Save file
                        original_filename = secure_filename(file.filename)
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"{timestamp}_{original_filename}"
                        file_path = Path(app.config['UPLOAD_FOLDER']) / filename
                        file.save(file_path)
                        
                        # Calculate file hash and size
                        file_size = file_path.stat().st_size
                        file_hash = FileService.calculate_file_hash(str(file_path))
                        
                        # Check for duplicates
                        existing_file = FileService.get_file_by_hash(file_hash)
                        if existing_file:
                            file_path.unlink()  # Remove duplicate
                            continue
                        
                        # Create file record
                        ifc_file = FileService.create_file_record(
                            project_id=project_id,
                            filename=filename,
                            original_filename=original_filename,
                            file_path=str(file_path),
                            file_size=file_size,
                            file_hash=file_hash
                        )
                        
                        # Process IFC file to extract metadata
                        try:
                            extractor = IFCExtractor(file_path)
                            model_info = extractor.get_model_info()
                            
                            FileService.update_file_metadata(
                                file_id=ifc_file.id,
                                ifc_schema=model_info.get('ifc_schema'),
                                project_name=model_info.get('project_name'),
                                project_description=model_info.get('project_description'),
                                application=model_info.get('application'),
                                created_date=model_info.get('created_date'),
                                total_entities=model_info.get('total_entities')
                            )
                            
                            # Auto-analyze if requested
                            if request.form.get('auto_analyze') == 'true':
                                try:
                                    _create_analysis(ifc_file, user, 'comprehensive', extractor)
                                except Exception as e:
                                    logger.warning(f"Auto-analysis failed for {filename}: {e}")
                        
                        except Exception as e:
                            logger.error(f"Error processing IFC metadata for {filename}: {e}")
                            FileService.set_file_error(ifc_file.id, str(e))
                        
                        uploaded_files.append({
                            'id': ifc_file.id,
                            'filename': filename,
                            'original_filename': original_filename,
                            'file_size': file_size
                        })
                        
                    except Exception as e:
                        logger.error(f"File upload error for {file.filename}: {e}")
                        continue
                
                return jsonify({
                    'success': True,
                    'message': f'Successfully uploaded {len(uploaded_files)} file(s)',
                    'files': uploaded_files,
                    'redirect': url_for('project_detail', project_id=project_id)
                })
                
            except Exception as e:
                logger.error(f"Upload error: {e}")
                return jsonify({'success': False, 'message': str(e)}), 500
        
        # GET request - show upload form
        user_projects = ProjectService.get_user_projects(user.id)
        selected_project_id = request.args.get('project_id', type=int)
        
        # Get recent uploads for display
        recent_uploads = []  # Can be implemented later
        
        return render_template('upload.html',
                             projects=user_projects,
                             selected_project_id=selected_project_id,
                             recent_uploads=recent_uploads)
    
    @app.route('/projects/<int:project_id>/upload', methods=['GET', 'POST'])
    @login_required
    def upload_to_project(project_id):
        """Upload to specific project"""
        if request.method == 'GET':
            # Redirect to general upload page with project preselected
            return redirect(url_for('upload_files_page', project_id=project_id))
        else:
            # For POST requests, handle the upload directly with the project_id from URL
            user = get_current_user()
            
            try:
                project = ProjectService.get_project(project_id)
                
                if not project or project.owner_id != user.id:
                    return jsonify({'success': False, 'message': 'Access denied'}), 403
                
                # Handle multiple files
                if 'files' not in request.files:
                    return jsonify({'success': False, 'message': 'No files provided'}), 400
                
                files = request.files.getlist('files')
                uploaded_files = []
                
                for file in files:
                    if file.filename == '' or not file.filename.lower().endswith('.ifc'):
                        continue
                    
                    try:
                        # Save file
                        original_filename = secure_filename(file.filename)
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"{timestamp}_{original_filename}"
                        file_path = Path(app.config['UPLOAD_FOLDER']) / filename
                        file.save(file_path)
                        
                        # Calculate file hash and size
                        file_size = file_path.stat().st_size
                        file_hash = FileService.calculate_file_hash(str(file_path))
                        
                        # Check for duplicates
                        existing_file = FileService.get_file_by_hash(file_hash)
                        if existing_file:
                            file_path.unlink()  # Remove duplicate
                            continue
                        
                        # Create file record
                        ifc_file = FileService.create_file_record(
                            project_id=project_id,
                            filename=filename,
                            original_filename=original_filename,
                            file_path=str(file_path),
                            file_size=file_size,
                            file_hash=file_hash
                        )
                        
                        # Process IFC file to extract metadata
                        try:
                            extractor = IFCExtractor(file_path)
                            model_info = extractor.get_model_info()
                            
                            FileService.update_file_metadata(
                                file_id=ifc_file.id,
                                ifc_schema=model_info.get('ifc_schema'),
                                project_name=model_info.get('project_name'),
                                project_description=model_info.get('project_description'),
                                application=model_info.get('application'),
                                created_date=model_info.get('created_date'),
                                total_entities=model_info.get('total_entities')
                            )
                            
                            # Auto-analyze if requested
                            if request.form.get('auto_analyze') == 'true':
                                try:
                                    _create_analysis(ifc_file, user, 'comprehensive', extractor)
                                except Exception as e:
                                    logger.warning(f"Auto-analysis failed for {filename}: {e}")
                        
                        except Exception as e:
                            logger.error(f"Error processing IFC metadata for {filename}: {e}")
                            FileService.set_file_error(ifc_file.id, str(e))
                        
                        uploaded_files.append({
                            'id': ifc_file.id,
                            'filename': filename,
                            'original_filename': original_filename,
                            'file_size': file_size
                        })
                        
                    except Exception as e:
                        logger.error(f"File upload error for {file.filename}: {e}")
                        continue
                
                return jsonify({
                    'success': True,
                    'message': f'Successfully uploaded {len(uploaded_files)} file(s)',
                    'files': uploaded_files,
                    'redirect': url_for('project_detail', project_id=project_id)
                })
                
            except Exception as e:
                logger.error(f"Upload error: {e}")
                return jsonify({'success': False, 'message': str(e)}), 500
    
    # Project creation route
    @app.route('/projects/create', methods=['GET', 'POST'])
    @login_required
    def create_project():
        """Create new project - alias for new_project"""
        return new_project()
    
    # Additional missing routes
    @app.route('/projects/<int:project_id>/view')
    @login_required 
    def view_project(project_id):
        """View project details - alias for project_detail"""
        return project_detail(project_id)
    
    @app.route('/analysis/history')
    @login_required
    def analysis_history():
        """Analysis history - alias for analyses_history"""
        return analyses_history()
    
    @app.route('/analyses/<int:analysis_id>/view')
    @login_required
    def view_analysis(analysis_id):
        """View analysis - alias for analysis_detail"""
        return analysis_detail(analysis_id)
    
    @app.route('/export')
    @login_required
    def export_data():
        """Export data page"""
        # Simple redirect to preferences for now
        return redirect(url_for('user_preferences'))
    
    @app.route('/preferences')
    @login_required
    def preferences():
        """User preferences - alias for user_preferences"""
        return user_preferences()
    
    # User preferences routes
    @app.route('/user/preferences', methods=['GET', 'POST'])
    @login_required
    def user_preferences():
        """User preferences page"""
        user = get_current_user()
        preferences = PreferencesService.get_preferences(user.id)
        
        if request.method == 'POST':
            updates = {
                'theme': request.form.get('theme', 'light'),
                'language': request.form.get('language', 'en'),
                'default_analysis_type': request.form.get('default_analysis_type', 'comprehensive'),
                'auto_save_results': request.form.get('auto_save_results') == 'on',
                'notification_enabled': request.form.get('notification_enabled') == 'on',
                'default_export_format': request.form.get('default_export_format', 'json'),
                'include_metadata': request.form.get('include_metadata') == 'on',
                'recent_items_count': int(request.form.get('recent_items_count', 10))
            }
            
            try:
                PreferencesService.update_preferences(user.id, **updates)
                flash('Preferences updated successfully!', 'success')
                return redirect(url_for('user_preferences'))
            except Exception as e:
                flash(f'Error updating preferences: {str(e)}', 'error')
        
        return render_template('user/preferences.html', 
                             user=user, 
                             preferences=preferences)
    
    # API routes for AJAX requests
    @app.route('/api/dashboard/stats')
    @login_required
    def api_dashboard_stats():
        """Get dashboard statistics"""
        user = get_current_user()
        stats = UserService.get_user_statistics(user.id)
        return jsonify(stats)
    
    @app.route('/api/projects/<int:project_id>/stats')
    @login_required
    def api_project_stats(project_id):
        """Get project statistics"""
        user = get_current_user()
        project = ProjectService.get_project(project_id)
        
        if not project or project.owner_id != user.id:
            abort(404)
        
        stats = ProjectService.get_project_statistics(project_id)
        return jsonify(stats)
    
    # Analysis interface route
    @app.route('/analyze')
    @login_required
    def analyze():
        """Analysis interface page"""
        user = get_current_user()
        file_id = request.args.get('file_id', type=int)
        
        if not file_id:
            flash('No file specified for analysis', 'error')
            return redirect(url_for('projects'))
        
        # Get the file
        ifc_file = FileService.get_file(file_id)
        if not ifc_file:
            flash('File not found', 'error')
            return redirect(url_for('projects'))
        
        # Check if user has access to this file
        if ifc_file.project.owner_id != user.id:
            flash('Access denied', 'error')
            return redirect(url_for('projects'))
        
        # Check if there's already an analysis for this file
        existing_analyses = AnalysisService.get_file_analyses(file_id)
        
        # Get file metadata
        try:
            from ifc_extractor import IFCExtractor
            from pathlib import Path
            
            extractor = IFCExtractor(Path(ifc_file.file_path))
            model_info = extractor.get_model_info()
            building_summary = extractor.get_building_elements_summary()
        except Exception as e:
            logger.error(f"Error reading file metadata: {e}")
            model_info = {}
            building_summary = {}
        
        return render_template('analysis.html',
                             file=ifc_file,
                             model_info=model_info,
                             building_summary=building_summary,
                             existing_analyses=existing_analyses)
    
    # Handle Chrome DevTools requests
    @app.route('/.well-known/appspecific/com.chrome.devtools.json')
    def chrome_devtools():
        """Chrome DevTools protocol endpoint - return empty JSON"""
        return jsonify({})
    
    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500
    
    return app

if __name__ == '__main__':
    app = create_database_app()
    app.run(debug=True, port=5001)