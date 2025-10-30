"""
Test data generator for creating mock IFC files and sample data.
"""

import json
import random
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime, timedelta
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from ifc_extractor import WallInfo


class IFCTestDataGenerator:
    """Generator for test IFC files and wall data."""
    
    # Common IFC element types for building summaries
    BUILDING_ELEMENTS = [
        "IfcWall", "IfcWindow", "IfcDoor", "IfcSlab", "IfcColumn", 
        "IfcBeam", "IfcStair", "IfcRoof", "IfcSpace", "IfcBuildingElementProxy"
    ]
    
    # Common wall types
    WALL_TYPES = [
        "BasicWall:Interior-100mm",
        "BasicWall:Interior-150mm", 
        "BasicWall:Exterior-200mm",
        "BasicWall:Exterior-300mm",
        "CurtainWall:Standard",
        "RetainingWall:Concrete"
    ]
    
    # Common materials
    MATERIALS = [
        "Concrete", "Brick", "Steel", "Wood", "Drywall",
        "Glass", "Stone", "Aluminum", "Insulation", "Plaster"
    ]
    
    # Common storey names
    STOREYS = [
        "Ground Floor", "First Floor", "Second Floor", "Third Floor",
        "Basement", "Mezzanine", "Roof Level", "Parking Level 1"
    ]
    
    @staticmethod
    def generate_global_id(index: int = None) -> str:
        """Generate a valid IFC GlobalId."""
        if index is not None:
            return f"{index:0>30}"
        else:
            # Generate random-looking GlobalId
            import uuid
            return str(uuid.uuid4()).replace('-', '')[:30].upper()
    
    @staticmethod
    def generate_wall_info(
        index: int = None,
        include_optionals: bool = True,
        complexity: str = "medium"
    ) -> WallInfo:
        """Generate a single WallInfo object with realistic data.
        
        Args:
            index: Wall index for consistent generation
            include_optionals: Whether to include optional fields
            complexity: 'simple', 'medium', 'complex' - affects data richness
        """
        # Use index for deterministic generation if provided
        if index is not None:
            random.seed(index)
        
        global_id = IFCTestDataGenerator.generate_global_id(index)
        
        # Name generation
        if complexity == "simple" or not include_optionals:
            name = f"Wall {index}" if index is not None else "Test Wall"
        else:
            wall_types = ["Interior", "Exterior", "Partition", "Shear", "Curtain"]
            locations = ["North", "South", "East", "West", "Central", "Corner"]
            name = f"{random.choice(wall_types)} Wall - {random.choice(locations)}"
        
        # Description
        description = None
        if complexity in ["medium", "complex"] and include_optionals:
            if random.random() < 0.7:  # 70% have descriptions
                descriptions = [
                    "Standard partition wall",
                    "Load-bearing structural wall", 
                    "Fire-rated separation wall",
                    "Acoustic barrier wall",
                    "Exterior facade element"
                ]
                description = random.choice(descriptions)
        
        # Wall type
        wall_type = None
        if include_optionals and random.random() < 0.8:  # 80% have wall types
            wall_type = random.choice(IFCTestDataGenerator.WALL_TYPES)
        
        # Dimensions with realistic ranges
        height = round(random.uniform(2.4, 4.0), 2) if include_optionals else 3.0
        width = round(random.uniform(0.1, 0.4), 3) if include_optionals else 0.15
        length = round(random.uniform(1.0, 10.0), 2) if include_optionals else 5.0
        
        # Calculate derived dimensions
        area = None
        volume = None
        if complexity in ["medium", "complex"] and include_optionals:
            if height and length:
                area = round(height * length, 2)
            if area and width:
                volume = round(area * width, 3)
        
        # Material
        material = None
        if include_optionals and random.random() < 0.75:  # 75% have materials
            material = random.choice(IFCTestDataGenerator.MATERIALS)
        
        # Storey
        storey = None
        if include_optionals and random.random() < 0.9:  # 90% have storey info
            storey = random.choice(IFCTestDataGenerator.STOREYS)
        
        # Related openings
        related_openings = []
        if complexity == "complex":
            num_openings = random.randint(0, 4)
            for i in range(num_openings):
                opening_type = random.choice(["Door", "Window"])
                related_openings.append(f"{opening_type}-{random.randint(1, 999):03d}")
        elif complexity == "medium" and random.random() < 0.3:
            related_openings = [f"Opening-{random.randint(1, 999):03d}"]
        
        # Related spaces
        related_spaces = []
        if complexity in ["medium", "complex"]:
            num_spaces = random.randint(0, 3) if complexity == "complex" else random.randint(0, 2)
            for i in range(num_spaces):
                space_types = ["Room", "Office", "Corridor", "Storage", "Bathroom"]
                related_spaces.append(f"{random.choice(space_types)}-{random.randint(1, 999):03d}")
        
        return WallInfo(
            global_id=global_id,
            name=name,
            description=description,
            wall_type=wall_type,
            height=height,
            width=width,
            length=length,
            area=area,
            volume=volume,
            material=material,
            storey=storey,
            related_openings=related_openings,
            related_spaces=related_spaces
        )
    
    @staticmethod
    def generate_wall_dataset(
        count: int,
        complexity: str = "medium",
        seed: int = 42
    ) -> List[WallInfo]:
        """Generate a dataset of WallInfo objects.
        
        Args:
            count: Number of walls to generate
            complexity: 'simple', 'medium', 'complex'
            seed: Random seed for reproducible generation
        """
        random.seed(seed)
        
        walls = []
        for i in range(count):
            wall = IFCTestDataGenerator.generate_wall_info(
                index=i,
                include_optionals=True,
                complexity=complexity
            )
            walls.append(wall)
        
        return walls
    
    @staticmethod
    def generate_building_elements_summary(
        wall_count: int = None,
        seed: int = 42
    ) -> Dict[str, int]:
        """Generate a realistic building elements summary."""
        random.seed(seed)
        
        summary = {}
        
        # If wall_count provided, use it, otherwise generate random
        if wall_count is not None:
            summary["IfcWall"] = wall_count
        else:
            summary["IfcWall"] = random.randint(10, 200)
        
        wall_count = summary["IfcWall"]
        
        # Generate other elements based on typical ratios to walls
        summary["IfcWindow"] = random.randint(wall_count // 4, wall_count // 2)
        summary["IfcDoor"] = random.randint(wall_count // 6, wall_count // 3)
        summary["IfcSlab"] = random.randint(wall_count // 10, wall_count // 5)
        summary["IfcColumn"] = random.randint(wall_count // 8, wall_count // 4)
        summary["IfcBeam"] = random.randint(wall_count // 6, wall_count // 3)
        summary["IfcSpace"] = random.randint(wall_count // 5, wall_count // 2)
        
        # Optional elements (might not exist in all buildings)
        if random.random() < 0.7:
            summary["IfcStair"] = random.randint(1, 5)
        if random.random() < 0.6:
            summary["IfcRoof"] = random.randint(1, 3)
        if random.random() < 0.4:
            summary["IfcBuildingElementProxy"] = random.randint(1, 10)
        
        return summary
    
    @staticmethod
    def generate_model_info(
        project_name: str = None,
        seed: int = 42
    ) -> Dict[str, Any]:
        """Generate realistic IFC model information."""
        random.seed(seed)
        
        if project_name is None:
            project_names = [
                "Office Building Complex",
                "Residential Tower",
                "Shopping Center",
                "University Campus Building",
                "Hospital Wing Extension",
                "Industrial Facility",
                "Mixed-Use Development"
            ]
            project_name = random.choice(project_names)
        
        schemas = ["IFC2X3", "IFC4", "IFC4X1", "IFC4X3"]
        applications = [
            "Revit 2023", "ArchiCAD 25", "Bentley MicroStation",
            "Vectorworks 2023", "Tekla Structures", "IfcOpenShell"
        ]
        
        # Generate realistic file size (in MB)
        file_size_mb = round(random.uniform(0.5, 100.0), 1)
        
        # Generate entity count based on file size
        entities_per_mb = random.randint(800, 1200)
        total_entities = int(file_size_mb * entities_per_mb)
        
        # Generate creation date within last 2 years
        end_date = datetime.now()
        start_date = end_date - timedelta(days=730)
        time_between = end_date - start_date
        days_between = time_between.days
        random_days = random.randrange(days_between)
        created_date = start_date + timedelta(days=random_days)
        
        return {
            "file_path": f"/path/to/{project_name.lower().replace(' ', '_')}.ifc",
            "project_name": project_name,
            "ifc_schema": random.choice(schemas),
            "file_size_mb": file_size_mb,
            "total_entities": total_entities,
            "created_date": created_date.strftime("%Y-%m-%d"),
            "application": random.choice(applications)
        }
    
    @staticmethod
    def create_test_ifc_file(
        file_path: Path,
        wall_count: int = 10,
        project_name: str = "Test Project"
    ):
        """Create a minimal but valid IFC file for testing."""
        
        # IFC file header
        header = f"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('{file_path.name}','{datetime.now().strftime("%Y-%m-%dT%H:%M:%S")}',('TestGenerator'),('IFC Test Suite'),'IfcOpenShell','Test Generator','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;"""
        
        # Project entity
        entities = [
            f"#1=IFCPROJECT('{IFCTestDataGenerator.generate_global_id(0)}',$,'{project_name}',$,$,$,$,$,$);"
        ]
        
        # Generate wall entities
        for i in range(wall_count):
            global_id = IFCTestDataGenerator.generate_global_id(i + 1)
            wall_name = f"Test Wall {i + 1}"
            entities.append(f"#{i + 2}=IFCWALL('{global_id}',$,'{wall_name}',$,$,$,$,$,$);")
        
        # Add some other common entities
        next_id = wall_count + 2
        
        # Add a few windows
        for i in range(min(wall_count // 3, 5)):
            global_id = IFCTestDataGenerator.generate_global_id(next_id)
            entities.append(f"#{next_id}=IFCWINDOW('{global_id}',$,'Window {i + 1}',$,$,$,$,$,$);")
            next_id += 1
        
        # Add a few doors
        for i in range(min(wall_count // 4, 3)):
            global_id = IFCTestDataGenerator.generate_global_id(next_id)
            entities.append(f"#{next_id}=IFCDOOR('{global_id}',$,'Door {i + 1}',$,$,$,$,$,$);")
            next_id += 1
        
        footer = """ENDSEC;
END-ISO-10303-21;"""
        
        # Write the IFC file
        content = header + "\n" + "\n".join(entities) + "\n" + footer
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    @staticmethod
    def create_sample_data_files(output_dir: Path):
        """Create a set of sample data files for testing."""
        output_dir.mkdir(exist_ok=True)
        
        # Create sample wall data JSON
        sample_walls = IFCTestDataGenerator.generate_wall_dataset(50, complexity="medium")
        walls_data = []
        for wall in sample_walls:
            walls_data.append({
                "global_id": wall.global_id,
                "name": wall.name,
                "description": wall.description,
                "wall_type": wall.wall_type,
                "height": wall.height,
                "width": wall.width,
                "length": wall.length,
                "area": wall.area,
                "volume": wall.volume,
                "material": wall.material,
                "storey": wall.storey,
                "related_openings": wall.related_openings,
                "related_spaces": wall.related_spaces
            })
        
        # Save sample walls
        with open(output_dir / "sample_walls.json", 'w') as f:
            json.dump(walls_data, f, indent=2)
        
        # Create sample building summary
        summary = IFCTestDataGenerator.generate_building_elements_summary(50)
        with open(output_dir / "sample_building_summary.json", 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Create sample model info
        model_info = IFCTestDataGenerator.generate_model_info("Sample Test Building")
        with open(output_dir / "sample_model_info.json", 'w') as f:
            json.dump(model_info, f, indent=2)
        
        # Create test IFC files of different sizes
        ifc_files = [
            ("small_building.ifc", 5),
            ("medium_building.ifc", 25),
            ("large_building.ifc", 100)
        ]
        
        for filename, wall_count in ifc_files:
            IFCTestDataGenerator.create_test_ifc_file(
                output_dir / filename,
                wall_count,
                f"Test Building - {wall_count} Walls"
            )
        
        # Create a corrupted IFC file for error testing
        corrupted_file = output_dir / "corrupted.ifc"
        with open(corrupted_file, 'w') as f:
            f.write("This is not a valid IFC file\nIt should cause errors when processed\n")
        
        # Create an empty IFC file for edge case testing
        empty_file = output_dir / "empty.ifc"
        empty_file.write_text("")
        
        print(f"Sample data files created in: {output_dir}")
    
    @staticmethod
    def create_performance_test_data(count: int = 1000) -> List[WallInfo]:
        """Create a large dataset for performance testing."""
        return IFCTestDataGenerator.generate_wall_dataset(
            count=count,
            complexity="complex",
            seed=12345  # Fixed seed for consistent performance tests
        )
    
    @staticmethod
    def create_stress_test_ifc_file(file_path: Path, wall_count: int = 10000):
        """Create a large IFC file for stress testing."""
        print(f"Creating stress test IFC file with {wall_count} walls...")
        
        # Write in chunks to handle large files efficiently
        with open(file_path, 'w', encoding='utf-8') as f:
            # Write header
            f.write(f"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('{file_path.name}','{datetime.now().strftime("%Y-%m-%dT%H:%M:%S")}',('StressTestGenerator'),('IFC Test Suite'),'IfcOpenShell','Stress Test Generator','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
""")
            
            # Write project
            f.write(f"#1=IFCPROJECT('{IFCTestDataGenerator.generate_global_id(0)}',$,'Stress Test Project',$,$,$,$,$,$);\n")
            
            # Write walls in batches
            batch_size = 1000
            for batch_start in range(0, wall_count, batch_size):
                batch_end = min(batch_start + batch_size, wall_count)
                
                for i in range(batch_start, batch_end):
                    global_id = IFCTestDataGenerator.generate_global_id(i + 1)
                    wall_name = f"Stress Test Wall {i + 1}"
                    f.write(f"#{i + 2}=IFCWALL('{global_id}',$,'{wall_name}',$,$,$,$,$,$);\n")
                
                # Flush periodically
                f.flush()
                
                if batch_end % 5000 == 0:
                    print(f"  Written {batch_end} walls...")
            
            # Write footer
            f.write("ENDSEC;\nEND-ISO-10303-21;\n")
        
        print(f"Stress test file created: {file_path}")


def main():
    """Generate sample data files when run as script."""
    fixtures_dir = Path(__file__).parent
    
    print("Generating test fixtures...")
    IFCTestDataGenerator.create_sample_data_files(fixtures_dir)
    
    # Create a stress test file (commented out by default due to size)
    # stress_test_file = fixtures_dir / "stress_test.ifc"
    # IFCTestDataGenerator.create_stress_test_ifc_file(stress_test_file, 1000)


if __name__ == "__main__":
    main()