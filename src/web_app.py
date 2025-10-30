#!/usr/bin/env python3
"""
IFC Web Interface

A Flask web application for analyzing IFC files through a user-friendly interface.
"""

import os
import json
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from flask import Flask, request, render_template, jsonify, send_file, flash, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge

try:
    from .ifc_extractor import IFCExtractor, WallInfo
    from .formatters import OutputFormatter, CSVExporter, ReportGenerator
    from .batch_processor import BatchProcessor
except ImportError:
    from ifc_extractor import IFCExtractor, WallInfo
    from formatters import OutputFormatter, CSVExporter, ReportGenerator
    from batch_processor import BatchProcessor

app = Flask(__name__)
app.secret_key = 'ifc_analysis_secret_key_change_in_production'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Configuration
UPLOAD_FOLDER = Path('uploads')
RESULTS_FOLDER = Path('results')
ALLOWED_EXTENSIONS = {'.ifc'}

# Create directories
UPLOAD_FOLDER.mkdir(exist_ok=True)
RESULTS_FOLDER.mkdir(exist_ok=True)

def allowed_file(filename: str) -> bool:
    """Check if file extension is allowed."""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS

def get_file_size_mb(file_path: Path) -> float:
    """Get file size in MB."""
    return file_path.stat().st_size / (1024 * 1024)

@app.route('/')
def index():
    """Main page with file upload."""
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    """Handle file upload and redirect to analysis."""
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('index'))
    
    if file and allowed_file(file.filename):
        try:
            # Save uploaded file
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_filename = f"{timestamp}_{filename}"
            file_path = UPLOAD_FOLDER / safe_filename
            file.save(str(file_path))
            
            # Check file size
            file_size = get_file_size_mb(file_path)
            if file_size > 50:  # Warn for large files
                flash(f'Large file detected ({file_size:.1f}MB). Processing may take longer.', 'warning')
            
            return redirect(url_for('analyze_file', filename=safe_filename))
            
        except RequestEntityTooLarge:
            flash('File too large. Maximum size is 100MB.', 'error')
            return redirect(url_for('index'))
        except Exception as e:
            flash(f'Error uploading file: {str(e)}', 'error')
            return redirect(url_for('index'))
    else:
        flash('Invalid file type. Please upload an IFC file.', 'error')
        return redirect(url_for('index'))

@app.route('/analyze/<filename>')
def analyze_file(filename: str):
    """Display analysis results for uploaded file."""
    file_path = UPLOAD_FOLDER / filename
    
    if not file_path.exists():
        flash('File not found', 'error')
        return redirect(url_for('index'))
    
    try:
        # Extract IFC data
        extractor = IFCExtractor(file_path)
        walls = extractor.get_detailed_wall_info()
        summary = extractor.get_building_elements_summary()
        model_info = extractor.get_model_info()
        
        # Prepare data for templates
        analysis_data = {
            'filename': filename,
            'model_info': model_info,
            'summary': summary,
            'walls': walls[:50],  # Limit for display
            'total_walls': len(walls),
            'wall_stats': get_wall_statistics(walls),
            'material_distribution': get_material_distribution(walls),
            'storey_distribution': get_storey_distribution(walls)
        }
        
        return render_template('analysis.html', data=analysis_data)
        
    except Exception as e:
        flash(f'Error analyzing file: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/api/analyze/<filename>')
