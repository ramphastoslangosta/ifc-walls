"""
Enhanced IFC extractor supporting comprehensive element analysis.

This module provides advanced IFC element extraction capabilities for walls, doors,
windows, spaces, structural elements, and other building components.
"""

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple, Set
from pathlib import Path
from collections import defaultdict
import numpy as np
import logging

logger = logging.getLogger(__name__)


@dataclass
class GeometricProperties:
    """Geometric properties of an IFC element."""
    area: Optional[float] = None
    volume: Optional[float] = None
    perimeter: Optional[float] = None
    height: Optional[float] = None
    width: Optional[float] = None
    depth: Optional[float] = None
    center_point: Optional[Tuple[float, float, float]] = None
    bounding_box: Optional[Dict[str, Tuple[float, float, float]]] = None


@dataclass
class SpatialProperties:
    """Spatial properties and relationships of an IFC element."""
    building: Optional[str] = None
    building_storey: Optional[str] = None
    space: Optional[str] = None
    zone: Optional[str] = None
    adjacent_elements: List[str] = field(default_factory=list)
    contained_in: Optional[str] = None
    contains: List[str] = field(default_factory=list)


@dataclass
class ElementInfo:
    """Comprehensive information about an IFC element."""
    guid: str
    element_type: str
    ifc_type: str
    name: Optional[str] = None
    description: Optional[str] = None
    tag: Optional[str] = None
    
    # Properties
    properties: Dict[str, Any] = field(default_factory=dict)
    material: Optional[str] = None
    materials: List[str] = field(default_factory=list)
    
    # Geometric information
    geometry: GeometricProperties = field(default_factory=GeometricProperties)
    
    # Spatial relationships
    spatial: SpatialProperties = field(default_factory=SpatialProperties)
    
    # Type information
    type_name: Optional[str] = None
    type_properties: Dict[str, Any] = field(default_factory=dict)
    
    # Classification
    classification: Dict[str, str] = field(default_factory=dict)
    
    # Quality metrics
    quality_issues: List[str] = field(default_factory=list)
    validation_status: str = "pending"


