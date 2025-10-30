"""
Multi-file comparison engine for IFC model analysis.

This module provides comprehensive comparison capabilities between IFC files,
including element-level changes, version control, and difference analysis.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any, Set
from collections import defaultdict
from enum import Enum
import numpy as np
from difflib import SequenceMatcher

from .enhanced_ifc_extractor import ElementInfo, EnhancedIFCExtractor
from .geometric_analyzer import GeometricAnalyzer

logger = logging.getLogger(__name__)


class ChangeType(Enum):
    """Types of changes between IFC models."""
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    MOVED = "moved"
    UNCHANGED = "unchanged"


@dataclass
class ElementChange:
    """Represents a change to an IFC element."""
    element_guid: str
    change_type: ChangeType
    element_type: str
    
    # Original and new values
    old_element: Optional[ElementInfo] = None
    new_element: Optional[ElementInfo] = None
    
    # Specific changes
    property_changes: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)  # property: (old, new)
    geometric_changes: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)
    spatial_changes: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)
    material_changes: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)
    
    # Change significance
    significance: str = "minor"  # "minor", "major", "critical"
    impact_score: float = 0.0


@dataclass
class ComparisonSummary:
    """Summary of comparison between two IFC models."""
    file1_path: str
    file2_path: str
    comparison_timestamp: str
    
    # Element counts
    total_elements_file1: int = 0
    total_elements_file2: int = 0
    
    # Change counts
    added_elements: int = 0
    removed_elements: int = 0
    modified_elements: int = 0
    unchanged_elements: int = 0
    
    # Change significance
    minor_changes: int = 0
    major_changes: int = 0
    critical_changes: int = 0
    
    # Overall metrics
    similarity_score: float = 0.0  # 0.0 to 1.0
    change_ratio: float = 0.0
    complexity_change: float = 0.0


@dataclass
class ComparisonResult:
    """Complete comparison result between two IFC models."""
    summary: ComparisonSummary
    element_changes: List[ElementChange] = field(default_factory=list)
    type_statistics: Dict[str, Dict[str, int]] = field(default_factory=dict)
    spatial_changes: Dict[str, Any] = field(default_factory=dict)
    quality_changes: Dict[str, float] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)


class ComparisonEngine:
    """Engine for comparing IFC models and analyzing changes."""
    
    def __init__(self, 
                 enable_geometry: bool = True,
                 similarity_threshold: float = 0.95,
                 position_tolerance: float = 0.1):
        """Initialize comparison engine."""
        self.enable_geometry = enable_geometry
        self.similarity_threshold = similarity_threshold
        self.position_tolerance = position_tolerance
        
        self.extractor = EnhancedIFCExtractor(enable_geometry=enable_geometry)
        self.analyzer = GeometricAnalyzer()
    
    def compare_files(self, file1_path: str, file2_path: str) -> ComparisonResult:
        """Compare two IFC files and return comprehensive analysis."""
        logger.info(f"Comparing IFC files: {file1_path} vs {file2_path}")
        
        # Load and extract elements from both files
        elements1 = self._load_and_extract(file1_path, "File1")
        elements2 = self._load_and_extract(file2_path, "File2")
        
        # Create comparison summary
        summary = ComparisonSummary(
            file1_path=file1_path,
            file2_path=file2_path,
            comparison_timestamp=self._get_timestamp()
        )
        
        # Calculate element counts
        summary.total_elements_file1 = sum(len(elem_list) for elem_list in elements1.values())
        summary.total_elements_file2 = sum(len(elem_list) for elem_list in elements2.values())
        
        # Perform element-by-element comparison
        element_changes = self._compare_elements(elements1, elements2)
        
        # Update summary with change counts
        self._update_summary_counts(summary, element_changes)
        
        # Calculate similarity and change metrics
        summary.similarity_score = self._calculate_similarity_score(element_changes, summary)
        summary.change_ratio = (summary.added_elements + summary.removed_elements + summary.modified_elements) / max(summary.total_elements_file1, 1)
        
        # Analyze type-specific changes
        type_statistics = self._analyze_type_changes(elements1, elements2, element_changes)
        
        # Analyze spatial changes
        spatial_changes = self._analyze_spatial_changes(elements1, elements2)
        
        # Compare quality metrics
        quality_changes = self._compare_quality_metrics(elements1, elements2)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(element_changes, summary)
        
        return ComparisonResult(
            summary=summary,
            element_changes=element_changes,
            type_statistics=type_statistics,
            spatial_changes=spatial_changes,
            quality_changes=quality_changes,
            recommendations=recommendations
        )
    
    def _load_and_extract(self, file_path: str, label: str) -> Dict[str, List[ElementInfo]]:
        """Load IFC file and extract all elements."""
        try:
            if not self.extractor.load_model(file_path):
                raise ValueError(f"Failed to load IFC model: {file_path}")
            
            elements = self.extractor.extract_all_elements()
            logger.info(f"Extracted {sum(len(elem_list) for elem_list in elements.values())} elements from {label}")
            return elements
            
        except Exception as e:
            logger.error(f"Error loading {label}: {str(e)}")
            return {}
    
    def _compare_elements(self, elements1: Dict[str, List[ElementInfo]], 
                         elements2: Dict[str, List[ElementInfo]]) -> List[ElementChange]:
        """Compare elements between two models."""
        changes = []
        
        # Create lookup dictionaries by GUID
        guid_to_element1 = self._create_guid_lookup(elements1)
        guid_to_element2 = self._create_guid_lookup(elements2)
        
        all_guids = set(guid_to_element1.keys()) | set(guid_to_element2.keys())
        
        for guid in all_guids:
            element1 = guid_to_element1.get(guid)
            element2 = guid_to_element2.get(guid)
            
            change = self._analyze_element_change(guid, element1, element2)
            if change:
                changes.append(change)
        
        logger.info(f"Analyzed {len(changes)} element changes")
        return changes
    
    def _create_guid_lookup(self, elements: Dict[str, List[ElementInfo]]) -> Dict[str, ElementInfo]:
        """Create GUID to element lookup dictionary."""
        lookup = {}
        for element_list in elements.values():
            for element in element_list:
                lookup[element.guid] = element
        return lookup
    
    def _analyze_element_change(self, guid: str, 
                               element1: Optional[ElementInfo], 
                               element2: Optional[ElementInfo]) -> Optional[ElementChange]:
        """Analyze change for a single element."""
        try:
            # Determine change type
            if element1 is None and element2 is not None:
                # Element added
                change_type = ChangeType.ADDED
                element_type = element2.element_type
            elif element1 is not None and element2 is None:
                # Element removed
                change_type = ChangeType.REMOVED
                element_type = element1.element_type
            elif element1 is not None and element2 is not None:
                # Element might be modified
                element_type = element1.element_type
                
                if self._elements_identical(element1, element2):
                    change_type = ChangeType.UNCHANGED
                else:
                    change_type = ChangeType.MODIFIED
                    
                    # Check if element was moved significantly
                    if self._element_moved_significantly(element1, element2):
                        change_type = ChangeType.MOVED
            else:
                return None
            
            # Create change object
            change = ElementChange(
                element_guid=guid,
                change_type=change_type,
                element_type=element_type,
                old_element=element1,
                new_element=element2
            )
            
            # Analyze specific changes for modified elements
            if change_type in [ChangeType.MODIFIED, ChangeType.MOVED]:
                self._analyze_specific_changes(change, element1, element2)
            
            # Calculate significance and impact
            self._calculate_change_significance(change)
            
            return change
            
        except Exception as e:
            logger.error(f"Error analyzing change for element {guid}: {str(e)}")
            return None
    
    def _elements_identical(self, element1: ElementInfo, element2: ElementInfo) -> bool:
        """Check if two elements are identical."""
        try:
            # Quick checks first
            if element1.element_type != element2.element_type:
                return False
            
            if element1.name != element2.name:
                return False
            
            # Check material
            if element1.material != element2.material:
                return False
            
            # Check geometric properties (with tolerance)
            if self.enable_geometry and element1.geometry and element2.geometry:
                if not self._geometry_identical(element1.geometry, element2.geometry):
                    return False
            
            # Check key properties (simplified)
            properties1 = element1.properties or {}
            properties2 = element2.properties or {}
            
            # Compare only common keys
            common_keys = set(properties1.keys()) & set(properties2.keys())
            for key in common_keys:
                if properties1[key] != properties2[key]:
                    return False
            
            return True
            
        except Exception:
            return False
    
    def _geometry_identical(self, geom1, geom2) -> bool:
        """Check if geometries are identical within tolerance."""
        if not geom1.center_point or not geom2.center_point:
            return geom1.center_point == geom2.center_point
        
        # Check position
        pos1 = np.array(geom1.center_point)
        pos2 = np.array(geom2.center_point)
        if np.linalg.norm(pos1 - pos2) > self.position_tolerance:
            return False
        
        # Check dimensions (with relative tolerance)
        for attr in ['width', 'height', 'depth', 'volume', 'area']:
            val1 = getattr(geom1, attr)
            val2 = getattr(geom2, attr)
            
            if val1 is None or val2 is None:
                if val1 != val2:
                    return False
            else:
                # Relative tolerance check
                rel_diff = abs(val1 - val2) / max(abs(val1), abs(val2), 1e-10)
                if rel_diff > 0.01:  # 1% tolerance
                    return False
        
        return True
    
    def _element_moved_significantly(self, element1: ElementInfo, element2: ElementInfo) -> bool:
        """Check if element moved significantly."""
        if not self.enable_geometry:
            return False
        
        if not element1.geometry.center_point or not element2.geometry.center_point:
            return False
        
        pos1 = np.array(element1.geometry.center_point)
        pos2 = np.array(element2.geometry.center_point)
        distance = np.linalg.norm(pos1 - pos2)
        
        return distance > self.position_tolerance * 10  # 10x tolerance for "significant" move
    
    def _analyze_specific_changes(self, change: ElementChange, 
                                 element1: ElementInfo, element2: ElementInfo):
        """Analyze specific changes between two elements."""
        try:
            # Property changes
            props1 = element1.properties or {}
            props2 = element2.properties or {}
            all_prop_keys = set(props1.keys()) | set(props2.keys())
            
            for key in all_prop_keys:
                val1 = props1.get(key)
                val2 = props2.get(key)
                if val1 != val2:
                    change.property_changes[key] = (val1, val2)
            
            # Geometric changes
            if self.enable_geometry and element1.geometry and element2.geometry:
                self._analyze_geometric_changes(change, element1.geometry, element2.geometry)
            
            # Material changes
            if element1.material != element2.material:
                change.material_changes['primary_material'] = (element1.material, element2.material)
            
            if set(element1.materials) != set(element2.materials):
                change.material_changes['all_materials'] = (element1.materials, element2.materials)
            
            # Spatial changes
            self._analyze_spatial_changes_element(change, element1.spatial, element2.spatial)
            
        except Exception as e:
            logger.error(f"Error analyzing specific changes for {change.element_guid}: {str(e)}")
    
    def _analyze_geometric_changes(self, change: ElementChange, geom1, geom2):
        """Analyze geometric changes between elements."""
        geometric_attrs = ['width', 'height', 'depth', 'volume', 'area', 'center_point']
        
        for attr in geometric_attrs:
            val1 = getattr(geom1, attr, None)
            val2 = getattr(geom2, attr, None)
            
            if val1 != val2:
                # For numeric values, check if change is significant
                if isinstance(val1, (int, float)) and isinstance(val2, (int, float)):
                    if abs(val1 - val2) / max(abs(val1), abs(val2), 1e-10) > 0.01:
                        change.geometric_changes[attr] = (val1, val2)
                else:
                    change.geometric_changes[attr] = (val1, val2)
    
    def _analyze_spatial_changes_element(self, change: ElementChange, spatial1, spatial2):
        """Analyze spatial changes for an element."""
        spatial_attrs = ['building', 'building_storey', 'space', 'zone']
        
        for attr in spatial_attrs:
            val1 = getattr(spatial1, attr, None)
            val2 = getattr(spatial2, attr, None)
            
            if val1 != val2:
                change.spatial_changes[attr] = (val1, val2)
    
    def _calculate_change_significance(self, change: ElementChange):
        """Calculate the significance of a change."""
        try:
            impact_score = 0.0
            
            # Base impact based on change type
            if change.change_type == ChangeType.ADDED:
                impact_score += 3.0
            elif change.change_type == ChangeType.REMOVED:
                impact_score += 5.0
            elif change.change_type == ChangeType.MOVED:
                impact_score += 2.0
            elif change.change_type == ChangeType.MODIFIED:
                impact_score += 1.0
            
            # Add impact for specific changes
            impact_score += len(change.property_changes) * 0.1
            impact_score += len(change.geometric_changes) * 0.5
            impact_score += len(change.material_changes) * 0.3
            impact_score += len(change.spatial_changes) * 0.2
            
            # Adjust based on element type importance
            element_importance = {
                'wall': 1.0, 'column': 1.2, 'beam': 1.1,
                'door': 0.8, 'window': 0.8, 'space': 0.9,
                'furniture': 0.5
            }
            multiplier = element_importance.get(change.element_type, 1.0)
            impact_score *= multiplier
            
            change.impact_score = impact_score
            
            # Determine significance level
            if impact_score >= 4.0:
                change.significance = "critical"
            elif impact_score >= 2.0:
                change.significance = "major"
            else:
                change.significance = "minor"
                
        except Exception as e:
            logger.error(f"Error calculating significance: {str(e)}")
            change.impact_score = 1.0
            change.significance = "minor"
    
    def _update_summary_counts(self, summary: ComparisonSummary, changes: List[ElementChange]):
        """Update summary with change counts."""
        for change in changes:
            if change.change_type == ChangeType.ADDED:
                summary.added_elements += 1
            elif change.change_type == ChangeType.REMOVED:
                summary.removed_elements += 1
            elif change.change_type in [ChangeType.MODIFIED, ChangeType.MOVED]:
                summary.modified_elements += 1
            else:
                summary.unchanged_elements += 1
            
            if change.significance == "minor":
                summary.minor_changes += 1
            elif change.significance == "major":
                summary.major_changes += 1
            else:
                summary.critical_changes += 1
    
    def _calculate_similarity_score(self, changes: List[ElementChange], summary: ComparisonSummary) -> float:
        """Calculate overall similarity score between models."""
        try:
            total_elements = max(summary.total_elements_file1, summary.total_elements_file2, 1)
            unchanged = len([c for c in changes if c.change_type == ChangeType.UNCHANGED])
            modified = len([c for c in changes if c.change_type in [ChangeType.MODIFIED, ChangeType.MOVED]])
            
            # Weight unchanged elements fully, modified elements partially
            similarity_score = (unchanged + modified * 0.5) / total_elements
            return min(max(similarity_score, 0.0), 1.0)
            
        except Exception:
            return 0.0
    
    def _analyze_type_changes(self, elements1: Dict[str, List[ElementInfo]], 
                             elements2: Dict[str, List[ElementInfo]],
                             changes: List[ElementChange]) -> Dict[str, Dict[str, int]]:
        """Analyze changes by element type."""
        type_stats = defaultdict(lambda: defaultdict(int))
        
        # Count changes by type
        for change in changes:
            element_type = change.element_type
            change_type = change.change_type.value
            type_stats[element_type][change_type] += 1
        
        # Add unchanged counts
        for element_type in set(elements1.keys()) | set(elements2.keys()):
            if element_type not in type_stats:
                type_stats[element_type]['unchanged'] = len(elements1.get(element_type, []))
        
        return dict(type_stats)
    
    def _analyze_spatial_changes(self, elements1: Dict[str, List[ElementInfo]], 
                                elements2: Dict[str, List[ElementInfo]]) -> Dict[str, Any]:
        """Analyze changes in spatial structure."""
        spatial_changes = {}
        
        try:
            # Get spatial structures from both models
            spatial1 = self._extract_spatial_structure(elements1)
            spatial2 = self._extract_spatial_structure(elements2)
            
            # Compare buildings
            buildings1 = set(spatial1.get('buildings', []))
            buildings2 = set(spatial2.get('buildings', []))
            
            spatial_changes['buildings'] = {
                'added': list(buildings2 - buildings1),
                'removed': list(buildings1 - buildings2),
                'common': list(buildings1 & buildings2)
            }
            
            # Compare storeys
            storeys1 = set(spatial1.get('storeys', []))
            storeys2 = set(spatial2.get('storeys', []))
            
            spatial_changes['storeys'] = {
                'added': list(storeys2 - storeys1),
                'removed': list(storeys1 - storeys2),
                'common': list(storeys1 & storeys2)
            }
            
            # Compare spaces
            spaces1 = set(spatial1.get('spaces', []))
            spaces2 = set(spatial2.get('spaces', []))
            
            spatial_changes['spaces'] = {
                'added': list(spaces2 - spaces1),
                'removed': list(spaces1 - spaces2),
                'common': list(spaces1 & spaces2)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing spatial changes: {str(e)}")
            spatial_changes['error'] = str(e)
        
        return spatial_changes
    
    def _extract_spatial_structure(self, elements: Dict[str, List[ElementInfo]]) -> Dict[str, List[str]]:
        """Extract spatial structure from elements."""
        structure = {
            'buildings': [],
            'storeys': [],
            'spaces': []
        }
        
        all_elements = []
        for element_list in elements.values():
            all_elements.extend(element_list)
        
        for element in all_elements:
            if element.spatial.building:
                if element.spatial.building not in structure['buildings']:
                    structure['buildings'].append(element.spatial.building)
            
            if element.spatial.building_storey:
                if element.spatial.building_storey not in structure['storeys']:
                    structure['storeys'].append(element.spatial.building_storey)
            
            if element.spatial.space:
                if element.spatial.space not in structure['spaces']:
                    structure['spaces'].append(element.spatial.space)
        
        return structure
    
    def _compare_quality_metrics(self, elements1: Dict[str, List[ElementInfo]], 
                                elements2: Dict[str, List[ElementInfo]]) -> Dict[str, float]:
        """Compare quality metrics between models."""
        quality_changes = {}
        
        try:
            # Analyze both models
            result1 = self.analyzer.analyze_elements(elements1)
            result2 = self.analyzer.analyze_elements(elements2)
            
            # Compare metrics
            metrics1 = result1.quality_metrics
            metrics2 = result2.quality_metrics
            
            common_metrics = set(metrics1.keys()) & set(metrics2.keys())
            
            for metric in common_metrics:
                val1 = metrics1.get(metric, 0.0)
                val2 = metrics2.get(metric, 0.0)
                quality_changes[metric] = val2 - val1
                
        except Exception as e:
            logger.error(f"Error comparing quality metrics: {str(e)}")
            quality_changes['calculation_error'] = 1.0
        
        return quality_changes
    
    def _generate_recommendations(self, changes: List[ElementChange], 
                                 summary: ComparisonSummary) -> List[str]:
        """Generate recommendations based on comparison results."""
        recommendations = []
        
        try:
            # High-level recommendations
            if summary.critical_changes > 0:
                recommendations.append(f"⚠️ {summary.critical_changes} critical changes detected - review carefully")
            
            if summary.removed_elements > summary.added_elements * 2:
                recommendations.append("Many elements were removed - verify this is intentional")
            
            if summary.change_ratio > 0.5:
                recommendations.append("High change ratio - consider this a major revision")
            
            # Element-specific recommendations
            critical_changes = [c for c in changes if c.significance == "critical"]
            if critical_changes:
                structural_critical = [c for c in critical_changes if c.element_type in ['wall', 'beam', 'column']]
                if structural_critical:
                    recommendations.append("Critical structural changes detected - structural review recommended")
            
            # Material changes
            material_changes = [c for c in changes if c.material_changes]
            if len(material_changes) > 10:
                recommendations.append("Significant material changes - update specifications and cost estimates")
            
            # Spatial changes
            moved_elements = [c for c in changes if c.change_type == ChangeType.MOVED]
            if len(moved_elements) > 5:
                recommendations.append("Multiple elements moved - verify spatial coordination")
                
        except Exception as e:
            logger.error(f"Error generating recommendations: {str(e)}")
            recommendations.append("Error generating specific recommendations")
        
        return recommendations
    
    def _get_timestamp(self) -> str:
        """Get current timestamp."""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def compare_multiple_files(self, file_paths: List[str]) -> Dict[str, ComparisonResult]:
        """Compare multiple IFC files against each other."""
        results = {}
        
        for i, file1 in enumerate(file_paths):
            for j, file2 in enumerate(file_paths[i+1:], i+1):
                comparison_key = f"{i}_{j}"
                try:
                    result = self.compare_files(file1, file2)
                    results[comparison_key] = result
                    logger.info(f"Completed comparison: {file1} vs {file2}")
                except Exception as e:
                    logger.error(f"Failed comparison {file1} vs {file2}: {str(e)}")
        
        return results
    
    def track_version_changes(self, file_versions: List[Tuple[str, str]]) -> List[ComparisonResult]:
        """Track changes across multiple versions of the same file."""
        version_results = []
        
        for i in range(len(file_versions) - 1):
            current_version = file_versions[i]
            next_version = file_versions[i + 1]
            
            try:
                result = self.compare_files(current_version[1], next_version[1])
                result.summary.file1_path = f"{current_version[0]} ({current_version[1]})"
                result.summary.file2_path = f"{next_version[0]} ({next_version[1]})"
                version_results.append(result)
                
                logger.info(f"Version comparison: {current_version[0]} -> {next_version[0]}")
            except Exception as e:
                logger.error(f"Failed version comparison: {str(e)}")
        
        return version_results