"""
Test configuration and fixtures for IFC Walls project.
"""

import pytest
import tempfile
import json
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from typing import List, Dict, Any

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ifc_extractor import WallInfo, IFCExtractor
from web_app import app as flask_app


@pytest.fixture(scope="session")
def test_data_dir():
    """Fixture providing path to test data directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_wall_info():
    """Fixture providing sample wall information."""
    return WallInfo(
        global_id="1ABC123456789012345678901234",
        name="Interior Wall - Type A",
        description="Standard interior partition wall",
        wall_type="BasicWall:Interior-135mm",
        height=3.0,
        width=0.135,
        length=5.0,
        area=15.0,
        volume=2.025,
        material="Concrete Block",
        storey="Level 1",
        related_openings=["Door-001", "Window-001"],
        related_spaces=["Room-101", "Room-102"]
    )


@pytest.fixture
def multiple_wall_info():
    """Fixture providing multiple wall information objects."""
    walls = []
    
    # Wall 1
    walls.append(WallInfo(
        global_id="1ABC123456789012345678901234",
        name="Exterior Wall - North",
        description="North facing exterior wall",
        wall_type="BasicWall:Exterior-200mm",
        height=3.5,
        width=0.2,
        length=10.0,
        area=35.0,
        volume=7.0,
        material="Brick",
        storey="Ground Floor",
        related_openings=["Window-N1", "Window-N2"],
        related_spaces=["Living Room"]
    ))
    
    # Wall 2
    walls.append(WallInfo(
        global_id="2DEF123456789012345678901234",
        name="Interior Wall - Kitchen",
        description="Kitchen partition wall",
        wall_type="BasicWall:Interior-100mm",
        height=3.0,
        width=0.1,
        length=4.0,
        area=12.0,
        volume=1.2,
        material="Drywall",
        storey="Ground Floor",
        related_openings=["Door-K1"],
        related_spaces=["Kitchen", "Dining Room"]
    ))
    
    # Wall 3 - Minimal data
    walls.append(WallInfo(
        global_id="3GHI123456789012345678901234",
        name=None,
        description=None,
        wall_type=None,
        height=None,
        width=None,
        length=None,
        area=None,
        volume=None,
        material=None,
        storey=None,
        related_openings=[],
        related_spaces=[]
    ))
    
    return walls


@pytest.fixture
def mock_ifc_model():
    """Fixture providing a mock IFC model."""
    mock_model = Mock()
    
    # Mock walls
    mock_wall1 = Mock()
    mock_wall1.GlobalId = "1ABC123456789012345678901234"
    mock_wall1.Name = "Test Wall 1"
    mock_wall1.Description = "A test wall"
    
    mock_wall2 = Mock()
    mock_wall2.GlobalId = "2DEF123456789012345678901234"
    mock_wall2.Name = "Test Wall 2"
    mock_wall2.Description = None
    
    mock_model.by_type.return_value = [mock_wall1, mock_wall2]
    
    return mock_model


@pytest.fixture
def mock_ifc_extractor(mock_ifc_model):
    """Fixture providing a mock IFC extractor."""
    with patch.object(IFCExtractor, '__init__', return_value=None) as mock_init:
        mock_extractor = Mock(spec=IFCExtractor)
        mock_extractor.ifc_model = mock_ifc_model
        mock_extractor.get_wall_ids.return_value = [
            "1ABC123456789012345678901234",
            "2DEF123456789012345678901234"
        ]
        yield mock_extractor


@pytest.fixture
def temp_ifc_file():
    """Fixture providing a temporary IFC file for testing."""
    with tempfile.NamedTemporaryFile(suffix='.ifc', delete=False) as temp_file:
        # Write minimal IFC content
        ifc_content = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('test.ifc','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('1ABC123456789012345678901234',$,'Test Project',$,$,$,$,$,$);
#2=IFCWALL('2DEF123456789012345678901234',$,'Test Wall',$,$,$,$,$,$);
ENDSEC;
END-ISO-10303-21;"""
        temp_file.write(ifc_content.encode())
        temp_file.flush()
        
        yield Path(temp_file.name)
        
        # Cleanup
        Path(temp_file.name).unlink(missing_ok=True)


