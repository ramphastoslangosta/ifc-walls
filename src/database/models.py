#!/usr/bin/env python3
"""
Database Models for IFC Walls Application

This module defines all database models using SQLAlchemy ORM for:
- User management
- Project organization
- File tracking
- Analysis history
- User preferences
- Export/import tracking
"""

from datetime import datetime
from typing import Dict, List, Any, Optional
import json
from pathlib import Path

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    """User model for authentication and personalization"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(200))
    organization = Column(String(200))
    role = Column(String(50), default='user')  # user, admin, viewer
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    
    # Relationships
    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    preferences = relationship("UserPreferences", back_populates="user", 
                             cascade="all, delete-orphan", uselist=False)
    analyses = relationship("Analysis", back_populates="user")
    
    def set_password(self, password: str):
        """Hash and set user password"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password: str) -> bool:
        """Check if provided password matches hash"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert user to dictionary"""
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'full_name': self.full_name,
            'organization': self.organization,
            'role': self.role,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'is_active': self.is_active,
            'is_verified': self.is_verified
        }

class Project(db.Model):
    """Project model for organizing IFC files and analyses"""
    __tablename__ = 'projects'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text)
    project_type = Column(String(50))  # residential, commercial, industrial, infrastructure
    location = Column(String(200))
    client = Column(String(200))
    
    # Project metadata
    status = Column(String(50), default='active')  # active, archived, completed
    tags = Column(Text)  # JSON array of tags
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign Keys
    owner_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    
    # Relationships
    owner = relationship("User", back_populates="projects")
    files = relationship("IFCFile", back_populates="project", cascade="all, delete-orphan")
    analyses = relationship("Analysis", back_populates="project")
    
    def get_tags(self) -> List[str]:
        """Get project tags as list"""
        if self.tags:
            try:
                return json.loads(self.tags)
            except (json.JSONDecodeError, TypeError):
                return []
        return []
    
    def set_tags(self, tags: List[str]):
        """Set project tags from list"""
        self.tags = json.dumps(tags) if tags else None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert project to dictionary"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'project_type': self.project_type,
            'location': self.location,
            'client': self.client,
            'status': self.status,
            'tags': self.get_tags(),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'owner': self.owner.username if self.owner else None,
            'file_count': len(self.files),
            'analysis_count': len(self.analyses)
        }