def api_analyze(filename: str):
    """API endpoint for file analysis."""
    file_path = UPLOAD_FOLDER / filename
    
    if not file_path.exists():
        return jsonify({'error': 'File not found'}), 404
    
    try:
        extractor = IFCExtractor(file_path)
        walls = extractor.get_detailed_wall_info()
        summary = extractor.get_building_elements_summary()
        model_info = extractor.get_model_info()
        
        # Convert WallInfo objects to dictionaries
        walls_data = []
        for wall in walls:
            wall_dict = {
                'global_id': wall.global_id,
                'name': wall.name,
                'description': wall.description,
                'wall_type': wall.wall_type,
                'height': wall.height,
                'width': wall.width,
                'length': wall.length,
                'area': wall.area,
                'volume': wall.volume,
                'material': wall.material,
                'storey': wall.storey,
                'related_openings': wall.related_openings,
                'related_spaces': wall.related_spaces
            }
            walls_data.append(wall_dict)
        
        response_data = {
            'model_info': model_info,
            'building_elements': summary,
            'walls': walls_data,
            'statistics': {
                'total_walls': len(walls),
                'walls_with_material': len([w for w in walls if w.material]),
                'walls_with_openings': len([w for w in walls if w.related_openings]),
                'material_distribution': get_material_distribution(walls),
                'storey_distribution': get_storey_distribution(walls)
            }
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/export/<filename>/<format>')
def export_data(filename: str, format: str):
    """Export analysis results in various formats."""
    file_path = UPLOAD_FOLDER / filename
    
    if not file_path.exists():
        return jsonify({'error': 'File not found'}), 404
    
    try:
        extractor = IFCExtractor(file_path)
        walls = extractor.get_detailed_wall_info()
        
        if format == 'csv':
            # Generate CSV
            export_filename = f"walls_{Path(filename).stem}.csv"
            export_path = RESULTS_FOLDER / export_filename
            CSVExporter.export_walls_csv(walls, export_path)
            
            return send_file(
                str(export_path),
                as_attachment=True,
                download_name=export_filename,
                mimetype='text/csv'
            )
        
        elif format == 'json':
            # Generate JSON
            walls_json = OutputFormatter.format_detailed_walls_json(walls)
            export_filename = f"walls_{Path(filename).stem}.json"
            export_path = RESULTS_FOLDER / export_filename
            
            with open(export_path, 'w') as f:
                f.write(walls_json)
            
            return send_file(
                str(export_path),
                as_attachment=True,
                download_name=export_filename,
                mimetype='application/json'
            )
        
        elif format == 'report':
            # Generate comprehensive report
            summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            report = ReportGenerator.generate_comprehensive_report(walls, summary, model_info)
            
            export_filename = f"report_{Path(filename).stem}.txt"
            export_path = RESULTS_FOLDER / export_filename
            
            with open(export_path, 'w') as f:
                f.write(report)
            
            return send_file(
                str(export_path),
                as_attachment=True,
                download_name=export_filename,
                mimetype='text/plain'
            )
        
        else:
            return jsonify({'error': 'Invalid export format'}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/batch')
def batch_upload():
    """Batch upload interface."""
    return render_template('batch.html')

@app.route('/batch/upload', methods=['POST'])
def batch_upload_files():
    """Handle batch file upload."""
    files = request.files.getlist('files')
    
    if not files or all(f.filename == '' for f in files):
        flash('No files selected', 'error')
        return redirect(url_for('batch_upload'))
    
    uploaded_files = []
    errors = []
    
    for file in files:
        if file.filename and allowed_file(file.filename):
            try:
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                safe_filename = f"{timestamp}_{filename}"
                file_path = UPLOAD_FOLDER / safe_filename
                file.save(str(file_path))
                uploaded_files.append(safe_filename)
            except Exception as e:
                errors.append(f"Error uploading {file.filename}: {str(e)}")
        else:
            errors.append(f"Invalid file type: {file.filename}")
    
    if errors:
        for error in errors:
            flash(error, 'error')
    
    if uploaded_files:
        flash(f'Successfully uploaded {len(uploaded_files)} files', 'success')
        return redirect(url_for('batch_analyze', filenames=','.join(uploaded_files)))
    else:
        return redirect(url_for('batch_upload'))

@app.route('/batch/analyze/<filenames>')
def batch_analyze(filenames: str):
    """Display batch analysis results."""
    file_list = filenames.split(',')
    file_paths = [UPLOAD_FOLDER / fname for fname in file_list]
    
    # Filter existing files
    existing_files = [fp for fp in file_paths if fp.exists()]
    
    if not existing_files:
        flash('No valid files found', 'error')
        return redirect(url_for('batch_upload'))
    
    try:
        # Process files using batch processor
        processor = BatchProcessor(max_workers=4)
        results = processor.process_files(existing_files)
        
        # Generate summary
        summary_report = processor.generate_summary_report(results)
        
        batch_data = {
            'filenames': file_list,
            'results': results,
            'summary_report': summary_report,
            'successful_count': len([r for r in results if r['success']]),
            'failed_count': len([r for r in results if not r['success']]),
            'total_walls': sum(r.get('wall_count', 0) for r in results if r['success'])
        }
        
        return render_template('batch_results.html', data=batch_data)
        
    except Exception as e:
        flash(f'Error processing batch: {str(e)}', 'error')
        return redirect(url_for('batch_upload'))

def get_wall_statistics(walls: List[WallInfo]) -> Dict[str, Any]:
    """Generate wall statistics for web display."""
    if not walls:
        return {}
    
    total_walls = len(walls)
    return {
        'total': total_walls,
        'with_names': len([w for w in walls if w.name]),
        'with_materials': len([w for w in walls if w.material]),
        'with_openings': len([w for w in walls if w.related_openings]),
        'dimensions': {
            'heights': [w.height for w in walls if w.height is not None],
            'widths': [w.width for w in walls if w.width is not None],
            'areas': [w.area for w in walls if w.area is not None]
        }
    }

def get_material_distribution(walls: List[WallInfo]) -> List[Dict[str, Any]]:
    """Get material distribution for charts."""
    materials = {}
    total_walls = len(walls)
    
    for wall in walls:
        if wall.material:
            materials[wall.material] = materials.get(wall.material, 0) + 1
    
    return [
        {
            'name': material,
            'count': count,
            'percentage': round(count / total_walls * 100, 1) if total_walls > 0 else 0
        }
        for material, count in sorted(materials.items(), key=lambda x: x[1], reverse=True)
    ]

def get_storey_distribution(walls: List[WallInfo]) -> List[Dict[str, Any]]:
    """Get storey distribution for charts."""
    storeys = {}
    total_walls = len(walls)
    
    for wall in walls:
        if wall.storey:
            storeys[wall.storey] = storeys.get(wall.storey, 0) + 1
    
    return [
        {
            'name': storey,
            'count': count,
            'percentage': round(count / total_walls * 100, 1) if total_walls > 0 else 0
        }
        for storey, count in sorted(storeys.items())
    ]

@app.errorhandler(404)
def not_found(error):
    return render_template('error.html', error='Page not found'), 404

@app.errorhandler(500)
def server_error(error):
    return render_template('error.html', error='Internal server error'), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)
