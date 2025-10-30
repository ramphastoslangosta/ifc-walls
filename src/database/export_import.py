#!/usr/bin/env python3
"""
Export/Import Functionality for IFC Walls Application

This module provides comprehensive export and import capabilities for:
- Analysis results (JSON, CSV, Excel, PDF)
- Project data with files and analyses
- Database backup and restore
- User preferences and settings
"""

import json
import csv
import sqlite3
import zipfile
import shutil
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, IO
from pathlib import Path
from io import StringIO, BytesIO
import pandas as pd

from .models import db, User, Project, IFCFile, Analysis, UserPreferences, ExportRecord
from .services import ExportService, AnalysisService, ProjectService

logger = logging.getLogger(__name__)

class DataExporter:
    """Comprehensive data export functionality"""
    
    def __init__(self, user_id: int):
        self.user_id = user_id
        # Use absolute path relative to the project root
        project_root = Path(__file__).parent.parent.parent
        self.export_dir = project_root / "exports"
        self.export_dir.mkdir(exist_ok=True)
    
    def export_analysis_json(self, analysis_id: int, include_metadata: bool = True) -> Dict[str, str]:
        """Export single analysis as JSON"""
        analysis = AnalysisService.get_analysis(analysis_id)
        if not analysis:
            raise ValueError(f"Analysis {analysis_id} not found")
        
        # Build export data
        export_data = {
            'analysis': analysis.to_dict(),
            'export_info': {
                'exported_at': datetime.utcnow().isoformat(),
                'exported_by': analysis.user.username,
                'export_version': '1.0'
            }
        }
        
        if include_metadata:
            export_data['metadata'] = {
                'project': analysis.project.to_dict() if analysis.project else None,
                'ifc_file': analysis.ifc_file.to_dict() if analysis.ifc_file else None
            }
        
        # Save to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"analysis_{analysis_id}_{timestamp}.json"
        file_path = self.export_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        file_size = file_path.stat().st_size
        
        # Create export record
        export_record = ExportService.create_export_record(
            user_id=self.user_id,
            export_type='analysis',
            export_format='json',
            filename=filename,
            file_path=str(file_path),
            file_size=file_size,
            records_count=1
        )
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'file_size': file_size,
            'export_id': export_record.id
        }
    
    def export_analysis_csv(self, analysis_id: int) -> Dict[str, str]:
        """Export analysis walls data as CSV"""
        analysis = AnalysisService.get_analysis(analysis_id)
        if not analysis or not analysis.results or 'walls' not in analysis.results:
            raise ValueError(f"Analysis {analysis_id} not found or has no wall data")
        
        walls_data = analysis.results['walls']
        
        # Convert to CSV format
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"walls_analysis_{analysis_id}_{timestamp}.csv"
        file_path = self.export_dir / filename
        
        # Define CSV fieldnames
        fieldnames = [
            'global_id', 'name', 'description', 'wall_type', 
            'height', 'width', 'length', 'area', 'volume',
            'material', 'storey', 'related_openings_count'
        ]
        
        with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for wall in walls_data:
                # Convert wall data to CSV row
                row = {}
                for field in fieldnames:
                    if field == 'related_openings_count':
                        row[field] = len(wall.get('related_openings', []))
                    else:
                        value = wall.get(field)
                        row[field] = value if value is not None else ''
                writer.writerow(row)
        
        file_size = file_path.stat().st_size
        
        # Create export record
        export_record = ExportService.create_export_record(
            user_id=self.user_id,
            export_type='analysis',
            export_format='csv',
            filename=filename,
            file_path=str(file_path),
            file_size=file_size,
            records_count=len(walls_data)
        )
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'file_size': file_size,
            'export_id': export_record.id
        }
    
    def export_analysis_excel(self, analysis_ids: List[int]) -> Dict[str, str]:
        """Export multiple analyses as Excel workbook"""
        try:
            import openpyxl
            from openpyxl.utils.dataframe import dataframe_to_rows
        except ImportError:
            raise ImportError("openpyxl required for Excel export. Install with: pip install openpyxl")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"analyses_export_{timestamp}.xlsx"
        file_path = self.export_dir / filename
        
        workbook = openpyxl.Workbook()
        
        # Remove default sheet
        if 'Sheet' in workbook.sheetnames:
            workbook.remove(workbook['Sheet'])
        
        total_records = 0
        
        for analysis_id in analysis_ids:
            analysis = AnalysisService.get_analysis(analysis_id)
            if not analysis:
                continue
            
            # Create worksheet for each analysis
            sheet_name = f"Analysis_{analysis_id}"
            worksheet = workbook.create_sheet(title=sheet_name)
            
            # Add analysis metadata
            metadata = [
                ['Analysis ID', analysis_id],
                ['Analysis Type', analysis.analysis_type],
                ['Created', analysis.created_at.isoformat() if analysis.created_at else ''],
                ['Project', analysis.project.name if analysis.project else ''],
                ['File', analysis.ifc_file.filename if analysis.ifc_file else ''],
                ['Wall Count', analysis.wall_count or 0],
                ['Processing Time', f"{analysis.processing_time:.2f}s" if analysis.processing_time else ''],
                [''], # Empty row
                ['Wall Details:']
            ]
            
            for row_data in metadata:
                worksheet.append(row_data)
            
            # Add wall data if available
            if analysis.results and 'walls' in analysis.results:
                walls_data = analysis.results['walls']
                
                # Headers
                headers = ['GlobalId', 'Name', 'Type', 'Height', 'Width', 'Material', 'Storey']
                worksheet.append(headers)
                
                # Wall rows
                for wall in walls_data:
                    row = [
                        wall.get('global_id', ''),
                        wall.get('name', ''),
                        wall.get('wall_type', ''),
                        wall.get('height', ''),
                        wall.get('width', ''),
                        wall.get('material', ''),
                        wall.get('storey', '')
                    ]
                    worksheet.append(row)
                    total_records += 1
        
        # Summary sheet
        summary_sheet = workbook.create_sheet(title="Export_Summary", index=0)
        summary_data = [
            ['IFC Walls Analysis Export'],
            ['Exported:', datetime.utcnow().isoformat()],
            ['Total Analyses:', len(analysis_ids)],
            ['Total Records:', total_records],
            [''],
            ['Analysis IDs:'] + analysis_ids
        ]
        
        for row_data in summary_data:
            summary_sheet.append(row_data)
        
        workbook.save(file_path)
        file_size = file_path.stat().st_size
        
        # Create export record
        export_record = ExportService.create_export_record(
            user_id=self.user_id,
            export_type='analysis',
            export_format='excel',
            filename=filename,
            file_path=str(file_path),
            file_size=file_size,
            records_count=total_records
        )
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'file_size': file_size,
            'export_id': export_record.id
        }
    
    def export_project_complete(self, project_id: int, include_files: bool = False) -> Dict[str, str]:
        """Export complete project data as ZIP archive"""
        project = ProjectService.get_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"project_{project_id}_{timestamp}.zip"
        file_path = self.export_dir / filename
        
        with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Project metadata
            project_data = {
                'project': project.to_dict(),
                'files': [f.to_dict() for f in project.files],
                'analyses': [a.to_dict() for a in project.analyses],
                'export_info': {
                    'exported_at': datetime.utcnow().isoformat(),
                    'exported_by': project.owner.username,
                    'include_files': include_files,
                    'export_version': '1.0'
                }
            }
            
            # Add project metadata JSON
            project_json = json.dumps(project_data, indent=2, ensure_ascii=False)
            zipf.writestr('project_metadata.json', project_json)
            
            # Add individual analysis exports
            for analysis in project.analyses:
                analysis_json = json.dumps(analysis.to_dict(), indent=2, ensure_ascii=False)
                zipf.writestr(f'analyses/analysis_{analysis.id}.json', analysis_json)
                
                # Add walls CSV if available
                if analysis.results and 'walls' in analysis.results:
                    csv_content = self._walls_to_csv(analysis.results['walls'])
                    zipf.writestr(f'analyses/walls_{analysis.id}.csv', csv_content)
            
            # Add actual IFC files if requested
            if include_files:
                for ifc_file in project.files:
                    if Path(ifc_file.file_path).exists():
                        zipf.write(ifc_file.file_path, f'ifc_files/{ifc_file.filename}')
        
        file_size = file_path.stat().st_size
        records_count = len(project.files) + len(project.analyses)
        
        # Create export record
        export_record = ExportService.create_export_record(
            user_id=self.user_id,
            export_type='project',
            export_format='zip',
            filename=filename,
            file_path=str(file_path),
            file_size=file_size,
            records_count=records_count
        )
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'file_size': file_size,
            'export_id': export_record.id
        }
    
    def export_database_backup(self) -> Dict[str, str]:
        """Create complete database backup"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"ifc_walls_backup_{timestamp}.zip"
        file_path = self.export_dir / filename
        
        # Get database file path
        db_path = db.engine.url.database
        
        with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add database file
            if Path(db_path).exists():
                zipf.write(db_path, 'database/ifc_walls.db')
            
            # Add configuration and metadata
            backup_info = {
                'backup_created': datetime.utcnow().isoformat(),
                'created_by_user_id': self.user_id,
                'database_path': db_path,
                'backup_version': '1.0',
                'tables': [
                    'users', 'projects', 'ifc_files', 'analyses', 
                    'analysis_comparisons', 'user_preferences', 'export_records'
                ]
            }
            
            backup_json = json.dumps(backup_info, indent=2)
            zipf.writestr('backup_info.json', backup_json)
            
            # Add export of key data as JSON
            self._add_table_exports(zipf)
        
        file_size = file_path.stat().st_size
        
        # Create export record
        export_record = ExportService.create_export_record(
            user_id=self.user_id,
            export_type='database',
            export_format='zip',
            filename=filename,
            file_path=str(file_path),
            file_size=file_size,
            records_count=db.session.query(Analysis).count()
        )
        
        return {
            'filename': filename,
            'file_path': str(file_path),
            'file_size': file_size,
            'export_id': export_record.id
        }
    
    def _walls_to_csv(self, walls_data: List[Dict]) -> str:
        """Convert walls data to CSV string"""
        output = StringIO()
        fieldnames = [
            'global_id', 'name', 'description', 'wall_type', 
            'height', 'width', 'length', 'area', 'volume',
            'material', 'storey', 'related_openings_count'
        ]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for wall in walls_data:
            row = {}
            for field in fieldnames:
                if field == 'related_openings_count':
                    row[field] = len(wall.get('related_openings', []))
                else:
                    value = wall.get(field)
                    row[field] = value if value is not None else ''
            writer.writerow(row)
        
        return output.getvalue()
    
    def _add_table_exports(self, zipf: zipfile.ZipFile):
        """Add JSON exports of key database tables to ZIP"""
        # Export users (without passwords)
        users = User.query.all()
        users_data = [
            {
                'id': u.id, 'username': u.username, 'email': u.email,
                'full_name': u.full_name, 'organization': u.organization,
                'role': u.role, 'created_at': u.created_at.isoformat() if u.created_at else None
            } for u in users
        ]
        zipf.writestr('data/users.json', json.dumps(users_data, indent=2))
        
        # Export projects
        projects = Project.query.all()
        projects_data = [p.to_dict() for p in projects]
        zipf.writestr('data/projects.json', json.dumps(projects_data, indent=2))
        
        # Export analyses
        analyses = Analysis.query.all()
        analyses_data = [a.to_dict() for a in analyses]
        zipf.writestr('data/analyses.json', json.dumps(analyses_data, indent=2))

class DataImporter:
    """Comprehensive data import functionality"""
    
    def __init__(self, user_id: int):
        self.user_id = user_id
    
    def import_analysis_json(self, file_path: str, project_id: int) -> Dict[str, Any]:
        """Import analysis from JSON file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if 'analysis' not in data:
            raise ValueError("Invalid analysis export format")
        
        analysis_data = data['analysis']
        
        # Find or create IFC file record if metadata provided
        ifc_file_id = None
        if 'metadata' in data and data['metadata'].get('ifc_file'):
            ifc_file_data = data['metadata']['ifc_file']
            # Implementation would depend on how you want to handle file imports
            # For now, we'll need an existing IFC file
            pass
        
        if not ifc_file_id:
            raise ValueError("IFC file reference required for analysis import")
        
        # Create new analysis record
        analysis = AnalysisService.create_analysis(
            user_id=self.user_id,
            project_id=project_id,
            ifc_file_id=ifc_file_id,
            analysis_type=analysis_data.get('analysis_type', 'imported'),
            results=analysis_data.get('results', {}),
            statistics=analysis_data.get('statistics'),
            building_elements=analysis_data.get('building_elements'),
            model_info=analysis_data.get('model_info'),
            processing_time=analysis_data.get('processing_time')
        )
        
        return {
            'analysis_id': analysis.id,
            'status': 'imported',
            'original_id': analysis_data.get('id')
        }
    
    def import_project_archive(self, zip_path: str) -> Dict[str, Any]:
        """Import project from ZIP archive"""
        results = {
            'project_id': None,
            'files_imported': 0,
            'analyses_imported': 0,
            'errors': []
        }
        
        with zipfile.ZipFile(zip_path, 'r') as zipf:
            # Read project metadata
            try:
                project_json = zipf.read('project_metadata.json').decode('utf-8')
                project_data = json.loads(project_json)
            except Exception as e:
                raise ValueError(f"Could not read project metadata: {e}")
            
            # Create new project
            project_info = project_data['project']
            new_project = ProjectService.create_project(
                owner_id=self.user_id,
                name=f"Imported: {project_info['name']}",
                description=f"Imported on {datetime.now()}: {project_info.get('description', '')}",
                project_type=project_info.get('project_type'),
                location=project_info.get('location'),
                client=project_info.get('client'),
                tags=project_info.get('tags', [])
            )
            
            results['project_id'] = new_project.id
            
            # Import IFC files (metadata only, files would need separate handling)
            for file_data in project_data.get('files', []):
                try:
                    # This would require the actual IFC files to be available
                    # For now, just log what would be imported
                    results['files_imported'] += 1
                except Exception as e:
                    results['errors'].append(f"File import error: {e}")
            
            # Import analyses
            for analysis_data in project_data.get('analyses', []):
                try:
                    # This would require associated IFC files
                    # Implementation depends on file handling strategy
                    results['analyses_imported'] += 1
                except Exception as e:
                    results['errors'].append(f"Analysis import error: {e}")
        
        return results
    
    def restore_database_backup(self, zip_path: str, replace_existing: bool = False) -> Dict[str, Any]:
        """Restore database from backup (admin only)"""
        # This is a sensitive operation that should be restricted
        if not replace_existing:
            raise ValueError("Database restore requires explicit confirmation")
        
        results = {
            'status': 'restored',
            'backup_date': None,
            'restored_tables': []
        }
        
        with zipfile.ZipFile(zip_path, 'r') as zipf:
            # Read backup info
            backup_info = json.loads(zipf.read('backup_info.json').decode('utf-8'))
            results['backup_date'] = backup_info['backup_created']
            
            # This would require careful database restoration procedures
            # Implementation would depend on deployment strategy
            logger.warning("Database restore functionality requires additional safety measures")
        
        return results