class IFCFile(db.Model):
    """IFC File model for tracking uploaded files"""
    __tablename__ = 'ifc_files'
    
    id = Column(Integer, primary_key=True)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer)  # Size in bytes
    
    # IFC Metadata
    ifc_schema = Column(String(50))
    project_name = Column(String(200))
    project_description = Column(Text)
    application = Column(String(200))
    created_date = Column(String(100))
    total_entities = Column(Integer)
    
    # File hash for integrity checking
    file_hash = Column(String(64))  # SHA-256 hash
    
    # Processing status
    processing_status = Column(String(50), default='pending')  # pending, processed, error
    error_message = Column(Text)
    
    # Timestamps
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime)
    
    # Foreign Keys
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=False)
    
    # Relationships
    project = relationship("Project", back_populates="files")
    analyses = relationship("Analysis", back_populates="ifc_file")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert IFC file to dictionary"""
        return {
            'id': self.id,
            'filename': self.filename,
            'original_filename': self.original_filename,
            'file_size': self.file_size,
            'file_size_mb': round(self.file_size / (1024 * 1024), 2) if self.file_size else None,
            'ifc_schema': self.ifc_schema,
            'project_name': self.project_name,
            'project_description': self.project_description,
            'application': self.application,
            'created_date': self.created_date,
            'total_entities': self.total_entities,
            'processing_status': self.processing_status,
            'error_message': self.error_message,
            'uploaded_at': self.uploaded_at.isoformat() if self.uploaded_at else None,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'project': self.project.name if self.project else None
        }

class Analysis(db.Model):
    """Analysis model for storing analysis results and history"""
    __tablename__ = 'analyses'
    
    id = Column(Integer, primary_key=True)
    analysis_type = Column(String(50), nullable=False)  # wall_analysis, comprehensive, comparison
    
    # Analysis results (stored as JSON)
    results = Column(JSON)  # Main analysis results
    statistics = Column(JSON)  # Statistical analysis
    building_elements = Column(JSON)  # Building elements count
    model_info = Column(JSON)  # IFC model information
    
    # Analysis metadata
    wall_count = Column(Integer)
    door_count = Column(Integer)
    window_count = Column(Integer)
    total_elements = Column(Integer)
    
    # Processing info
    processing_time = Column(Float)  # Processing time in seconds
    analysis_version = Column(String(20))  # Version of analysis engine
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    project_id = Column(Integer, ForeignKey('projects.id'), nullable=False)
    ifc_file_id = Column(Integer, ForeignKey('ifc_files.id'), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="analyses")
    project = relationship("Project", back_populates="analyses")
    ifc_file = relationship("IFCFile", back_populates="analyses")
    comparisons = relationship("AnalysisComparison", 
                             foreign_keys="AnalysisComparison.base_analysis_id",
                             back_populates="base_analysis")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert analysis to dictionary"""
        return {
            'id': self.id,
            'analysis_type': self.analysis_type,
            'results': self.results,
            'statistics': self.statistics,
            'building_elements': self.building_elements,
            'model_info': self.model_info,
            'wall_count': self.wall_count,
            'door_count': self.door_count,
            'window_count': self.window_count,
            'total_elements': self.total_elements,
            'processing_time': self.processing_time,
            'analysis_version': self.analysis_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'user': self.user.username if self.user else None,
            'project': self.project.name if self.project else None,
            'ifc_file': self.ifc_file.filename if self.ifc_file else None
        }

class AnalysisComparison(db.Model):
    """Analysis comparison model for tracking comparisons between analyses"""
    __tablename__ = 'analysis_comparisons'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200))
    description = Column(Text)
    
    # Comparison results
    comparison_results = Column(JSON)
    changes_detected = Column(Integer)
    similarity_score = Column(Float)
    
    # Comparison metadata
    comparison_type = Column(String(50))  # temporal, spatial, model_comparison
    processing_time = Column(Float)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    base_analysis_id = Column(Integer, ForeignKey('analyses.id'), nullable=False)
    compare_analysis_id = Column(Integer, ForeignKey('analyses.id'), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    
    # Relationships
    base_analysis = relationship("Analysis", 
                               foreign_keys=[base_analysis_id],
                               back_populates="comparisons")
    compare_analysis = relationship("Analysis", foreign_keys=[compare_analysis_id])
    user = relationship("User")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert comparison to dictionary"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'comparison_results': self.comparison_results,
            'changes_detected': self.changes_detected,
            'similarity_score': self.similarity_score,
            'comparison_type': self.comparison_type,
            'processing_time': self.processing_time,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'base_analysis': self.base_analysis.id if self.base_analysis else None,
            'compare_analysis': self.compare_analysis.id if self.compare_analysis else None,
            'user': self.user.username if self.user else None
        }

