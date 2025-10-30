#!/usr/bin/env python3
"""
Batch IFC Processor

Process multiple IFC files and generate combined reports.
"""

import argparse
import json
from pathlib import Path
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from .ifc_extractor import IFCExtractor
    from .formatters import OutputFormatter, CSVExporter
except ImportError:
    from ifc_extractor import IFCExtractor
    from formatters import OutputFormatter, CSVExporter


class BatchProcessor:
    """Process multiple IFC files and generate combined reports."""
    
    def __init__(self, max_workers: int = 4):
        """Initialize batch processor."""
        self.max_workers = max_workers
        self.results = []
    
    def process_file(self, file_path: Path) -> Dict[str, Any]:
        """Process a single IFC file and return summary information."""
        try:
            extractor = IFCExtractor(file_path)
            
            # Get basic information
            wall_ids = extractor.get_wall_ids()
            walls = extractor.get_detailed_wall_info()
            summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            
            # Calculate statistics
            materials = {}
            for wall in walls:
                if wall.material:
                    materials[wall.material] = materials.get(wall.material, 0) + 1
            
            result = {
                "file_path": str(file_path),
                "file_name": file_path.name,
                "success": True,
                "model_info": model_info,
                "building_elements": summary,
                "wall_count": len(walls),
                "materials": materials,
                "walls_with_material": len([w for w in walls if w.material]),
                "walls_with_openings": len([w for w in walls if w.related_openings])
            }
            
            return result
            
        except Exception as e:
            return {
                "file_path": str(file_path),
                "file_name": file_path.name,
                "success": False,
                "error": str(e)
            }
    
    def process_directory(self, directory: Path, pattern: str = "*.ifc") -> List[Dict[str, Any]]:
        """Process all IFC files in a directory."""
        ifc_files = list(directory.rglob(pattern))
        
        if not ifc_files:
            print(f"No IFC files found in {directory} with pattern {pattern}")
            return []
        
        print(f"Found {len(ifc_files)} IFC files to process...")
        
        results = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all files for processing
            future_to_file = {
                executor.submit(self.process_file, file_path): file_path 
                for file_path in ifc_files
            }
            
            # Collect results as they complete
            for i, future in enumerate(as_completed(future_to_file)):
                file_path = future_to_file[future]
                try:
                    result = future.result()
                    results.append(result)
                    status = "✓" if result["success"] else "✗"
                    print(f"[{i+1:2d}/{len(ifc_files)}] {status} {file_path.name}")
                except Exception as exc:
                    print(f"[{i+1:2d}/{len(ifc_files)}] ✗ {file_path.name} - {exc}")
                    results.append({
                        "file_path": str(file_path),
                        "file_name": file_path.name,
                        "success": False,
                        "error": str(exc)
                    })
        
        return results
    
    def process_files(self, file_paths: List[Path]) -> List[Dict[str, Any]]:
        """Process a list of IFC files."""
        print(f"Processing {len(file_paths)} IFC files...")
        
        results = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {
                executor.submit(self.process_file, file_path): file_path 
                for file_path in file_paths
            }
            
            for i, future in enumerate(as_completed(future_to_file)):
                file_path = future_to_file[future]
                try:
                    result = future.result()
                    results.append(result)
                    status = "✓" if result["success"] else "✗"
                    print(f"[{i+1:2d}/{len(file_paths)}] {status} {file_path.name}")
                except Exception as exc:
                    print(f"[{i+1:2d}/{len(file_paths)}] ✗ {file_path.name} - {exc}")
        
        return results
    
    def generate_summary_report(self, results: List[Dict[str, Any]]) -> str:
        """Generate a summary report from batch processing results."""
        successful = [r for r in results if r["success"]]
        failed = [r for r in results if not r["success"]]
        
        report = "BATCH PROCESSING SUMMARY REPORT\n"
        report += "=" * 50 + "\n\n"
        
        # Overall statistics
        report += f"Total Files Processed: {len(results)}\n"
        report += f"Successful: {len(successful)} ({len(successful)/len(results)*100:.1f}%)\n"
        report += f"Failed: {len(failed)} ({len(failed)/len(results)*100:.1f}%)\n\n"
        
        if failed:
            report += "Failed Files:\n"
            report += "-" * 20 + "\n"
            for result in failed:
                report += f"• {result['file_name']}: {result['error']}\n"
            report += "\n"
        
        if not successful:
            return report
        
        # Aggregate statistics
        total_walls = sum(r["wall_count"] for r in successful)
        total_materials = {}
        total_elements = {}
        
        for result in successful:
            # Aggregate materials
            for material, count in result["materials"].items():
                total_materials[material] = total_materials.get(material, 0) + count
            
            # Aggregate building elements
            for element_type, count in result["building_elements"].items():
                total_elements[element_type] = total_elements.get(element_type, 0) + count
        
        report += f"Total Walls Found: {total_walls}\n"
        report += f"Average Walls per File: {total_walls/len(successful):.1f}\n\n"
        
        # Building elements summary
        report += "Building Elements Summary:\n"
        report += "-" * 30 + "\n"
        for element_type, count in sorted(total_elements.items(), key=lambda x: x[1], reverse=True):
            clean_name = element_type.replace('Ifc', '')
            report += f"{clean_name:<15}: {count:>6}\n"
        report += "\n"
        
        # Material distribution
        if total_materials:
            report += "Material Distribution:\n"
            report += "-" * 25 + "\n"
            for material, count in sorted(total_materials.items(), key=lambda x: x[1], reverse=True)[:10]:
                percentage = count / total_walls * 100 if total_walls > 0 else 0
                report += f"{material[:20]:<20}: {count:>4} ({percentage:>5.1f}%)\n"
            
            if len(total_materials) > 10:
                report += f"... and {len(total_materials) - 10} more materials\n"
            report += "\n"
        
        # File details
        report += "File Details:\n"
        report += "-" * 15 + "\n"
        report += f"{'File':<25} {'Walls':<6} {'Elements':<9} {'Size(MB)':<9} {'Schema':<6}\n"
        report += "=" * 65 + "\n"
        
        for result in successful:
            name = result["file_name"][:24]
            walls = result["wall_count"]
            elements = sum(result["building_elements"].values())
            size = result["model_info"].get("file_size_mb", 0)
            schema = result["model_info"].get("ifc_schema", "N/A")[:5]
            
            report += f"{name:<25} {walls:<6} {elements:<9} {size:<9.2f} {schema:<6}\n"
        
        return report


