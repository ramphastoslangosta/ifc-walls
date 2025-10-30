#!/usr/bin/env python3
"""
Formatters Module

This module contains classes and functions for formatting and outputting IFC data
in various formats (JSON, CSV, tables, etc.).
"""

import json
import csv
from io import StringIO
from typing import List, Dict, Any
from pathlib import Path

try:
    from .ifc_extractor import WallInfo
except ImportError:
    from ifc_extractor import WallInfo


class OutputFormatter:
    """Base class for output formatters."""
    
    @staticmethod
    def format_wall_ids(wall_ids: List[str], title: str = None) -> str:
        """Format simple wall ID list."""
        if title:
            output = f"{title}:\n"
        else:
            output = f"Found {len(wall_ids)} walls:\n"
        
        if not wall_ids:
            output += "No walls found in the IFC file.\n"
            return output
        
        for i, wall_id in enumerate(wall_ids, 1):
            output += f"{i:3d}. {wall_id}\n"
        
        return output
    
    @staticmethod
    def format_wall_ids_json(wall_ids: List[str]) -> str:
        """Format wall IDs as JSON."""
        return json.dumps({
            "wall_ids": wall_ids,
            "count": len(wall_ids)
        }, indent=2)
    
    @staticmethod
    def format_detailed_walls_table(walls: List[WallInfo]) -> str:
        """Format detailed wall information as a table."""
        if not walls:
            return "No walls found in the IFC file.\n"
        
        output = f"Found {len(walls)} walls:\n\n"
        
        # Table header
        header = f"{'No.':<4} {'GlobalId':<22} {'Name':<20} {'Type':<15} {'Height':<8} {'Width':<8} {'Material':<15} {'Storey':<10}\n"
        output += header
        output += "=" * len(header) + "\n"
        
        # Table rows
        for i, wall in enumerate(walls, 1):
            name = (wall.name or "N/A")[:19]
            wall_type = (wall.wall_type or "N/A")[:14]
            height = f"{wall.height:.2f}" if wall.height else "N/A"
            width = f"{wall.width:.2f}" if wall.width else "N/A"
            material = (wall.material or "N/A")[:14]
            storey = (wall.storey or "N/A")[:9]
            
            row = f"{i:<4} {wall.global_id:<22} {name:<20} {wall_type:<15} {height:<8} {width:<8} {material:<15} {storey:<10}\n"
            output += row
        
        return output
    
    @staticmethod
    def format_detailed_walls_json(walls: List[WallInfo]) -> str:
        """Format detailed wall information as JSON."""
        walls_data = []
        for wall in walls:
            wall_dict = {
                "global_id": wall.global_id,
                "name": wall.name,
                "description": wall.description,
                "wall_type": wall.wall_type,
                "dimensions": {
                    "height": wall.height,
                    "width": wall.width,
                    "length": wall.length,
                    "area": wall.area,
                    "volume": wall.volume
                },
                "material": wall.material,
                "storey": wall.storey,
                "related_openings": wall.related_openings,
                "related_spaces": wall.related_spaces
            }
            walls_data.append(wall_dict)
        
        return json.dumps({
            "walls": walls_data,
            "count": len(walls),
            "summary": {
                "total_walls": len(walls),
                "walls_with_material": len([w for w in walls if w.material]),
                "walls_with_openings": len([w for w in walls if w.related_openings])
            }
        }, indent=2)
    
    @staticmethod
    def format_building_summary(summary: Dict[str, int], model_info: Dict[str, Any]) -> str:
        """Format building elements summary."""
        output = "IFC Model Summary:\n"
        output += "=" * 50 + "\n"
        
        # Model information
        output += f"File: {model_info.get('file_path', 'N/A')}\n"
        output += f"Project: {model_info.get('project_name', 'N/A')}\n"
        output += f"IFC Schema: {model_info.get('ifc_schema', 'N/A')}\n"
        output += f"File Size: {model_info.get('file_size_mb', 'N/A')} MB\n"
        output += f"Total Entities: {model_info.get('total_entities', 'N/A')}\n\n"
        
        # Building elements count
        output += "Building Elements:\n"
        output += "-" * 30 + "\n"
        
        for element_type, count in summary.items():
            clean_name = element_type.replace('Ifc', '')
            output += f"{clean_name:<15}: {count:>6}\n"
        
        return output
    
    @staticmethod
    def format_wall_statistics(walls: List[WallInfo]) -> str:
        """Generate statistical analysis of walls."""
        if not walls:
            return "No walls found for statistical analysis.\n"
        
        output = "Wall Statistics:\n"
        output += "=" * 40 + "\n"
        
        # Basic counts
        total_walls = len(walls)
        walls_with_names = len([w for w in walls if w.name])
        walls_with_material = len([w for w in walls if w.material])
        walls_with_openings = len([w for w in walls if w.related_openings])
        
        output += f"Total Walls: {total_walls}\n"
        output += f"Named Walls: {walls_with_names} ({walls_with_names/total_walls*100:.1f}%)\n"
        output += f"With Material: {walls_with_material} ({walls_with_material/total_walls*100:.1f}%)\n"
        output += f"With Openings: {walls_with_openings} ({walls_with_openings/total_walls*100:.1f}%)\n\n"
        
        # Material distribution
        materials = {}
        for wall in walls:
            if wall.material:
                materials[wall.material] = materials.get(wall.material, 0) + 1
        
        if materials:
            output += "Material Distribution:\n"
            output += "-" * 25 + "\n"
            for material, count in sorted(materials.items(), key=lambda x: x[1], reverse=True):
                percentage = count / total_walls * 100
                output += f"{material:<20}: {count:>3} ({percentage:>5.1f}%)\n"
            output += "\n"
        
        # Storey distribution
        storeys = {}
        for wall in walls:
            if wall.storey:
                storeys[wall.storey] = storeys.get(wall.storey, 0) + 1
        
        if storeys:
            output += "Storey Distribution:\n"
            output += "-" * 20 + "\n"
            for storey, count in sorted(storeys.items()):
                percentage = count / total_walls * 100
                output += f"{storey:<15}: {count:>3} ({percentage:>5.1f}%)\n"
            output += "\n"
        
        # Dimensional statistics
        heights = [w.height for w in walls if w.height is not None]
        widths = [w.width for w in walls if w.width is not None]
        areas = [w.area for w in walls if w.area is not None]
        
        if heights:
            output += f"Height Statistics (n={len(heights)}):\n"
            output += f"  Min: {min(heights):.2f}, Max: {max(heights):.2f}, Avg: {sum(heights)/len(heights):.2f}\n\n"
        
        if widths:
            output += f"Width Statistics (n={len(widths)}):\n"
            output += f"  Min: {min(widths):.2f}, Max: {max(widths):.2f}, Avg: {sum(widths)/len(widths):.2f}\n\n"
        
        if areas:
            total_area = sum(areas)
            output += f"Area Statistics (n={len(areas)}):\n"
            output += f"  Total Area: {total_area:.2f}\n"
            output += f"  Min: {min(areas):.2f}, Max: {max(areas):.2f}, Avg: {sum(areas)/len(areas):.2f}\n"
        
        return output
    
    @staticmethod
    def calculate_wall_statistics(walls: List[WallInfo]) -> Dict[str, Any]:
        """Calculate wall statistics as data for database storage."""
        if not walls:
            return {
                'total_walls': 0,
                'walls_with_names': 0,
                'walls_with_material': 0,
                'walls_with_openings': 0,
                'material_distribution': {},
                'storey_distribution': {},
                'dimensional_stats': {}
            }
        
        total_walls = len(walls)
        walls_with_names = len([w for w in walls if w.name])
        walls_with_material = len([w for w in walls if w.material])
        walls_with_openings = len([w for w in walls if w.related_openings])
        
        # Material distribution
        materials = {}
        for wall in walls:
            if wall.material:
                materials[wall.material] = materials.get(wall.material, 0) + 1
        
        # Storey distribution
        storeys = {}
        for wall in walls:
            if wall.storey:
                storeys[wall.storey] = storeys.get(wall.storey, 0) + 1
        
        # Dimensional statistics
        heights = [w.height for w in walls if w.height is not None]
        widths = [w.width for w in walls if w.width is not None]
        areas = [w.area for w in walls if w.area is not None]
        volumes = [w.volume for w in walls if w.volume is not None]
        
        dimensional_stats = {}
        if heights:
            dimensional_stats['height'] = {
                'count': len(heights),
                'min': min(heights),
                'max': max(heights),
                'avg': sum(heights) / len(heights)
            }
        
        if widths:
            dimensional_stats['width'] = {
                'count': len(widths),
                'min': min(widths),
                'max': max(widths),
                'avg': sum(widths) / len(widths)
            }
        
        if areas:
            dimensional_stats['area'] = {
                'count': len(areas),
                'min': min(areas),
                'max': max(areas),
                'avg': sum(areas) / len(areas),
                'total': sum(areas)
            }
        
        if volumes:
            dimensional_stats['volume'] = {
                'count': len(volumes),
                'min': min(volumes),
                'max': max(volumes),
                'avg': sum(volumes) / len(volumes),
                'total': sum(volumes)
            }
        
        return {
            'total_walls': total_walls,
            'walls_with_names': walls_with_names,
            'walls_with_material': walls_with_material,
            'walls_with_openings': walls_with_openings,
            'material_distribution': materials,
            'storey_distribution': storeys,
            'dimensional_stats': dimensional_stats
        }


