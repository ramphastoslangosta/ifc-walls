#!/usr/bin/env python3
"""
Database Services for IFC Walls Application

This module provides service classes for database operations, including:
- User management services
- Project management services  
- Analysis history services
- File management services
- Export/import services
"""

import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
from sqlalchemy import and_, or_, desc, func
from sqlalchemy.orm import joinedload

from .models import (
    db, User, Project, IFCFile, Analysis, AnalysisComparison, 
    UserPreferences, ExportRecord
)

logger = logging.getLogger(__name__)

class UserService:
    """Service class for user-related database operations"""
    
    @staticmethod
    def create_user(username: str, email: str, password: str, 
                   full_name: str = None, organization: str = None,
                   role: str = 'user') -> User:
        """Create a new user"""
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            organization=organization,
            role=role,
            is_active=True
        )
        user.set_password(password)
        db.session.add(user)
        
        # Create default preferences
        preferences = UserPreferences(user=user)
        db.session.add(preferences)
        
        db.session.commit()
        logger.info(f"Created user: {username}")
        return user
    
    @staticmethod
    def authenticate(username: str, password: str) -> Optional[User]:
        """Authenticate user with username/password"""
        user = User.query.filter_by(username=username, is_active=True).first()
        if user and user.check_password(password):
            user.last_login = datetime.utcnow()
            db.session.commit()
            return user
        return None
    
    @staticmethod
    def get_user(user_id: int) -> Optional[User]:
        """Get user by ID"""
        return User.query.get(user_id)
    
    @staticmethod
    def get_user_by_username(username: str) -> Optional[User]:
        """Get user by username"""
        return User.query.filter_by(username=username).first()
    
    @staticmethod
    def update_user(user_id: int, **kwargs) -> Optional[User]:
        """Update user information"""
        user = User.query.get(user_id)
        if not user:
            return None
        
        for key, value in kwargs.items():
            if hasattr(user, key) and key != 'password_hash':
                setattr(user, key, value)
        
        user.updated_at = datetime.utcnow()
        db.session.commit()
        return user
    
    @staticmethod
    def change_password(user_id: int, new_password: str) -> bool:
        """Change user password"""
        user = User.query.get(user_id)
        if not user:
            return False
        
        user.set_password(new_password)
        user.updated_at = datetime.utcnow()
        db.session.commit()
        return True
    
    @staticmethod
    def get_user_statistics(user_id: int) -> Dict[str, Any]:
        """Get user activity statistics"""
        user = User.query.get(user_id)
        if not user:
            return {}
        
        # Get recent analyses and convert to dictionaries for JSON serialization
        recent_analyses = Analysis.query.filter_by(user_id=user_id).order_by(desc(Analysis.created_at)).limit(5).all()
        recent_activity = [analysis.to_dict() for analysis in recent_analyses]
        
        stats = {
            'projects_count': Project.query.filter_by(owner_id=user_id).count(),
            'files_count': db.session.query(IFCFile).join(Project).filter(Project.owner_id == user_id).count(),
            'analyses_count': Analysis.query.filter_by(user_id=user_id).count(),
            'recent_activity': recent_activity
        }
        
        return stats