class UserPreferences(db.Model):
    """User preferences model for storing user settings"""
    __tablename__ = 'user_preferences'
    
    id = Column(Integer, primary_key=True)
    
    # Display preferences
    theme = Column(String(20), default='light')  # light, dark
    language = Column(String(10), default='en')
    timezone = Column(String(50), default='UTC')
    
    # Default analysis settings
    default_analysis_type = Column(String(50), default='comprehensive')
    auto_save_results = Column(Boolean, default=True)
    notification_enabled = Column(Boolean, default=True)
    
    # Export preferences
    default_export_format = Column(String(20), default='json')  # json, csv, pdf, excel
    include_metadata = Column(Boolean, default=True)
    compress_exports = Column(Boolean, default=False)
    
    # Dashboard preferences
    dashboard_layout = Column(JSON)  # Custom dashboard configuration
    recent_items_count = Column(Integer, default=10)
    show_statistics = Column(Boolean, default=True)
    
    # Additional custom preferences
    custom_settings = Column(JSON)  # Flexible storage for future settings
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, unique=True)
    
    # Relationships
    user = relationship("User", back_populates="preferences")
    
    def get_dashboard_layout(self) -> Dict[str, Any]:
        """Get dashboard layout as dict"""
        if self.dashboard_layout:
            try:
                return self.dashboard_layout
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}
    
    def set_dashboard_layout(self, layout: Dict[str, Any]):
        """Set dashboard layout from dict"""
        self.dashboard_layout = layout
    
    def get_custom_settings(self) -> Dict[str, Any]:
        """Get custom settings as dict"""
        if self.custom_settings:
            try:
                return self.custom_settings
            except (json.JSONDecodeError, TypeError):
                return {}
        return {}
    
    def set_custom_settings(self, settings: Dict[str, Any]):
        """Set custom settings from dict"""
        self.custom_settings = settings
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert preferences to dictionary"""
        return {
            'id': self.id,
            'theme': self.theme,
            'language': self.language,
            'timezone': self.timezone,
            'default_analysis_type': self.default_analysis_type,
            'auto_save_results': self.auto_save_results,
            'notification_enabled': self.notification_enabled,
            'default_export_format': self.default_export_format,
            'include_metadata': self.include_metadata,
            'compress_exports': self.compress_exports,
            'dashboard_layout': self.get_dashboard_layout(),
            'recent_items_count': self.recent_items_count,
            'show_statistics': self.show_statistics,
            'custom_settings': self.get_custom_settings(),
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class ExportRecord(db.Model):
    """Export record model for tracking data exports"""
    __tablename__ = 'export_records'
    
    id = Column(Integer, primary_key=True)
    export_type = Column(String(50), nullable=False)  # analysis, project, database
    export_format = Column(String(20), nullable=False)  # json, csv, pdf, zip
    
    # Export details
    filename = Column(String(255))
    file_path = Column(String(500))
    file_size = Column(Integer)
    
    # Export content tracking
    records_count = Column(Integer)
    include_metadata = Column(Boolean, default=True)
    compression_used = Column(Boolean, default=False)
    
    # Export status
    status = Column(String(50), default='completed')  # pending, completed, failed
    error_message = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)  # When export file should be deleted
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    
    # Relationships
    user = relationship("User")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert export record to dictionary"""
        return {
            'id': self.id,
            'export_type': self.export_type,
            'export_format': self.export_format,
            'filename': self.filename,
            'file_size': self.file_size,
            'file_size_mb': round(self.file_size / (1024 * 1024), 2) if self.file_size else None,
            'records_count': self.records_count,
            'include_metadata': self.include_metadata,
            'compression_used': self.compression_used,
            'status': self.status,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'user': self.user.username if self.user else None
        }

# Database initialization function
def init_database(app):
    """Initialize database with Flask app"""
    db.init_app(app)
    
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Create default admin user if it doesn't exist
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@ifcwalls.local',
                full_name='System Administrator',
                role='admin',
                is_active=True,
                is_verified=True
            )
            admin_user.set_password('admin123')  # Change this in production
            db.session.add(admin_user)
            
            # Create default preferences for admin
            admin_prefs = UserPreferences(user_id=1)  # Will be admin's ID
            db.session.add(admin_prefs)
            
            db.session.commit()
            print("Created default admin user (username: admin, password: admin123)")
        
        print("Database initialized successfully!")

if __name__ == "__main__":
    # For testing database models independently
    from flask import Flask
    
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{Path(__file__).parent.parent.parent / "ifc_walls_test.db"}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    init_database(app)