class EnhancedIFCExtractor:
    """Enhanced IFC extractor with comprehensive element analysis capabilities."""
    
    SUPPORTED_ELEMENTS = {
        'IfcWall': 'wall',
        'IfcWallStandardCase': 'wall',
        'IfcCurtainWall': 'curtain_wall',
        'IfcDoor': 'door',
        'IfcWindow': 'window',
        'IfcSpace': 'space',
        'IfcRoom': 'room',
        'IfcSlab': 'slab',
        'IfcRoof': 'roof',
        'IfcBeam': 'beam',
        'IfcColumn': 'column',
        'IfcStair': 'stair',
        'IfcStairFlight': 'stair_flight',
        'IfcRamp': 'ramp',
        'IfcRampFlight': 'ramp_flight',
        'IfcCovering': 'covering',
        'IfcCeiling': 'ceiling',
        'IfcFloor': 'floor',
        'IfcRailing': 'railing',
        'IfcMember': 'member',
        'IfcPlate': 'plate',
        'IfcFurnishingElement': 'furniture',
        'IfcSystemFurnitureElement': 'system_furniture',
        'IfcFlowTerminal': 'flow_terminal',
        'IfcFlowSegment': 'flow_segment',
        'IfcFlowFitting': 'flow_fitting',
        'IfcDistributionElement': 'distribution_element',
        'IfcBuildingElementProxy': 'proxy_element'
    }
    
    def __init__(self, enable_geometry: bool = True, geometry_settings: Dict[str, Any] = None):
        """Initialize enhanced IFC extractor."""
        self.enable_geometry = enable_geometry
        self.geometry_settings = geometry_settings or {}
        self.model = None
        self.elements_cache = {}
        self.spatial_structure = {}
        
        # Configure geometry settings
        if self.enable_geometry:
            self.geom_settings = ifcopenshell.geom.settings()
            self.geom_settings.set(self.geom_settings.USE_PYTHON_OPENCASCADE, True)
            self.geom_settings.set(self.geom_settings.WELD_VERTICES, True)
            self.geom_settings.set(self.geom_settings.USE_WORLD_COORDS, True)
            
            # Apply custom geometry settings
            for key, value in self.geometry_settings.items():
                if hasattr(self.geom_settings, key):
                    self.geom_settings.set(getattr(self.geom_settings, key), value)
    
    def load_model(self, file_path: Path) -> bool:
        """Load IFC model from file."""
        try:
            self.model = ifcopenshell.open(str(file_path))
            self.elements_cache = {}
            self._build_spatial_structure()
            logger.info(f"Loaded IFC model: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to load IFC model {file_path}: {str(e)}")
            return False
    
    def _build_spatial_structure(self):
        """Build spatial structure hierarchy."""
        self.spatial_structure = {
            'project': {},
            'sites': {},
            'buildings': {},
            'building_storeys': {},
            'spaces': {},
            'zones': {}
        }
        
        try:
            # Project
            projects = self.model.by_type('IfcProject')
            if projects:
                project = projects[0]
                self.spatial_structure['project'] = {
                    'guid': project.GlobalId,
                    'name': getattr(project, 'Name', None),
                    'description': getattr(project, 'Description', None)
                }
            
            # Sites
            for site in self.model.by_type('IfcSite'):
                self.spatial_structure['sites'][site.GlobalId] = {
                    'guid': site.GlobalId,
                    'name': getattr(site, 'Name', None),
                    'description': getattr(site, 'Description', None)
                }
            
            # Buildings
            for building in self.model.by_type('IfcBuilding'):
                self.spatial_structure['buildings'][building.GlobalId] = {
                    'guid': building.GlobalId,
                    'name': getattr(building, 'Name', None),
                    'description': getattr(building, 'Description', None)
                }
            
            # Building storeys
            for storey in self.model.by_type('IfcBuildingStorey'):
                self.spatial_structure['building_storeys'][storey.GlobalId] = {
                    'guid': storey.GlobalId,
                    'name': getattr(storey, 'Name', None),
                    'description': getattr(storey, 'Description', None),
                    'elevation': getattr(storey, 'Elevation', None)
                }
            
            # Spaces
            for space in self.model.by_type('IfcSpace'):
                self.spatial_structure['spaces'][space.GlobalId] = {
                    'guid': space.GlobalId,
                    'name': getattr(space, 'Name', None),
                    'description': getattr(space, 'Description', None),
                    'long_name': getattr(space, 'LongName', None)
                }
            
            # Zones
            for zone in self.model.by_type('IfcZone'):
                self.spatial_structure['zones'][zone.GlobalId] = {
                    'guid': zone.GlobalId,
                    'name': getattr(zone, 'Name', None),
                    'description': getattr(zone, 'Description', None)
                }
                
        except Exception as e:
            logger.error(f"Failed to build spatial structure: {str(e)}")
    
    def extract_all_elements(self) -> Dict[str, List[ElementInfo]]:
        """Extract all supported elements from the IFC model."""
        if not self.model:
            raise ValueError("No IFC model loaded")
        
        all_elements = defaultdict(list)
        
        for ifc_type, element_type in self.SUPPORTED_ELEMENTS.items():
            try:
                elements = self.model.by_type(ifc_type)
                for element in elements:
                    element_info = self._extract_element_info(element, element_type)
                    if element_info:
                        all_elements[element_type].append(element_info)
                        
                logger.info(f"Extracted {len(elements)} {ifc_type} elements")
                
            except Exception as e:
                logger.error(f"Failed to extract {ifc_type} elements: {str(e)}")
        
        return dict(all_elements)
    
    def extract_elements_by_type(self, element_type: str) -> List[ElementInfo]:
        """Extract elements of a specific type."""
        if not self.model:
            raise ValueError("No IFC model loaded")
        
        # Find IFC type for element type
        ifc_types = [ifc_type for ifc_type, elem_type in self.SUPPORTED_ELEMENTS.items() 
                    if elem_type == element_type]
        
        if not ifc_types:
            raise ValueError(f"Unsupported element type: {element_type}")
        
        elements = []
        for ifc_type in ifc_types:
            try:
                ifc_elements = self.model.by_type(ifc_type)
                for element in ifc_elements:
                    element_info = self._extract_element_info(element, element_type)
                    if element_info:
                        elements.append(element_info)
            except Exception as e:
                logger.error(f"Failed to extract {ifc_type} elements: {str(e)}")
        
        return elements
    
    def _extract_element_info(self, element, element_type: str) -> Optional[ElementInfo]:
        """Extract comprehensive information for a single element."""
        try:
            element_info = ElementInfo(
                guid=element.GlobalId,
                element_type=element_type,
                ifc_type=element.is_a(),
                name=getattr(element, 'Name', None),
                description=getattr(element, 'Description', None),
                tag=getattr(element, 'Tag', None)
            )
            
            # Extract properties
            element_info.properties = self._extract_properties(element)
            
            # Extract materials
            element_info.material, element_info.materials = self._extract_materials(element)
            
            # Extract geometric properties
            if self.enable_geometry:
                element_info.geometry = self._extract_geometry(element)
            
            # Extract spatial relationships
            element_info.spatial = self._extract_spatial_relationships(element)
            
            # Extract type information
            element_info.type_name, element_info.type_properties = self._extract_type_information(element)
            
            # Extract classification
            element_info.classification = self._extract_classification(element)
            
            # Validate element
            element_info.quality_issues, element_info.validation_status = self._validate_element(element, element_info)
            
            return element_info
            
        except Exception as e:
            logger.error(f"Failed to extract element info for {element.GlobalId}: {str(e)}")
            return None
    
    def _extract_properties(self, element) -> Dict[str, Any]:
        """Extract all properties of an element."""
        properties = {}
        
        try:
            # Direct attributes
            for attr_name in dir(element):
                if not attr_name.startswith('_') and not callable(getattr(element, attr_name)):
                    try:
                        value = getattr(element, attr_name)
                        if value is not None and not hasattr(value, 'is_a'):
                            properties[attr_name] = value
                    except:
                        continue
            
            # Property sets
            psets = ifcopenshell.util.element.get_psets(element)
            for pset_name, pset_props in psets.items():
                if isinstance(pset_props, dict):
                    for prop_name, prop_value in pset_props.items():
                        key = f"{pset_name}.{prop_name}" if pset_name != 'Pset_Common' else prop_name
                        properties[key] = prop_value
                        
        except Exception as e:
            logger.error(f"Failed to extract properties for {element.GlobalId}: {str(e)}")
        
        return properties
    
    def _extract_materials(self, element) -> Tuple[Optional[str], List[str]]:
        """Extract material information."""
        primary_material = None
        all_materials = []
        
        try:
            # Try to get materials using ifcopenshell utilities
            materials = ifcopenshell.util.element.get_materials(element)
            if materials:
                for material in materials:
                    if hasattr(material, 'Name'):
                        mat_name = material.Name
                        all_materials.append(mat_name)
                        if primary_material is None:
                            primary_material = mat_name
                            
        except Exception as e:
            logger.error(f"Failed to extract materials for {element.GlobalId}: {str(e)}")
        
        return primary_material, all_materials
    
    def _extract_geometry(self, element) -> GeometricProperties:
        """Extract geometric properties of an element."""
        geometry = GeometricProperties()
        
        try:
            # Create geometry
            shape = ifcopenshell.geom.create_shape(self.geom_settings, element)
            if shape:
                # Get geometric data
                verts = shape.verts
                faces = shape.faces
                
                # Convert to numpy arrays for calculations
                vertices = np.array(verts).reshape((-1, 3))
                
                # Bounding box
                min_coords = np.min(vertices, axis=0)
                max_coords = np.max(vertices, axis=0)
                
                geometry.bounding_box = {
                    'min': tuple(min_coords),
                    'max': tuple(max_coords)
                }
                
                # Center point
                geometry.center_point = tuple(np.mean(vertices, axis=0))
                
                # Dimensions
                dimensions = max_coords - min_coords
                geometry.width = float(dimensions[0])
                geometry.depth = float(dimensions[1])
                geometry.height = float(dimensions[2])
                
                # Volume (approximation using bounding box)
                geometry.volume = float(np.prod(dimensions))
                
                # Try to get more accurate geometric properties
                try:
                    # Area calculation (for surfaces)
                    if element.is_a('IfcWall') or element.is_a('IfcSlab') or element.is_a('IfcRoof'):
                        # Estimate area from geometry
                        geometry.area = self._calculate_surface_area(vertices, faces)
                    
                    # Volume calculation for 3D elements
                    if element.is_a('IfcSpace') or element.is_a('IfcRoom'):
                        geometry.volume = self._calculate_volume(vertices, faces)
                        
                except Exception as e:
                    logger.debug(f"Could not calculate advanced geometry for {element.GlobalId}: {str(e)}")
                    
        except Exception as e:
            logger.error(f"Failed to extract geometry for {element.GlobalId}: {str(e)}")
        
        return geometry
    
    def _calculate_surface_area(self, vertices: np.ndarray, faces: List[int]) -> float:
        """Calculate surface area from vertices and faces."""
        try:
            total_area = 0.0
            face_array = np.array(faces).reshape((-1, 3))
            
            for face in face_array:
                # Get triangle vertices
                v1, v2, v3 = vertices[face[0]], vertices[face[1]], vertices[face[2]]
                
                # Calculate triangle area using cross product
                edge1 = v2 - v1
                edge2 = v3 - v1
                cross = np.cross(edge1, edge2)
                area = 0.5 * np.linalg.norm(cross)
                total_area += area
                
            return total_area
            
        except Exception as e:
            logger.debug(f"Failed to calculate surface area: {str(e)}")
            return 0.0
    
    def _calculate_volume(self, vertices: np.ndarray, faces: List[int]) -> float:
        """Calculate volume from vertices and faces (for closed meshes)."""
        try:
            # Simple volume calculation using divergence theorem
            volume = 0.0
            face_array = np.array(faces).reshape((-1, 3))
            
            for face in face_array:
                v1, v2, v3 = vertices[face[0]], vertices[face[1]], vertices[face[2]]
                
                # Calculate signed volume of tetrahedron formed with origin
                volume += np.dot(v1, np.cross(v2, v3)) / 6.0
                
            return abs(volume)
            
        except Exception as e:
            logger.debug(f"Failed to calculate volume: {str(e)}")
            return 0.0
    
    def _extract_spatial_relationships(self, element) -> SpatialProperties:
        """Extract spatial relationships and containment."""
        spatial = SpatialProperties()
        
        try:
            # Find spatial containment
            for rel in self.model.by_type('IfcRelContainedInSpatialStructure'):
                if element in rel.RelatedElements:
                    spatial_element = rel.RelatingStructure
                    
                    if spatial_element.is_a('IfcBuilding'):
                        spatial.building = spatial_element.Name
                    elif spatial_element.is_a('IfcBuildingStorey'):
                        spatial.building_storey = spatial_element.Name
                    elif spatial_element.is_a('IfcSpace'):
                        spatial.space = spatial_element.Name
                    elif spatial_element.is_a('IfcZone'):
                        spatial.zone = spatial_element.Name
            
            # Find adjacent elements (simplified)
            # This could be expanded with more sophisticated spatial analysis
            if element.is_a('IfcWall'):
                spatial.adjacent_elements = self._find_adjacent_walls(element)
                
        except Exception as e:
            logger.error(f"Failed to extract spatial relationships for {element.GlobalId}: {str(e)}")
        
        return spatial
    
    def _find_adjacent_walls(self, wall) -> List[str]:
        """Find walls adjacent to the given wall."""
        adjacent = []
        
        try:
            # This is a simplified implementation
            # In practice, this would involve geometric analysis
            wall_geometry = self._extract_geometry(wall)
            if not wall_geometry.center_point:
                return adjacent
            
            wall_center = np.array(wall_geometry.center_point)
            
            # Find other walls within a certain distance
            for other_wall in self.model.by_type('IfcWall'):
                if other_wall.GlobalId == wall.GlobalId:
                    continue
                    
                other_geometry = self._extract_geometry(other_wall)
                if other_geometry.center_point:
                    other_center = np.array(other_geometry.center_point)
                    distance = np.linalg.norm(wall_center - other_center)
                    
                    # If walls are close enough, consider them adjacent
                    if distance < 5.0:  # 5 units threshold
                        adjacent.append(other_wall.GlobalId)
                        
        except Exception as e:
            logger.debug(f"Failed to find adjacent walls: {str(e)}")
        
        return adjacent
    
    def _extract_type_information(self, element) -> Tuple[Optional[str], Dict[str, Any]]:
        """Extract element type information."""
        type_name = None
        type_properties = {}
        
        try:
            # Get defining type
            for rel in self.model.by_type('IfcRelDefinesByType'):
                if element in rel.RelatedObjects:
                    element_type = rel.RelatingType
                    type_name = getattr(element_type, 'Name', None)
                    
                    # Extract type properties
                    type_psets = ifcopenshell.util.element.get_psets(element_type)
                    for pset_name, pset_props in type_psets.items():
                        if isinstance(pset_props, dict):
                            for prop_name, prop_value in pset_props.items():
                                key = f"{pset_name}.{prop_name}" if pset_name != 'Pset_Common' else prop_name
                                type_properties[key] = prop_value
                                
        except Exception as e:
            logger.error(f"Failed to extract type information for {element.GlobalId}: {str(e)}")
        
        return type_name, type_properties
    
    def _extract_classification(self, element) -> Dict[str, str]:
        """Extract classification information."""
        classification = {}
        
        try:
            # Find classification associations
            for rel in self.model.by_type('IfcRelAssociatesClassification'):
                if element in rel.RelatedObjects:
                    class_ref = rel.RelatingClassification
                    
                    if hasattr(class_ref, 'ReferencedSource'):
                        source = class_ref.ReferencedSource
                        classification['system'] = getattr(source, 'Name', None)
                        classification['version'] = getattr(source, 'Edition', None)
                    
                    classification['reference'] = getattr(class_ref, 'Identification', None)
                    classification['name'] = getattr(class_ref, 'Name', None)
                    
        except Exception as e:
            logger.error(f"Failed to extract classification for {element.GlobalId}: {str(e)}")
        
        return classification
    
    def _validate_element(self, element, element_info: ElementInfo) -> Tuple[List[str], str]:
        """Validate element and identify quality issues."""
        issues = []
        status = "valid"
        
        try:
            # Basic validation checks
            if not element_info.name:
                issues.append("Missing name")
            
            if not element_info.material and not element_info.materials:
                issues.append("No material assigned")
            
            if self.enable_geometry and not element_info.geometry.center_point:
                issues.append("No geometric representation")
            
            if not element_info.spatial.building_storey and not element_info.spatial.space:
                issues.append("Not assigned to spatial structure")
            
            # Type-specific validations
            if element_info.element_type == 'wall':
                if element_info.geometry.height and element_info.geometry.height < 0.1:
                    issues.append("Wall height unusually low")
                if element_info.geometry.width and element_info.geometry.width < 0.05:
                    issues.append("Wall thickness unusually low")
            
            elif element_info.element_type in ['door', 'window']:
                if not element_info.spatial.contained_in:
                    issues.append("Opening not contained in host element")
            
            elif element_info.element_type == 'space':
                if element_info.geometry.volume and element_info.geometry.volume < 1.0:
                    issues.append("Space volume unusually small")
            
            # Determine overall status
            if issues:
                status = "warning" if len(issues) <= 2 else "error"
            
        except Exception as e:
            logger.error(f"Failed to validate element {element.GlobalId}: {str(e)}")
            issues.append(f"Validation error: {str(e)}")
            status = "error"
        
        return issues, status
    
    def get_model_summary(self) -> Dict[str, Any]:
        """Get summary statistics of the IFC model."""
        if not self.model:
            return {}
        
        summary = {
            'file_info': {
                'schema': self.model.schema,
                'mvd': getattr(self.model, 'mvd', None)
            },
            'spatial_structure': self.spatial_structure,
            'element_counts': {},
            'total_elements': 0
        }
        
        # Count elements by type
        for ifc_type, element_type in self.SUPPORTED_ELEMENTS.items():
            try:
                count = len(self.model.by_type(ifc_type))
                if count > 0:
                    summary['element_counts'][element_type] = count
                    summary['total_elements'] += count
            except:
                continue
        
        return summary