class ProjectService:
    """Service class for project-related database operations"""
    
    @staticmethod
    def create_project(owner_id: int, name: str, description: str = None,
                      project_type: str = None, location: str = None,
                      client: str = None, tags: List[str] = None) -> Project:
        """Create a new project"""
        project = Project(
            name=name,
            description=description,
            project_type=project_type,
            location=location,
            client=client,
            owner_id=owner_id,
            status='active'
        )
        
        if tags:
            project.set_tags(tags)
        
        db.session.add(project)
        db.session.commit()
        logger.info(f"Created project: {name} for user {owner_id}")
        return project
    
    @staticmethod
    def get_project(project_id: int) -> Optional[Project]:
        """Get project by ID with relationships loaded"""
        return Project.query.options(
            joinedload(Project.owner),
            joinedload(Project.files),
            joinedload(Project.analyses)
        ).get(project_id)
    
    @staticmethod
    def get_user_projects(user_id: int, status: str = None) -> List[Project]:
        """Get all projects for a user"""
        query = Project.query.filter_by(owner_id=user_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(desc(Project.updated_at)).all()
    
    @staticmethod
    def update_project(project_id: int, **kwargs) -> Optional[Project]:
        """Update project information"""
        project = Project.query.get(project_id)
        if not project:
            return None
        
        for key, value in kwargs.items():
            if hasattr(project, key) and key not in ['id', 'owner_id', 'created_at']:
                if key == 'tags' and isinstance(value, list):
                    project.set_tags(value)
                else:
                    setattr(project, key, value)
        
        project.updated_at = datetime.utcnow()
        db.session.commit()
        return project
    
    @staticmethod
    def delete_project(project_id: int) -> bool:
        """Delete project (soft delete by setting status)"""
        project = Project.query.get(project_id)
        if not project:
            return False
        
        project.status = 'archived'
        project.updated_at = datetime.utcnow()
        db.session.commit()
        return True
    
    @staticmethod
    def get_project_statistics(project_id: int) -> Dict[str, Any]:
        """Get project statistics"""
        project = Project.query.get(project_id)
        if not project:
            return {}
        
        files = IFCFile.query.filter_by(project_id=project_id).all()
        analyses = Analysis.query.filter_by(project_id=project_id).all()
        
        total_file_size = sum(f.file_size or 0 for f in files)
        recent_analyses = Analysis.query.filter_by(project_id=project_id)\
            .order_by(desc(Analysis.created_at)).limit(10).all()
        
        stats = {
            'files_count': len(files),
            'analyses_count': len(analyses),
            'total_file_size_mb': round(total_file_size / (1024 * 1024), 2),
            'processed_files': len([f for f in files if f.processing_status == 'processed']),
            'recent_analyses': [a.to_dict() for a in recent_analyses],
            'wall_count_total': sum(a.wall_count or 0 for a in analyses),
            'last_activity': max([a.created_at for a in analyses]).isoformat() if analyses else None
        }
        
        return stats

class FileService:
    """Service class for IFC file-related database operations"""
    
    @staticmethod
    def create_file_record(project_id: int, filename: str, original_filename: str,
                          file_path: str, file_size: int, file_hash: str) -> IFCFile:
        """Create a new IFC file record"""
        ifc_file = IFCFile(
            filename=filename,
            original_filename=original_filename,
            file_path=file_path,
            file_size=file_size,
            file_hash=file_hash,
            project_id=project_id,
            processing_status='pending'
        )
        
        db.session.add(ifc_file)
        db.session.commit()
        logger.info(f"Created file record: {filename}")
        return ifc_file
    
    @staticmethod
    def update_file_metadata(file_id: int, ifc_schema: str = None,
                           project_name: str = None, project_description: str = None,
                           application: str = None, created_date: str = None,
                           total_entities: int = None) -> Optional[IFCFile]:
        """Update IFC file metadata after processing"""
        ifc_file = IFCFile.query.get(file_id)
        if not ifc_file:
            return None
        
        if ifc_schema:
            ifc_file.ifc_schema = ifc_schema
        if project_name:
            ifc_file.project_name = project_name
        if project_description:
            ifc_file.project_description = project_description
        if application:
            ifc_file.application = application
        if created_date:
            ifc_file.created_date = created_date
        if total_entities:
            ifc_file.total_entities = total_entities
        
        ifc_file.processing_status = 'processed'
        ifc_file.processed_at = datetime.utcnow()
        
        db.session.commit()
        return ifc_file
    
    @staticmethod
    def set_file_error(file_id: int, error_message: str) -> Optional[IFCFile]:
        """Set file processing error"""
        ifc_file = IFCFile.query.get(file_id)
        if not ifc_file:
            return None
        
        ifc_file.processing_status = 'error'
        ifc_file.error_message = error_message
        ifc_file.processed_at = datetime.utcnow()
        
        db.session.commit()
        return ifc_file
    
    @staticmethod
    def get_file(file_id: int) -> Optional[IFCFile]:
        """Get IFC file by ID"""
        return IFCFile.query.get(file_id)
    
    @staticmethod
    def get_file_by_hash(file_hash: str) -> Optional[IFCFile]:
        """Get IFC file by hash (for duplicate detection)"""
        return IFCFile.query.filter_by(file_hash=file_hash).first()
    
    @staticmethod
    def get_project_files(project_id: int) -> List[IFCFile]:
        """Get all files for a project"""
        return IFCFile.query.filter_by(project_id=project_id)\
            .order_by(desc(IFCFile.uploaded_at)).all()
    
    @staticmethod
    def calculate_file_hash(file_path: str) -> str:
        """Calculate SHA-256 hash of file"""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(chunk)
            return sha256_hash.hexdigest()
        except Exception as e:
            logger.error(f"Error calculating hash for {file_path}: {e}")
            return ""

class AnalysisService:
    """Service class for analysis-related database operations"""
    
    @staticmethod
    def create_analysis(user_id: int, project_id: int, ifc_file_id: int,
                       analysis_type: str, results: Dict[str, Any],
                       statistics: Dict[str, Any] = None,
                       building_elements: Dict[str, Any] = None,
                       model_info: Dict[str, Any] = None,
                       processing_time: float = None) -> Analysis:
        """Create a new analysis record"""
        analysis = Analysis(
            user_id=user_id,
            project_id=project_id,
            ifc_file_id=ifc_file_id,
            analysis_type=analysis_type,
            results=results,
            statistics=statistics,
            building_elements=building_elements,
            model_info=model_info,
            processing_time=processing_time,
            analysis_version='1.0'  # Current version
        )
        
        # Extract key metrics for easier querying
        if results and 'walls' in results:
            analysis.wall_count = len(results['walls'])
        
        if building_elements:
            analysis.door_count = building_elements.get('IfcDoor', 0)
            analysis.window_count = building_elements.get('IfcWindow', 0)
            analysis.total_elements = sum(building_elements.values())
        
        db.session.add(analysis)
        db.session.commit()
        logger.info(f"Created analysis: {analysis_type} for file {ifc_file_id}")
        return analysis
    
    @staticmethod
    def get_analysis(analysis_id: int) -> Optional[Analysis]:
        """Get analysis by ID"""
        return Analysis.query.options(
            joinedload(Analysis.user),
            joinedload(Analysis.project),
            joinedload(Analysis.ifc_file)
        ).get(analysis_id)
    
    @staticmethod
    def get_user_analyses(user_id: int, limit: int = 50) -> List[Analysis]:
        """Get user's analysis history"""
        return Analysis.query.filter_by(user_id=user_id)\
            .order_by(desc(Analysis.created_at)).limit(limit).all()
    
    @staticmethod
    def get_project_analyses(project_id: int) -> List[Analysis]:
        """Get all analyses for a project"""
        return Analysis.query.filter_by(project_id=project_id)\
            .order_by(desc(Analysis.created_at)).all()
    
    @staticmethod
    def get_file_analyses(file_id: int) -> List[Analysis]:
        """Get all analyses for a file"""
        return Analysis.query.filter_by(ifc_file_id=file_id)\
            .order_by(desc(Analysis.created_at)).all()
    
    @staticmethod
    def search_analyses(user_id: int = None, project_id: int = None,
                       analysis_type: str = None, date_from: datetime = None,
                       date_to: datetime = None) -> List[Analysis]:
        """Search analyses with various filters"""
        query = Analysis.query
        
        if user_id:
            query = query.filter(Analysis.user_id == user_id)
        if project_id:
            query = query.filter(Analysis.project_id == project_id)
        if analysis_type:
            query = query.filter(Analysis.analysis_type == analysis_type)
        if date_from:
            query = query.filter(Analysis.created_at >= date_from)
        if date_to:
            query = query.filter(Analysis.created_at <= date_to)
        
        return query.order_by(desc(Analysis.created_at)).all()
    
    @staticmethod
    def get_analysis_summary(user_id: int = None, project_id: int = None) -> Dict[str, Any]:
        """Get analysis summary statistics"""
        base_query = Analysis.query
        
        if user_id:
            base_query = base_query.filter(Analysis.user_id == user_id)
        if project_id:
            base_query = base_query.filter(Analysis.project_id == project_id)
        
        total_analyses = base_query.count()
        
        # Analysis type distribution
        type_stats = db.session.query(
            Analysis.analysis_type,
            func.count(Analysis.id)
        ).group_by(Analysis.analysis_type)
        
        if user_id:
            type_stats = type_stats.filter(Analysis.user_id == user_id)
        if project_id:
            type_stats = type_stats.filter(Analysis.project_id == project_id)
        
        type_distribution = dict(type_stats.all())
        
        # Recent activity
        recent_analyses = base_query.order_by(desc(Analysis.created_at)).limit(10).all()
        
        return {
            'total_analyses': total_analyses,
            'type_distribution': type_distribution,
            'recent_analyses': [a.to_dict() for a in recent_analyses],
            'average_processing_time': db.session.query(func.avg(Analysis.processing_time)).scalar()
        }

class PreferencesService:
    """Service class for user preferences"""
    
    @staticmethod
    def get_preferences(user_id: int) -> Optional[UserPreferences]:
        """Get user preferences"""
        return UserPreferences.query.filter_by(user_id=user_id).first()
    
    @staticmethod
    def update_preferences(user_id: int, **kwargs) -> UserPreferences:
        """Update user preferences"""
        preferences = UserPreferences.query.filter_by(user_id=user_id).first()
        
        if not preferences:
            preferences = UserPreferences(user_id=user_id)
            db.session.add(preferences)
        
        for key, value in kwargs.items():
            if hasattr(preferences, key):
                if key in ['dashboard_layout', 'custom_settings'] and isinstance(value, dict):
                    if key == 'dashboard_layout':
                        preferences.set_dashboard_layout(value)
                    else:
                        preferences.set_custom_settings(value)
                else:
                    setattr(preferences, key, value)
        
        preferences.updated_at = datetime.utcnow()
        db.session.commit()
        return preferences

class ExportService:
    """Service class for export/import operations"""
    
    @staticmethod
    def create_export_record(user_id: int, export_type: str, export_format: str,
                           filename: str, file_path: str, file_size: int,
                           records_count: int = None, expires_hours: int = 24) -> ExportRecord:
        """Create export record"""
        expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
        
        export_record = ExportRecord(
            user_id=user_id,
            export_type=export_type,
            export_format=export_format,
            filename=filename,
            file_path=file_path,
            file_size=file_size,
            records_count=records_count,
            expires_at=expires_at,
            status='completed'
        )
        
        db.session.add(export_record)
        db.session.commit()
        return export_record
    
    @staticmethod
    def get_user_exports(user_id: int, active_only: bool = True) -> List[ExportRecord]:
        """Get user's export history"""
        query = ExportRecord.query.filter_by(user_id=user_id)
        
        if active_only:
            query = query.filter(ExportRecord.expires_at > datetime.utcnow())
        
        return query.order_by(desc(ExportRecord.created_at)).all()
    
    @staticmethod
    def cleanup_expired_exports() -> int:
        """Clean up expired export files"""
        expired_exports = ExportRecord.query.filter(
            ExportRecord.expires_at < datetime.utcnow()
        ).all()
        
        cleaned_count = 0
        for export in expired_exports:
            try:
                if export.file_path and Path(export.file_path).exists():
                    Path(export.file_path).unlink()
                db.session.delete(export)
                cleaned_count += 1
            except Exception as e:
                logger.error(f"Error cleaning up export {export.id}: {e}")
        
        db.session.commit()
        logger.info(f"Cleaned up {cleaned_count} expired exports")
        return cleaned_count