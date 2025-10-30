#!/usr/bin/env python3
"""
IFC Building Elements Extractor

An advanced CLI tool to read IFC files and extract comprehensive information
about walls and other building elements with various output formats and analysis options.
"""

import argparse
import sys
from pathlib import Path

try:
    from .ifc_extractor import IFCExtractor
    from .formatters import OutputFormatter, CSVExporter, ReportGenerator
except ImportError:
    # Handle direct execution
    from ifc_extractor import IFCExtractor
    from formatters import OutputFormatter, CSVExporter, ReportGenerator


def main():
    parser = argparse.ArgumentParser(
        description="Advanced IFC building elements extractor with comprehensive analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s building.ifc                    # Simple wall ID list
  %(prog)s building.ifc --detailed          # Detailed wall information
  %(prog)s building.ifc --analysis          # Statistical analysis
  %(prog)s building.ifc --summary           # Building elements summary
  %(prog)s building.ifc --format json       # JSON output
  %(prog)s building.ifc --export walls.csv  # Export to CSV
  %(prog)s building.ifc --report            # Comprehensive report
        """
    )
    
    # Main arguments
    parser.add_argument(
        "ifc_file",
        type=Path,
        help="Path to the IFC file"
    )
    
    # Output mode options (mutually exclusive)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--detailed", "-d",
        action="store_true",
        help="Show detailed wall information (name, type, dimensions, material)"
    )
    mode_group.add_argument(
        "--analysis", "-a",
        action="store_true",
        help="Show statistical analysis of walls"
    )
    mode_group.add_argument(
        "--summary", "-s",
        action="store_true",
        help="Show building elements summary"
    )
    mode_group.add_argument(
        "--report", "-r",
        action="store_true",
        help="Generate comprehensive analysis report"
    )
    
    # Format options
    parser.add_argument(
        "--format",
        choices=["list", "table", "json", "csv"],
        default="list",
        help="Output format (default: list)"
    )
    
    # Export options
    parser.add_argument(
        "--export",
        type=Path,
        help="Export detailed wall data to CSV file"
    )
    
    # Additional options
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of walls to display (for large models)"
    )
    
    args = parser.parse_args()
    
    # Validate file exists
    if not args.ifc_file.exists():
        print(f"Error: File '{args.ifc_file}' does not exist")
        sys.exit(1)
    
    if not args.ifc_file.suffix.lower() == '.ifc':
        print(f"Warning: File '{args.ifc_file}' does not have .ifc extension")
    
    try:
        # Initialize extractor
        extractor = IFCExtractor(args.ifc_file)
        
        # Handle different modes
        if args.summary:
            # Building elements summary
            summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            
            if args.format == "json":
                import json
                output_data = {
                    "model_info": model_info,
                    "building_elements": summary
                }
                print(json.dumps(output_data, indent=2))
            else:
                print(OutputFormatter.format_building_summary(summary, model_info))
        
        elif args.report:
            # Comprehensive report
            walls = extractor.get_detailed_wall_info()
            summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            
            if args.limit:
                walls = walls[:args.limit]
            
            report = ReportGenerator.generate_comprehensive_report(walls, summary, model_info)
            print(report)
        
        elif args.analysis:
            # Statistical analysis
            walls = extractor.get_detailed_wall_info()
            
            if args.limit:
                walls = walls[:args.limit]
            
            if args.format == "json":
                import json
                # Create analysis data structure
                total_walls = len(walls)
                analysis_data = {
                    "total_walls": total_walls,
                    "walls_with_material": len([w for w in walls if w.material]),
                    "walls_with_openings": len([w for w in walls if w.related_openings]),
                    "materials": {},
                    "storeys": {}
                }
                
                # Material distribution
                for wall in walls:
                    if wall.material:
                        analysis_data["materials"][wall.material] = analysis_data["materials"].get(wall.material, 0) + 1
                
                # Storey distribution  
                for wall in walls:
                    if wall.storey:
                        analysis_data["storeys"][wall.storey] = analysis_data["storeys"].get(wall.storey, 0) + 1
                
                print(json.dumps(analysis_data, indent=2))
            else:
                print(OutputFormatter.format_wall_statistics(walls))
        
        elif args.detailed:
            # Detailed wall information
            walls = extractor.get_detailed_wall_info()
            
            if args.limit:
                walls = walls[:args.limit]
            
            if args.format == "json":
                print(OutputFormatter.format_detailed_walls_json(walls))
            elif args.format == "csv":
                print(CSVExporter.get_walls_csv_string(walls))
            else:
                print(OutputFormatter.format_detailed_walls_table(walls))
        
        else:
            # Default: simple wall IDs
            wall_ids = extractor.get_wall_ids()
            
            if args.limit:
                wall_ids = wall_ids[:args.limit]
            
            title = f"Found {len(wall_ids)} walls in '{args.ifc_file.name}'"
            
            if args.format == "json":
                print(OutputFormatter.format_wall_ids_json(wall_ids))
            else:
                print(OutputFormatter.format_wall_ids(wall_ids, title))
        
        # Handle export option
        if args.export:
            walls = extractor.get_detailed_wall_info()
            if args.limit:
                walls = walls[:args.limit]
            
            CSVExporter.export_walls_csv(walls, args.export)
            print(f"\nExported detailed wall data to: {args.export}")
    
    except Exception as e:
        print(f"Error processing IFC file: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()