class CSVExporter:
    """Export IFC data to CSV format."""
    
    @staticmethod
    def export_walls_csv(walls: List[WallInfo], output_path: Path) -> None:
        """Export detailed wall information to CSV."""
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                'global_id', 'name', 'description', 'wall_type',
                'height', 'width', 'length', 'area', 'volume',
                'material', 'storey', 'related_openings_count'
            ]
            
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for wall in walls:
                writer.writerow({
                    'global_id': wall.global_id,
                    'name': wall.name or '',
                    'description': wall.description or '',
                    'wall_type': wall.wall_type or '',
                    'height': wall.height if wall.height is not None else '',
                    'width': wall.width if wall.width is not None else '',
                    'length': wall.length if wall.length is not None else '',
                    'area': wall.area if wall.area is not None else '',
                    'volume': wall.volume if wall.volume is not None else '',
                    'material': wall.material or '',
                    'storey': wall.storey or '',
                    'related_openings_count': len(wall.related_openings)
                })
    
    @staticmethod
    def get_walls_csv_string(walls: List[WallInfo]) -> str:
        """Get wall data as CSV string."""
        output = StringIO()
        fieldnames = [
            'global_id', 'name', 'description', 'wall_type',
            'height', 'width', 'length', 'area', 'volume',
            'material', 'storey', 'related_openings_count'
        ]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for wall in walls:
            writer.writerow({
                'global_id': wall.global_id,
                'name': wall.name or '',
                'description': wall.description or '',
                'wall_type': wall.wall_type or '',
                'height': wall.height if wall.height is not None else '',
                'width': wall.width if wall.width is not None else '',
                'length': wall.length if wall.length is not None else '',
                'area': wall.area if wall.area is not None else '',
                'volume': wall.volume if wall.volume is not None else '',
                'material': wall.material or '',
                'storey': wall.storey or '',
                'related_openings_count': len(wall.related_openings)
            })
        
        return output.getvalue()


class ReportGenerator:
    """Generate comprehensive reports combining multiple data sources."""
    
    @staticmethod
    def generate_comprehensive_report(walls: List[WallInfo], summary: Dict[str, int], 
                                    model_info: Dict[str, Any]) -> str:
        """Generate a comprehensive report combining all available information."""
        output = "IFC COMPREHENSIVE ANALYSIS REPORT\n"
        output += "=" * 60 + "\n\n"
        
        # Model overview
        output += OutputFormatter.format_building_summary(summary, model_info)
        output += "\n" + "=" * 60 + "\n\n"
        
        # Wall statistics
        output += OutputFormatter.format_wall_statistics(walls)
        output += "\n" + "=" * 60 + "\n\n"
        
        # Detailed wall table (limit to first 20 for readability)
        display_walls = walls[:20]
        if len(walls) > 20:
            output += f"Detailed Wall Information (showing first 20 of {len(walls)}):\n\n"
        else:
            output += "Detailed Wall Information:\n\n"
        
        output += OutputFormatter.format_detailed_walls_table(display_walls)
        
        if len(walls) > 20:
            output += f"\n... and {len(walls) - 20} more walls.\n"
        
        return output