def main():
    """Main function for batch processing."""
    parser = argparse.ArgumentParser(
        description="Batch process multiple IFC files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  %(prog)s --directory models/              # Process all IFC files in directory
  %(prog)s --files file1.ifc file2.ifc     # Process specific files
  %(prog)s --directory models/ --output report.json  # Save results as JSON
        """
    )
    
    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--directory", "-d",
        type=Path,
        help="Directory to search for IFC files"
    )
    input_group.add_argument(
        "--files", "-f",
        nargs="+",
        type=Path,
        help="Specific IFC files to process"
    )
    
    # Output options
    parser.add_argument(
        "--output", "-o",
        type=Path,
        help="Output file for JSON results (default: print to stdout)"
    )
    parser.add_argument(
        "--pattern",
        default="*.ifc",
        help="File pattern for directory search (default: *.ifc)"
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=4,
        help="Number of parallel workers (default: 4)"
    )
    
    args = parser.parse_args()
    
    # Initialize batch processor
    processor = BatchProcessor(max_workers=args.workers)
    
    # Process files
    if args.directory:
        if not args.directory.exists():
            print(f"Error: Directory '{args.directory}' does not exist")
            return 1
        results = processor.process_directory(args.directory, args.pattern)
    else:
        # Validate files exist
        missing_files = [f for f in args.files if not f.exists()]
        if missing_files:
            print(f"Error: Files not found: {', '.join(str(f) for f in missing_files)}")
            return 1
        results = processor.process_files(args.files)
    
    # Generate and output results
    if args.output:
        # Save as JSON
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to: {args.output}")
    else:
        # Print summary report
        summary = processor.generate_summary_report(results)
        print("\n" + summary)
    
    return 0


if __name__ == "__main__":
    exit(main())