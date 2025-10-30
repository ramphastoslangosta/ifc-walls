#!/usr/bin/env python3
"""
Database Initialization and Migration Scripts for IFC Walls Application

This script provides:
- Database initialization
- Sample data creation
- Database migration utilities
- Data seeding for development
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from flask import Flask
from sqlalchemy import text
from database.models import (
    db, init_database, User, Project, IFCFile, Analysis, 
    UserPreferences, ExportRecord
)
from database.services import UserService, ProjectService, AnalysisService

logger = logging.getLogger(__name__)

def create_app_for_init():
    """Create Flask app for database initialization"""
    app = Flask(__name__)
    app.config.update({
        'SQLALCHEMY_DATABASE_URI': f'sqlite:///{Path(__file__).parent.parent.parent / "ifc_walls.db"}',
        'SQLALCHEMY_TRACK_MODIFICATIONS': False,
        'SECRET_KEY': 'init-secret'
    })
    return app

def initialize_database(app):
    """Initialize database with basic setup"""
    print("🔧 Initializing IFC Walls database...")
    
    # Initialize SQLAlchemy with app
    db.init_app(app)
    
    with app.app_context():
        # Drop all tables and recreate (for clean initialization)
        db.drop_all()
        db.create_all()
        
        print("✅ Database tables created successfully")
        
        # Create default admin user
        create_default_users()
        
        print("✅ Database initialization completed!")

def create_default_users():
    """Create default system users"""
    print("👤 Creating default users...")
    
    # Admin user
    admin_user = User(
        username='admin',
        email='admin@ifcwalls.local',
        full_name='System Administrator',
        organization='IFC Walls',
        role='admin',
        is_active=True,
        is_verified=True
    )
    admin_user.set_password('admin123')
    db.session.add(admin_user)
    
    # Demo user
    demo_user = User(
        username='demo',
        email='demo@ifcwalls.local',
        full_name='Demo User',
        organization='Demo Company',
        role='user',
        is_active=True,
        is_verified=True
    )
    demo_user.set_password('demo123')
    db.session.add(demo_user)
    
    # Test engineer user
    test_user = User(
        username='engineer',
        email='engineer@ifcwalls.local',
        full_name='Test Engineer',
        organization='Engineering Corp',
        role='user',
        is_active=True,
        is_verified=True
    )
    test_user.set_password('engineer123')
    db.session.add(test_user)
    
    db.session.commit()
    
    # Create preferences for users
    for user in [admin_user, demo_user, test_user]:
        preferences = UserPreferences(user_id=user.id)
        if user.username == 'admin':
            preferences.theme = 'dark'
            preferences.show_statistics = True
            preferences.recent_items_count = 20
        db.session.add(preferences)
    
    db.session.commit()
    print(f"✅ Created {User.query.count()} default users")

def create_sample_data():
    """Create sample projects and data for demonstration"""
    print("📊 Creating sample data...")
    
    # Get users
    admin_user = User.query.filter_by(username='admin').first()
    demo_user = User.query.filter_by(username='demo').first()
    engineer_user = User.query.filter_by(username='engineer').first()
    
    # Sample projects for demo user
    demo_projects = [
        {
            'name': 'Residential Complex - Phase 1',
            'description': 'Modern residential building with 50 apartments',
            'project_type': 'residential',
            'location': 'San Francisco, CA',
            'client': 'Urban Development LLC',
            'tags': ['residential', 'modern', 'sustainable']
        },
        {
            'name': 'Corporate Headquarters',
            'description': '10-story office building with retail ground floor',
            'project_type': 'commercial',
            'location': 'New York, NY',
            'client': 'Tech Corp Inc',
            'tags': ['commercial', 'office', 'high-rise']
        },
        {
            'name': 'Industrial Warehouse',
            'description': 'Large distribution center with loading docks',
            'project_type': 'industrial',
            'location': 'Chicago, IL',
            'client': 'Logistics Solutions',
            'tags': ['industrial', 'warehouse', 'logistics']
        }
    ]
    
    # Sample projects for engineer user
    engineer_projects = [
        {
            'name': 'Bridge Infrastructure',
            'description': 'Highway bridge with pedestrian walkways',
            'project_type': 'infrastructure',
            'location': 'Portland, OR',
            'client': 'State Department of Transportation',
            'tags': ['infrastructure', 'bridge', 'transportation']
        },
        {
            'name': 'Shopping Mall',
            'description': 'Regional shopping center with entertainment complex',
            'project_type': 'commercial',
            'location': 'Dallas, TX',
            'client': 'Retail Development Group',
            'tags': ['commercial', 'retail', 'entertainment']
        }
    ]
    
    created_projects = []
    
    # Create demo user projects
    for project_data in demo_projects:
        project = ProjectService.create_project(
            owner_id=demo_user.id,
            **project_data
        )
        created_projects.append(project)
    
    # Create engineer user projects
    for project_data in engineer_projects:
        project = ProjectService.create_project(
            owner_id=engineer_user.id,
            **project_data
        )
        created_projects.append(project)
    
    # Create sample analyses for demonstration
    create_sample_analyses(created_projects[:3])  # First 3 projects
    
    print(f"✅ Created {len(created_projects)} sample projects")

def create_sample_analyses(projects):
    """Create sample analysis records"""
    print("🔍 Creating sample analysis records...")
    
    sample_analyses = []
    
    for i, project in enumerate(projects):
        # Create a mock IFC file record
        ifc_file = IFCFile(
            filename=f"sample_{project.name.lower().replace(' ', '_')}.ifc",
            original_filename=f"{project.name}.ifc",
            file_path=f"sample_files/sample_{i+1}.ifc",
            file_size=1024 * 1024 * (i + 1),  # Different sizes
            file_hash=f"sample_hash_{i+1}",
            project_id=project.id,
            ifc_schema='IFC4',
            project_name=project.name,
            project_description=project.description,
            application='Sample Generator',
            created_date='2024-01-15T10:00:00',
            total_entities=100 + (i * 50),
            processing_status='processed',
            processed_at=datetime.utcnow()
        )
        db.session.add(ifc_file)
        db.session.commit()
        
        # Create sample analysis results
        if i == 0:  # Residential
            walls_data = [
                {
                    'global_id': '1EXT001',
                    'name': 'Exterior Wall - North',
                    'wall_type': 'Exterior Wall - Brick',
                    'height': 3.0,
                    'width': 0.3,
                    'length': 12.0,
                    'area': 36.0,
                    'volume': 10.8,
                    'material': 'Brick',
                    'storey': 'Ground Floor',
                    'related_openings': ['Door-001', 'Window-001']
                },
                {
                    'global_id': '1INT001',
                    'name': 'Interior Wall - Kitchen',
                    'wall_type': 'Interior Wall - Drywall',
                    'height': 3.0,
                    'width': 0.15,
                    'length': 8.0,
                    'area': 24.0,
                    'volume': 3.6,
                    'material': 'Drywall',
                    'storey': 'Ground Floor',
                    'related_openings': []
                }
            ]
            building_elements = {'IfcWall': 2, 'IfcDoor': 1, 'IfcWindow': 1, 'IfcSpace': 3}
            
        elif i == 1:  # Commercial
            walls_data = [
                {
                    'global_id': '2EXT001',
                    'name': 'Curtain Wall - East',
                    'wall_type': 'Curtain Wall System',
                    'height': 4.0,
                    'width': 0.15,
                    'length': 20.0,
                    'area': 80.0,
                    'volume': 12.0,
                    'material': 'Glass/Steel',
                    'storey': 'Ground Floor',
                    'related_openings': ['Window-001', 'Window-002']
                },
                {
                    'global_id': '2CORE001',
                    'name': 'Core Wall - Concrete',
                    'wall_type': 'Structural Wall',
                    'height': 4.0,
                    'width': 0.4,
                    'length': 10.0,
                    'area': 40.0,
                    'volume': 16.0,
                    'material': 'Reinforced Concrete',
                    'storey': 'Ground Floor',
                    'related_openings': []
                }
            ]
            building_elements = {'IfcWall': 2, 'IfcDoor': 2, 'IfcWindow': 4, 'IfcSpace': 5}
            
        else:  # Industrial
            walls_data = [
                {
                    'global_id': '3EXT001',
                    'name': 'Precast Wall - North',
                    'wall_type': 'Precast Concrete Panel',
                    'height': 8.0,
                    'width': 0.4,
                    'length': 50.0,
                    'area': 400.0,
                    'volume': 160.0,
                    'material': 'Precast Concrete',
                    'storey': 'Ground Level',
                    'related_openings': []
                }
            ]
            building_elements = {'IfcWall': 1, 'IfcDoor': 1, 'IfcWindow': 0, 'IfcSpace': 2}
        
        # Create analysis record
        analysis = AnalysisService.create_analysis(
            user_id=project.owner_id,
            project_id=project.id,
            ifc_file_id=ifc_file.id,
            analysis_type='comprehensive',
            results={'walls': walls_data},
            statistics={
                'total_walls': len(walls_data),
                'walls_with_material': len([w for w in walls_data if w.get('material')]),
                'walls_with_openings': len([w for w in walls_data if w.get('related_openings')])
            },
            building_elements=building_elements,
            model_info={
                'ifc_schema': 'IFC4',
                'project_name': project.name,
                'file_size_mb': round((1024 * 1024 * (i + 1)) / (1024 * 1024), 2)
            },
            processing_time=0.5 + (i * 0.2)
        )
        sample_analyses.append(analysis)
    
    print(f"✅ Created {len(sample_analyses)} sample analyses")

def create_database_indexes():
    """Create database indexes for better performance"""
    print("⚡ Creating database indexes...")
    
    # This would typically be done through migration files
    # For now, we'll use raw SQL for custom indexes
    with db.engine.connect() as conn:
        # Index on user authentication
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)"))
        
        # Index on project queries
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_projects_owner_status ON projects(owner_id, status)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects(updated_at)"))
        
        # Index on file queries
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_ifc_files_project ON ifc_files(project_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_ifc_files_hash ON ifc_files(file_hash)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_ifc_files_status ON ifc_files(processing_status)"))
        
        # Index on analysis queries
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_analyses_user_created ON analyses(user_id, created_at)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_analyses_project ON analyses(project_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_analyses_file ON analyses(ifc_file_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_analyses_type ON analyses(analysis_type)"))
        
        conn.commit()
    
    print("✅ Database indexes created")

def export_database_schema():
    """Export database schema for documentation"""
    print("📋 Exporting database schema...")
    
    schema_info = {
        'database': 'ifc_walls.db',
        'created_at': datetime.utcnow().isoformat(),
        'tables': {}
    }
    
    # Get table information
    with db.engine.connect() as conn:
        # Get all tables
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        tables = [row[0] for row in result]
        
        for table in tables:
            if not table.startswith('sqlite_'):
                # Get table schema
                result = conn.execute(text(f"PRAGMA table_info({table})"))
                columns = []
                for row in result:
                    columns.append({
                        'name': row[1],
                        'type': row[2],
                        'not_null': bool(row[3]),
                        'primary_key': bool(row[5])
                    })
                schema_info['tables'][table] = columns
    
    # Save schema to file
    schema_path = Path('database_schema.json')
    with open(schema_path, 'w', encoding='utf-8') as f:
        json.dump(schema_info, f, indent=2)
    
    print(f"✅ Database schema exported to {schema_path}")

def main():
    """Main initialization function"""
    print("🚀 IFC Walls Database Initialization")
    print("=" * 50)
    
    app = create_app_for_init()
    
    # Initialize database
    initialize_database(app)
    
    with app.app_context():
        # Create sample data
        create_sample_data()
        
        # Create indexes
        create_database_indexes()
        
        # Export schema
        export_database_schema()
        
        # Print summary
        print("\n📊 Database Summary:")
        print(f"Users: {User.query.count()}")
        print(f"Projects: {Project.query.count()}")
        print(f"IFC Files: {IFCFile.query.count()}")
        print(f"Analyses: {Analysis.query.count()}")
        print(f"User Preferences: {UserPreferences.query.count()}")
        
        print("\n👤 Default User Accounts:")
        print("Admin: admin / admin123")
        print("Demo User: demo / demo123")
        print("Engineer: engineer / engineer123")
        
        print("\n🎉 Database initialization completed successfully!")
        print("You can now start the web application.")

if __name__ == '__main__':
    main()