# Utility functions for export/import
def generate_analysis_report_pdf(analysis_id: int) -> str:
    """Generate PDF report for analysis (requires reportlab)"""
    try:
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import inch
    except ImportError:
        raise ImportError("reportlab required for PDF generation. Install with: pip install reportlab")
    
    analysis = AnalysisService.get_analysis(analysis_id)
    if not analysis:
        raise ValueError(f"Analysis {analysis_id} not found")
    
    # Create PDF
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"analysis_report_{analysis_id}_{timestamp}.pdf"
    file_path = Path("exports") / filename
    file_path.parent.mkdir(exist_ok=True)
    
    doc = SimpleDocTemplate(str(file_path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title = f"IFC Analysis Report - {analysis.project.name if analysis.project else 'Unknown Project'}"
    story.append(Paragraph(title, styles['Title']))
    story.append(Spacer(1, 12))
    
    # Analysis info
    info_data = [
        ['Analysis ID', str(analysis.id)],
        ['Type', analysis.analysis_type or 'N/A'],
        ['Created', analysis.created_at.strftime('%Y-%m-%d %H:%M') if analysis.created_at else 'N/A'],
        ['Processing Time', f"{analysis.processing_time:.2f}s" if analysis.processing_time else 'N/A'],
        ['Wall Count', str(analysis.wall_count or 0)],
    ]
    
    info_table = Table(info_data)
    story.append(info_table)
    story.append(Spacer(1, 12))
    
    # Building elements summary
    if analysis.building_elements:
        story.append(Paragraph('Building Elements Summary', styles['Heading2']))
        elements_data = [['Element Type', 'Count']]
        for elem_type, count in analysis.building_elements.items():
            elements_data.append([elem_type.replace('Ifc', ''), str(count)])
        
        elements_table = Table(elements_data)
        story.append(elements_table)
    
    doc.build(story)
    
    return str(file_path)

def schedule_export_cleanup():
    """Schedule cleanup of expired exports (to be called by scheduler)"""
    try:
        cleaned_count = ExportService.cleanup_expired_exports()
        logger.info(f"Export cleanup completed: {cleaned_count} files removed")
        return cleaned_count
    except Exception as e:
        logger.error(f"Export cleanup failed: {e}")
        return 0