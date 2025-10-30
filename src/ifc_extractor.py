#!/usr/bin/env python3
"""
IFC Extractor Module

This module contains classes and functions for extracting data from IFC files.
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

try:
    import ifcopenshell
    import ifcopenshell.util.element
    import ifcopenshell.util.placement
except ImportError:
    print("Error: ifcopenshell is not installed. Please run 'pip install -r requirements.txt'")
    sys.exit(1)


@dataclass
class WallInfo:
    """Data class to hold comprehensive wall information."""
    global_id: str
    name: Optional[str]
    description: Optional[str]
    wall_type: Optional[str]
    height: Optional[float]
    width: Optional[float]
    length: Optional[float]
    area: Optional[float]
    volume: Optional[float]
    material: Optional[str]
    storey: Optional[str]
    related_openings: List[str]
    related_spaces: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert WallInfo to dictionary for JSON serialization."""
        return {
            'global_id': self.global_id,
            'name': self.name,
            'description': self.description,
            'wall_type': self.wall_type,
            'height': self.height,
            'width': self.width,
            'length': self.length,
            'area': self.area,
            'volume': self.volume,
            'material': self.material,
            'storey': self.storey,
            'related_openings': self.related_openings,
            'related_spaces': self.related_spaces
        }


class IFCExtractor:
    """Main class for extracting data from IFC files."""
    
    def __init__(self, ifc_file_path: Path):
        """Initialize the extractor with an IFC file."""
        self.ifc_file_path = ifc_file_path
        self.ifc_model = None
        self.load_model()
    
    def load_model(self):
        """Load the IFC model from file."""
        try:
            self.ifc_model = ifcopenshell.open(str(self.ifc_file_path))
        except Exception as e:
            print(f"Error reading IFC file: {e}")
            sys.exit(1)
    
    def get_wall_ids(self) -> List[str]:
        """Extract simple list of wall GlobalIds (original functionality)."""
        walls = self.ifc_model.by_type('IfcWall')
        return [wall.GlobalId for wall in walls]
    
    def get_detailed_wall_info(self) -> List[WallInfo]:
        """Extract detailed information about all walls."""
        walls = self.ifc_model.by_type('IfcWall')
        wall_info_list = []
        
        for wall in walls:
            wall_info = self._extract_wall_details(wall)
            wall_info_list.append(wall_info)
        
        return wall_info_list
    
    def _extract_wall_details(self, wall) -> WallInfo:
        """Extract detailed information from a single wall entity."""
        # Basic properties
        global_id = wall.GlobalId
        name = getattr(wall, 'Name', None)
        description = getattr(wall, 'Description', None)
        
        # Wall type information
        wall_type = None
        if hasattr(wall, 'IsTypedBy') and wall.IsTypedBy:
            relating_type = wall.IsTypedBy[0].RelatingType
            wall_type = getattr(relating_type, 'Name', None)
        
        # Geometric properties
        height = self._get_wall_height(wall)
        width = self._get_wall_width(wall)
        length = self._get_wall_length(wall)
        area = self._get_wall_area(wall)
        volume = self._get_wall_volume(wall)
        
        # Material information
        material = self._get_wall_material(wall)
        
        # Building storey
        storey = self._get_wall_storey(wall)
        
        # Related elements
        related_openings = self._get_related_openings(wall)
        related_spaces = self._get_related_spaces(wall)
        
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
    
    def _get_wall_height(self, wall) -> Optional[float]:
        """Extract wall height from properties or geometry."""
        try:
            # Try to get from property sets first
            psets = ifcopenshell.util.element.get_psets(wall)
            for pset_name, pset_data in psets.items():
                if 'Height' in pset_data:
                    return float(pset_data['Height'])
                if 'NominalHeight' in pset_data:
                    return float(pset_data['NominalHeight'])
            
            # If not found in properties, try to calculate from geometry
            if hasattr(wall, 'Representation') and wall.Representation:
                # This is a simplified approach - real geometry extraction is complex
                return None
        except:
            pass
        return None
    
    def _get_wall_width(self, wall) -> Optional[float]:
        """Extract wall width/thickness."""
        try:
            psets = ifcopenshell.util.element.get_psets(wall)
            for pset_name, pset_data in psets.items():
                if 'Width' in pset_data:
                    return float(pset_data['Width'])
                if 'NominalWidth' in pset_data:
                    return float(pset_data['NominalWidth'])
        except:
            pass
        return None
    
    def _get_wall_length(self, wall) -> Optional[float]:
        """Extract wall length."""
        try:
            psets = ifcopenshell.util.element.get_psets(wall)
            for pset_name, pset_data in psets.items():
                if 'Length' in pset_data:
                    return float(pset_data['Length'])
                if 'NominalLength' in pset_data:
                    return float(pset_data['NominalLength'])
        except:
            pass
        return None
    
    def _get_wall_area(self, wall) -> Optional[float]:
        """Extract wall area."""
        try:
            psets = ifcopenshell.util.element.get_psets(wall)
            for pset_name, pset_data in psets.items():
                if 'Area' in pset_data:
                    return float(pset_data['Area'])
                if 'GrossFootprintArea' in pset_data:
                    return float(pset_data['GrossFootprintArea'])
        except:
            pass
        return None
    
    def _get_wall_volume(self, wall) -> Optional[float]:
        """Extract wall volume."""
        try:
            psets = ifcopenshell.util.element.get_psets(wall)
            for pset_name, pset_data in psets.items():
                if 'Volume' in pset_data:
                    return float(pset_data['Volume'])
                if 'NetVolume' in pset_data:
                    return float(pset_data['NetVolume'])
        except:
            pass
        return None
    
    def _get_wall_material(self, wall) -> Optional[str]:
        """Extract primary material information."""
        try:
            # Look for material associations
            if hasattr(wall, 'HasAssociations'):
                for association in wall.HasAssociations:
                    if association.is_a('IfcRelAssociatesMaterial'):
                        material = association.RelatingMaterial
                        if material.is_a('IfcMaterial'):
                            return material.Name
                        elif material.is_a('IfcMaterialLayerSetUsage'):
                            layer_set = material.ForLayerSet
                            if layer_set and layer_set.MaterialLayers:
                                # Return the first material layer name
                                return layer_set.MaterialLayers[0].Material.Name
        except:
            pass
        return None
    
    def _get_wall_storey(self, wall) -> Optional[str]:
        """Get the building storey that contains this wall."""
        try:
            if hasattr(wall, 'ContainedInStructure'):
                for rel in wall.ContainedInStructure:
                    if rel.RelatingStructure.is_a('IfcBuildingStorey'):
                        return rel.RelatingStructure.Name
        except:
            pass
        return None
    
    def _get_related_openings(self, wall) -> List[str]:
        """Get IDs of openings (doors, windows) in this wall."""
        opening_ids = []
        try:
            if hasattr(wall, 'HasOpenings'):
                for opening_rel in wall.HasOpenings:
                    opening = opening_rel.RelatedOpeningElement
                    if hasattr(opening, 'HasFillings'):
                        for filling_rel in opening.HasFillings:
                            filling = filling_rel.RelatedBuildingElement
                            opening_ids.append(filling.GlobalId)
        except:
            pass
        return opening_ids
    
    def _get_related_spaces(self, wall) -> List[str]:
        """Get IDs of spaces related to this wall."""
        space_ids = []
        try:
            # This is a simplified approach - space relationships can be complex
            spaces = self.ifc_model.by_type('IfcSpace')
            # In a real implementation, you'd check geometric relationships
            # For now, just return empty list
        except:
            pass
        return space_ids
    
    def get_building_elements_summary(self) -> Dict[str, int]:
        """Get a summary count of all building elements in the model."""
        element_types = [
            'IfcWall', 'IfcDoor', 'IfcWindow', 'IfcSlab', 'IfcBeam', 
            'IfcColumn', 'IfcStair', 'IfcRoof', 'IfcSpace'
        ]
        
        summary = {}
        for element_type in element_types:
            elements = self.ifc_model.by_type(element_type)
            summary[element_type] = len(elements)
        
        return summary
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get general information about the IFC model."""
        try:
            project = self.ifc_model.by_type('IfcProject')[0]
            
            info = {
                'file_path': str(self.ifc_file_path),
                'file_size_mb': round(self.ifc_file_path.stat().st_size / (1024 * 1024), 2),
                'ifc_schema': self.ifc_model.schema,
                'project_name': getattr(project, 'Name', 'Unnamed'),
                'project_description': getattr(project, 'Description', None),
                'total_entities': len(self.ifc_model.by_type('IfcRoot'))
            }
            
            return info
        except:
            return {
                'file_path': str(self.ifc_file_path),
                'error': 'Could not extract model information'
            }