@pytest.fixture
def temp_directory():
    """Fixture providing a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)


@pytest.fixture
def sample_model_info():
    """Fixture providing sample IFC model information."""
    return {
        "file_path": "/path/to/test.ifc",
        "project_name": "Test Building Project",
        "ifc_schema": "IFC4",
        "file_size_mb": 2.5,
        "total_entities": 1250,
        "created_date": "2023-01-01",
        "application": "Test Application"
    }


@pytest.fixture
def sample_building_summary():
    """Fixture providing sample building elements summary."""
    return {
        "IfcWall": 25,
        "IfcWindow": 15,
        "IfcDoor": 10,
        "IfcSlab": 8,
        "IfcColumn": 12,
        "IfcBeam": 18,
        "IfcSpace": 20
    }


@pytest.fixture(scope='function')
def flask_app():
    """Fixture providing Flask application for testing."""
    flask_app.config['TESTING'] = True
    flask_app.config['WTF_CSRF_ENABLED'] = False
    flask_app.config['MAX_CONTENT_LENGTH'] = None
    
    # Create test directories
    test_upload_dir = Path("test_uploads")
    test_results_dir = Path("test_results")
    test_upload_dir.mkdir(exist_ok=True)
    test_results_dir.mkdir(exist_ok=True)
    
    yield flask_app
    
    # Cleanup test directories
    import shutil
    shutil.rmtree(test_upload_dir, ignore_errors=True)
    shutil.rmtree(test_results_dir, ignore_errors=True)


@pytest.fixture
def flask_client(flask_app):
    """Fixture providing Flask test client."""
    return flask_app.test_client()


@pytest.fixture
def sample_csv_data():
    """Fixture providing sample CSV data."""
    return """GlobalId,Name,Description,WallType,Height,Width,Length,Area,Volume,Material,Storey,RelatedOpenings,RelatedSpaces
1ABC123456789012345678901234,Interior Wall - Type A,Standard interior partition wall,BasicWall:Interior-135mm,3.0,0.135,5.0,15.0,2.025,Concrete Block,Level 1,"Door-001,Window-001","Room-101,Room-102"
2DEF123456789012345678901234,Exterior Wall - North,North facing exterior wall,BasicWall:Exterior-200mm,3.5,0.2,10.0,35.0,7.0,Brick,Ground Floor,"Window-N1,Window-N2",Living Room"""


@pytest.fixture
def sample_json_data():
    """Fixture providing sample JSON data."""
    return {
        "walls": [
            {
                "global_id": "1ABC123456789012345678901234",
                "name": "Interior Wall - Type A",
                "description": "Standard interior partition wall",
                "wall_type": "BasicWall:Interior-135mm",
                "dimensions": {
                    "height": 3.0,
                    "width": 0.135,
                    "length": 5.0,
                    "area": 15.0,
                    "volume": 2.025
                },
                "material": "Concrete Block",
                "storey": "Level 1",
                "related_openings": ["Door-001", "Window-001"],
                "related_spaces": ["Room-101", "Room-102"]
            }
        ],
        "count": 1,
        "summary": {
            "total_walls": 1,
            "walls_with_material": 1,
            "walls_with_openings": 1
        }
    }


@pytest.fixture
def performance_test_data():
    """Fixture providing data for performance testing."""
    walls = []
    for i in range(1000):  # Generate 1000 test walls
        walls.append(WallInfo(
            global_id=f"{i:0>30}",
            name=f"Wall {i}",
            description=f"Test wall number {i}",
            wall_type="TestWall:Standard",
            height=3.0,
            width=0.15,
            length=5.0,
            area=15.0,
            volume=2.25,
            material=f"Material{i%10}",  # 10 different materials
            storey=f"Floor{i//100}",     # Different floors
            related_openings=[],
            related_spaces=[]
        ))
    return walls


# Utility functions for tests
def create_test_ifc_file(file_path: Path, wall_count: int = 5):
    """Create a test IFC file with specified number of walls."""
    header = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('test.ifc','2023-01-01T00:00:00',('Test'),('Test'),'IfcOpenShell','IfcOpenShell','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
#1=IFCPROJECT('0ABC123456789012345678901234',$,'Test Project',$,$,$,$,$,$);"""
    
    walls = []
    for i in range(wall_count):
        wall_id = f"{i+1:0>30}"
        walls.append(f"#{i+2}=IFCWALL('{wall_id}',$,'Test Wall {i+1}',$,$,$,$,$,$);")
    
    footer = "ENDSEC;\nEND-ISO-10303-21;"
    
    content = header + "\n" + "\n".join(walls) + "\n" + footer
    
    with open(file_path, 'w') as f:
        f.write(content)


def assert_wall_info_equal(wall1: WallInfo, wall2: WallInfo):
    """Assert that two WallInfo objects are equal."""
    assert wall1.global_id == wall2.global_id
    assert wall1.name == wall2.name
    assert wall1.description == wall2.description
    assert wall1.wall_type == wall2.wall_type
    assert wall1.height == wall2.height
    assert wall1.width == wall2.width
    assert wall1.length == wall2.length
    assert wall1.area == wall2.area
    assert wall1.volume == wall2.volume
    assert wall1.material == wall2.material
    assert wall1.storey == wall2.storey
    assert wall1.related_openings == wall2.related_openings
    assert wall1.related_spaces == wall2.related_spaces