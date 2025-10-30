"""
Unit tests for IFCExtractor class and WallInfo dataclass.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from ifc_extractor import IFCExtractor, WallInfo


class TestWallInfo:
    """Test cases for WallInfo dataclass."""
    
    @pytest.mark.unit
    def test_wall_info_creation(self, sample_wall_info):
        """Test WallInfo object creation."""
        wall = sample_wall_info
        
        assert wall.global_id == "1ABC123456789012345678901234"
        assert wall.name == "Interior Wall - Type A"
        assert wall.description == "Standard interior partition wall"
        assert wall.wall_type == "BasicWall:Interior-135mm"
        assert wall.height == 3.0
        assert wall.width == 0.135
        assert wall.length == 5.0
        assert wall.area == 15.0
        assert wall.volume == 2.025
        assert wall.material == "Concrete Block"
        assert wall.storey == "Level 1"
        assert wall.related_openings == ["Door-001", "Window-001"]
        assert wall.related_spaces == ["Room-101", "Room-102"]
    
    @pytest.mark.unit
    def test_wall_info_with_none_values():
        """Test WallInfo with None values."""
        wall = WallInfo(
            global_id="123",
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
        )
        
        assert wall.global_id == "123"
        assert wall.name is None
        assert wall.description is None
        assert wall.wall_type is None
        assert wall.height is None
        assert wall.width is None
        assert wall.length is None
        assert wall.area is None
        assert wall.volume is None
        assert wall.material is None
        assert wall.storey is None
        assert wall.related_openings == []
        assert wall.related_spaces == []
    
    @pytest.mark.unit
    def test_wall_info_equality(self, sample_wall_info):
        """Test WallInfo equality comparison."""
        wall1 = sample_wall_info
        wall2 = WallInfo(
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
        
        assert wall1 == wall2
    
    @pytest.mark.unit
    def test_wall_info_string_representation(self, sample_wall_info):
        """Test WallInfo string representation."""
        wall = sample_wall_info
        wall_str = str(wall)
        
        assert "Interior Wall - Type A" in wall_str
        assert "1ABC123456789012345678901234" in wall_str


class TestIFCExtractor:
    """Test cases for IFCExtractor class."""
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_ifc_extractor_initialization(self, mock_open, temp_ifc_file):
        """Test IFCExtractor initialization."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        extractor = IFCExtractor(temp_ifc_file)
        
        assert extractor.ifc_file_path == temp_ifc_file
        assert extractor.ifc_model == mock_model
        mock_open.assert_called_once_with(str(temp_ifc_file))
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_ifc_extractor_file_not_found(self, mock_open):
        """Test IFCExtractor with non-existent file."""
        mock_open.side_effect = FileNotFoundError("File not found")
        
        with pytest.raises(SystemExit):
            IFCExtractor(Path("nonexistent.ifc"))
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_wall_ids(self, mock_open):
        """Test getting wall IDs."""
        # Setup mock model
        mock_model = Mock()
        mock_wall1 = Mock()
        mock_wall1.GlobalId = "1ABC123456789012345678901234"
        mock_wall2 = Mock()
        mock_wall2.GlobalId = "2DEF123456789012345678901234"
        mock_model.by_type.return_value = [mock_wall1, mock_wall2]
        mock_open.return_value = mock_model
        
        extractor = IFCExtractor(Path("test.ifc"))
        wall_ids = extractor.get_wall_ids()
        
        assert len(wall_ids) == 2
        assert "1ABC123456789012345678901234" in wall_ids
        assert "2DEF123456789012345678901234" in wall_ids
        mock_model.by_type.assert_called_once_with('IfcWall')
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_wall_ids_empty(self, mock_open):
        """Test getting wall IDs when no walls exist."""
        mock_model = Mock()
        mock_model.by_type.return_value = []
        mock_open.return_value = mock_model
        
        extractor = IFCExtractor(Path("test.ifc"))
        wall_ids = extractor.get_wall_ids()
        
        assert len(wall_ids) == 0
        assert wall_ids == []
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch.object(IFCExtractor, '_extract_wall_details')
    def test_get_detailed_wall_info(self, mock_extract, mock_open, sample_wall_info):
        """Test getting detailed wall information."""
        # Setup mock model
        mock_model = Mock()
        mock_wall = Mock()
        mock_model.by_type.return_value = [mock_wall]
        mock_open.return_value = mock_model
        mock_extract.return_value = sample_wall_info
        
        extractor = IFCExtractor(Path("test.ifc"))
        walls = extractor.get_detailed_wall_info()
        
        assert len(walls) == 1
        assert walls[0] == sample_wall_info
        mock_extract.assert_called_once_with(mock_wall)
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_extract_wall_details_basic_properties(self, mock_open):
        """Test extracting basic wall properties."""
        # Setup mock wall
        mock_wall = Mock()
        mock_wall.GlobalId = "1ABC123456789012345678901234"
        mock_wall.Name = "Test Wall"
        mock_wall.Description = "A test wall"
        mock_wall.IsTypedBy = []
        mock_wall.HasAssociations = []
        mock_wall.ContainedInStructure = []
        mock_wall.HasOpenings = []
        
        # Setup mock model
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        extractor = IFCExtractor(Path("test.ifc"))
        
        # Mock all the property extraction methods to return None
        with patch.multiple(extractor,
                          _get_wall_height=Mock(return_value=None),
                          _get_wall_width=Mock(return_value=None),
                          _get_wall_length=Mock(return_value=None),
                          _get_wall_area=Mock(return_value=None),
                          _get_wall_volume=Mock(return_value=None),
                          _get_wall_material=Mock(return_value=None),
                          _get_wall_storey=Mock(return_value=None),
                          _get_related_openings=Mock(return_value=[]),
                          _get_related_spaces=Mock(return_value=[])):
            
            wall_info = extractor._extract_wall_details(mock_wall)
            
            assert wall_info.global_id == "1ABC123456789012345678901234"
            assert wall_info.name == "Test Wall"
            assert wall_info.description == "A test wall"
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_height_from_properties(self, mock_get_psets, mock_open):
        """Test extracting wall height from properties."""
        # Setup mock
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'Height': 3.5}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        height = extractor._get_wall_height(mock_wall)
        
        assert height == 3.5
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_height_nominal(self, mock_get_psets, mock_open):
        """Test extracting wall height from nominal height property."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'NominalHeight': 2.8}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        height = extractor._get_wall_height(mock_wall)
        
        assert height == 2.8
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_height_none(self, mock_get_psets, mock_open):
        """Test wall height when not found in properties."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {}
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        mock_wall.Representation = None
        
        height = extractor._get_wall_height(mock_wall)
        
        assert height is None
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_width(self, mock_get_psets, mock_open):
        """Test extracting wall width."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'Width': 0.15}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        width = extractor._get_wall_width(mock_wall)
        
        assert width == 0.15
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_length(self, mock_get_psets, mock_open):
        """Test extracting wall length."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'Length': 5.0}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        length = extractor._get_wall_length(mock_wall)
        
        assert length == 5.0
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_area(self, mock_get_psets, mock_open):
        """Test extracting wall area."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'Area': 15.0}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        area = extractor._get_wall_area(mock_wall)
        
        assert area == 15.0
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    @patch('ifc_extractor.ifcopenshell.util.element.get_psets')
    def test_get_wall_volume(self, mock_get_psets, mock_open):
        """Test extracting wall volume."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        mock_get_psets.return_value = {
            'Pset_WallCommon': {'Volume': 2.25}
        }
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        volume = extractor._get_wall_volume(mock_wall)
        
        assert volume == 2.25
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_wall_material_basic(self, mock_open):
        """Test extracting basic wall material."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        # Setup mock material
        mock_material = Mock()
        mock_material.is_a.return_value = True
        mock_material.Name = "Concrete"
        
        mock_association = Mock()
        mock_association.is_a.return_value = True
        mock_association.RelatingMaterial = mock_material
        
        mock_wall = Mock()
        mock_wall.HasAssociations = [mock_association]
        
        extractor = IFCExtractor(Path("test.ifc"))
        material = extractor._get_wall_material(mock_wall)
        
        assert material == "Concrete"
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_wall_material_none(self, mock_open):
        """Test wall material when none found."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        mock_wall = Mock()
        mock_wall.HasAssociations = []
        
        extractor = IFCExtractor(Path("test.ifc"))
        material = extractor._get_wall_material(mock_wall)
        
        assert material is None
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_wall_storey(self, mock_open):
        """Test extracting wall storey."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        # Setup mock storey
        mock_storey = Mock()
        mock_storey.Name = "Level 1"
        
        mock_rel = Mock()
        mock_rel.RelatingStructure = mock_storey
        
        mock_wall = Mock()
        mock_wall.ContainedInStructure = [mock_rel]
        
        extractor = IFCExtractor(Path("test.ifc"))
        storey = extractor._get_wall_storey(mock_wall)
        
        assert storey == "Level 1"
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_related_openings(self, mock_open):
        """Test extracting related openings."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        # Setup mock openings
        mock_opening1 = Mock()
        mock_opening1.GlobalId = "OPENING1"
        mock_opening2 = Mock() 
        mock_opening2.GlobalId = "OPENING2"
        
        mock_rel = Mock()
        mock_rel.RelatedOpeningElements = [mock_opening1, mock_opening2]
        
        mock_wall = Mock()
        mock_wall.HasOpenings = [mock_rel]
        
        extractor = IFCExtractor(Path("test.ifc"))
        openings = extractor._get_related_openings(mock_wall)
        
        assert len(openings) == 2
        assert "OPENING1" in openings
        assert "OPENING2" in openings
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_get_related_openings_empty(self, mock_open):
        """Test related openings when none exist."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        mock_wall = Mock()
        mock_wall.HasOpenings = []
        
        extractor = IFCExtractor(Path("test.ifc"))
        openings = extractor._get_related_openings(mock_wall)
        
        assert openings == []
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_error_handling_in_property_extraction(self, mock_open):
        """Test error handling in property extraction methods."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        extractor = IFCExtractor(Path("test.ifc"))
        mock_wall = Mock()
        
        # Test that methods handle exceptions gracefully
        with patch('ifc_extractor.ifcopenshell.util.element.get_psets', side_effect=Exception("Test error")):
            assert extractor._get_wall_height(mock_wall) is None
            assert extractor._get_wall_width(mock_wall) is None
            assert extractor._get_wall_length(mock_wall) is None
            assert extractor._get_wall_area(mock_wall) is None
            assert extractor._get_wall_volume(mock_wall) is None
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_wall_type_extraction(self, mock_open):
        """Test extracting wall type information."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        # Setup mock wall type
        mock_type = Mock()
        mock_type.Name = "BasicWall:Interior-150mm"
        
        mock_typed_by = Mock()
        mock_typed_by.RelatingType = mock_type
        
        mock_wall = Mock()
        mock_wall.GlobalId = "123"
        mock_wall.Name = "Test"
        mock_wall.Description = None
        mock_wall.IsTypedBy = [mock_typed_by]
        
        extractor = IFCExtractor(Path("test.ifc"))
        
        # Mock all other methods
        with patch.multiple(extractor,
                          _get_wall_height=Mock(return_value=None),
                          _get_wall_width=Mock(return_value=None),
                          _get_wall_length=Mock(return_value=None),
                          _get_wall_area=Mock(return_value=None),
                          _get_wall_volume=Mock(return_value=None),
                          _get_wall_material=Mock(return_value=None),
                          _get_wall_storey=Mock(return_value=None),
                          _get_related_openings=Mock(return_value=[]),
                          _get_related_spaces=Mock(return_value=[])):
            
            wall_info = extractor._extract_wall_details(mock_wall)
            assert wall_info.wall_type == "BasicWall:Interior-150mm"
    
    @pytest.mark.unit
    @patch('ifc_extractor.ifcopenshell.open')
    def test_wall_type_extraction_empty(self, mock_open):
        """Test wall type extraction when no type exists."""
        mock_model = Mock()
        mock_open.return_value = mock_model
        
        mock_wall = Mock()
        mock_wall.GlobalId = "123"
        mock_wall.Name = "Test"
        mock_wall.Description = None
        mock_wall.IsTypedBy = []
        
        extractor = IFCExtractor(Path("test.ifc"))
        
        with patch.multiple(extractor,
                          _get_wall_height=Mock(return_value=None),
                          _get_wall_width=Mock(return_value=None),
                          _get_wall_length=Mock(return_value=None),
                          _get_wall_area=Mock(return_value=None),
                          _get_wall_volume=Mock(return_value=None),
                          _get_wall_material=Mock(return_value=None),
                          _get_wall_storey=Mock(return_value=None),
                          _get_related_openings=Mock(return_value=[]),
                          _get_related_spaces=Mock(return_value=[])):
            
            wall_info = extractor._extract_wall_details(mock_wall)
            assert wall_info.wall_type is None