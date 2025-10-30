"""
Geometric analysis and validation engine for IFC elements.

This module provides comprehensive geometric analysis, validation, clash detection,
and spatial relationship analysis for IFC building elements.
"""

import numpy as np
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Set, Any
from collections import defaultdict
import math
from scipy.spatial.distance import cdist
from scipy.spatial import ConvexHull
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import warnings

from .enhanced_ifc_extractor import ElementInfo, GeometricProperties

logger = logging.getLogger(__name__)

# Suppress shapely warnings for better log clarity
warnings.filterwarnings('ignore', category=RuntimeWarning, module='shapely')


@dataclass
class GeometricValidationIssue:
    """Represents a geometric validation issue."""
    element_guid: str
    issue_type: str
    severity: str  # 'error', 'warning', 'info'
    description: str
    suggested_fix: Optional[str] = None
    affected_elements: List[str] = field(default_factory=list)


@dataclass
class ClashResult:
    """Represents a clash between two elements."""
    element1_guid: str
    element2_guid: str
    element1_type: str
    element2_type: str
    clash_type: str  # 'overlap', 'intersection', 'proximity'
    severity: str
    distance: float
    overlap_volume: Optional[float] = None
    description: str = ""


@dataclass
class SpatialRelationship:
    """Represents a spatial relationship between elements."""
    element1_guid: str
    element2_guid: str
    relationship_type: str  # 'adjacent', 'contains', 'above', 'below', 'connected'
    confidence: float  # 0.0 to 1.0
    distance: float
    shared_area: Optional[float] = None


@dataclass
class GeometricAnalysisResult:
    """Complete geometric analysis results."""
    total_elements: int = 0
    analyzed_elements: int = 0
    validation_issues: List[GeometricValidationIssue] = field(default_factory=list)
    clashes: List[ClashResult] = field(default_factory=list)
    spatial_relationships: List[SpatialRelationship] = field(default_factory=list)
    quality_metrics: Dict[str, float] = field(default_factory=dict)
    statistics: Dict[str, Any] = field(default_factory=dict)


class GeometricAnalyzer:
    """Comprehensive geometric analysis and validation engine."""
    
    # Tolerance values for geometric analysis (in model units)
    PROXIMITY_TOLERANCE = 0.1  # 10cm
    OVERLAP_TOLERANCE = 0.01   # 1cm
    ADJACENCY_TOLERANCE = 0.05 # 5cm
    SMALL_VOLUME_THRESHOLD = 0.001  # 0.001 cubic units
    THIN_ELEMENT_THRESHOLD = 0.05   # 5cm
    
    def __init__(self, tolerance_settings: Dict[str, float] = None):
        """Initialize geometric analyzer."""
        if tolerance_settings:
            for key, value in tolerance_settings.items():
                if hasattr(self, key):
                    setattr(self, key, value)
    
    def analyze_elements(self, elements: Dict[str, List[ElementInfo]]) -> GeometricAnalysisResult:
        """Perform comprehensive geometric analysis on elements."""
        result = GeometricAnalysisResult()
        
        # Flatten elements list
        all_elements = []
        for element_list in elements.values():
            all_elements.extend(element_list)
        
        result.total_elements = len(all_elements)
        logger.info(f"Starting geometric analysis of {result.total_elements} elements")
        
        # Filter elements with geometry
        geometric_elements = [elem for elem in all_elements if elem.geometry.center_point]
        result.analyzed_elements = len(geometric_elements)
        
        if result.analyzed_elements == 0:
            logger.warning("No elements with geometric information found")
            return result
        
        # Perform validation
        logger.info("Performing geometric validation")
        result.validation_issues = self._validate_geometry(geometric_elements)
        
        # Detect clashes
        logger.info("Detecting geometric clashes")
        result.clashes = self._detect_clashes(geometric_elements)
        
        # Analyze spatial relationships
        logger.info("Analyzing spatial relationships")
        result.spatial_relationships = self._analyze_spatial_relationships(geometric_elements)
        
        # Calculate quality metrics
        logger.info("Calculating quality metrics")
        result.quality_metrics = self._calculate_quality_metrics(geometric_elements, result)
        
        # Generate statistics
        result.statistics = self._generate_statistics(geometric_elements, result)
        
        logger.info(f"Geometric analysis completed: {len(result.validation_issues)} issues, "
                   f"{len(result.clashes)} clashes, {len(result.spatial_relationships)} relationships")
        
        return result
    
    def _validate_geometry(self, elements: List[ElementInfo]) -> List[GeometricValidationIssue]:
        """Validate geometric properties of elements."""
        issues = []
        
        for element in elements:
            try:
                # Check for missing geometric data
                if not element.geometry.center_point:
                    issues.append(GeometricValidationIssue(
                        element_guid=element.guid,
                        issue_type="missing_geometry",
                        severity="error",
                        description="Element has no geometric representation",
                        suggested_fix="Check element definition in IFC model"
                    ))
                    continue
                
                # Check for zero or negative volumes
                if element.geometry.volume is not None and element.geometry.volume <= 0:
                    issues.append(GeometricValidationIssue(
                        element_guid=element.guid,
                        issue_type="invalid_volume",
                        severity="error",
                        description=f"Element has invalid volume: {element.geometry.volume}",
                        suggested_fix="Review element geometry definition"
                    ))
                
                # Check for unusually small volumes
                if (element.geometry.volume is not None and 
                    0 < element.geometry.volume < self.SMALL_VOLUME_THRESHOLD and
                    element.element_type not in ['door', 'window']):
                    issues.append(GeometricValidationIssue(
                        element_guid=element.guid,
                        issue_type="small_volume",
                        severity="warning",
                        description=f"Element has unusually small volume: {element.geometry.volume:.6f}",
                        suggested_fix="Verify element dimensions"
                    ))
                
                # Check for thin elements
                self._check_thin_elements(element, issues)
                
                # Check for invalid dimensions
                self._check_invalid_dimensions(element, issues)
                
                # Check bounding box validity
                self._check_bounding_box(element, issues)
                
            except Exception as e:
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="validation_error",
                    severity="error",
                    description=f"Error during geometric validation: {str(e)}",
                    suggested_fix="Check element data integrity"
                ))
                logger.error(f"Error validating element {element.guid}: {str(e)}")
        
        return issues
    
    def _check_thin_elements(self, element: ElementInfo, issues: List[GeometricValidationIssue]):
        """Check for unusually thin elements."""
        geometry = element.geometry
        
        if not all([geometry.width, geometry.height, geometry.depth]):
            return
        
        dimensions = [geometry.width, geometry.height, geometry.depth]
        min_dim = min(dimensions)
        max_dim = max(dimensions)
        
        # Check if element is unusually thin
        if min_dim < self.THIN_ELEMENT_THRESHOLD:
            # Exception for certain element types that can be thin
            if element.element_type not in ['slab', 'roof', 'covering', 'plate']:
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="thin_element",
                    severity="warning",
                    description=f"Element is unusually thin: {min_dim:.3f}",
                    suggested_fix="Verify element thickness is correct"
                ))
        
        # Check aspect ratio for certain elements
        if max_dim > 0 and min_dim / max_dim < 0.01:
            if element.element_type in ['wall', 'beam', 'column']:
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="extreme_aspect_ratio",
                    severity="warning",
                    description=f"Element has extreme aspect ratio: {max_dim/min_dim:.1f}:1",
                    suggested_fix="Check element proportions"
                ))
    
    def _check_invalid_dimensions(self, element: ElementInfo, issues: List[GeometricValidationIssue]):
        """Check for invalid dimensions."""
        geometry = element.geometry
        
        # Check for negative dimensions
        for dim_name, dim_value in [('width', geometry.width), ('height', geometry.height), ('depth', geometry.depth)]:
            if dim_value is not None and dim_value < 0:
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="negative_dimension",
                    severity="error",
                    description=f"Element has negative {dim_name}: {dim_value}",
                    suggested_fix="Check element coordinate system"
                ))
        
        # Check for zero dimensions
        zero_dims = []
        for dim_name, dim_value in [('width', geometry.width), ('height', geometry.height), ('depth', geometry.depth)]:
            if dim_value is not None and dim_value == 0:
                zero_dims.append(dim_name)
        
        if zero_dims:
            issues.append(GeometricValidationIssue(
                element_guid=element.guid,
                issue_type="zero_dimension",
                severity="warning",
                description=f"Element has zero {', '.join(zero_dims)}",
                suggested_fix="Verify element geometry"
            ))
    
    def _check_bounding_box(self, element: ElementInfo, issues: List[GeometricValidationIssue]):
        """Check bounding box validity."""
        if not element.geometry.bounding_box:
            return
        
        bbox = element.geometry.bounding_box
        
        try:
            min_coords = np.array(bbox['min'])
            max_coords = np.array(bbox['max'])
            
            # Check if bounding box is valid
            if np.any(min_coords > max_coords):
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="invalid_bounding_box",
                    severity="error",
                    description="Element has invalid bounding box",
                    suggested_fix="Check element geometry definition"
                ))
            
            # Check for degenerate bounding box
            dimensions = max_coords - min_coords
            if np.any(dimensions <= 0):
                issues.append(GeometricValidationIssue(
                    element_guid=element.guid,
                    issue_type="degenerate_bounding_box",
                    severity="warning",
                    description="Element has degenerate bounding box",
                    suggested_fix="Verify element has valid geometry"
                ))
                
        except Exception as e:
            issues.append(GeometricValidationIssue(
                element_guid=element.guid,
                issue_type="bounding_box_error",
                severity="error",
                description=f"Error checking bounding box: {str(e)}",
                suggested_fix="Check bounding box data"
            ))
    
    def _detect_clashes(self, elements: List[ElementInfo]) -> List[ClashResult]:
        """Detect geometric clashes between elements."""
        clashes = []
        
        # Group elements by type for more efficient clash detection
        elements_by_type = defaultdict(list)
        for element in elements:
            elements_by_type[element.element_type].append(element)
        
        # Define clash rules (which element types should be checked against each other)
        clash_rules = self._get_clash_rules()
        
        for type1, type2_list in clash_rules.items():
            if type1 not in elements_by_type:
                continue
                
            for type2 in type2_list:
                if type2 not in elements_by_type:
                    continue
                
                # Check clashes between elements of these types
                elements1 = elements_by_type[type1]
                elements2 = elements_by_type[type2] if type1 != type2 else elements1
                
                for i, elem1 in enumerate(elements1):
                    start_j = i + 1 if type1 == type2 else 0
                    for elem2 in elements2[start_j:]:
                        if elem1.guid == elem2.guid:
                            continue
                        
                        clash = self._check_element_clash(elem1, elem2)
                        if clash:
                            clashes.append(clash)
        
        return clashes
    
    def _get_clash_rules(self) -> Dict[str, List[str]]:
        """Define which element types should be checked for clashes."""
        return {
            'wall': ['wall', 'beam', 'column'],
            'slab': ['beam', 'column', 'wall'],
            'beam': ['beam', 'column', 'wall', 'slab'],
            'column': ['column', 'beam', 'wall', 'slab'],
            'door': ['wall'],  # Doors should be properly cut from walls
            'window': ['wall'],  # Windows should be properly cut from walls
            'furniture': ['wall', 'column', 'beam'],
            'proxy_element': ['wall', 'beam', 'column', 'slab']
        }
    
    def _check_element_clash(self, elem1: ElementInfo, elem2: ElementInfo) -> Optional[ClashResult]:
        """Check for clash between two elements."""
        try:
            # Skip if either element doesn't have geometry
            if not elem1.geometry.center_point or not elem2.geometry.center_point:
                return None
            
            # Calculate distance between centers
            center1 = np.array(elem1.geometry.center_point)
            center2 = np.array(elem2.geometry.center_point)
            distance = np.linalg.norm(center1 - center2)
            
            # Check bounding box intersection
            if elem1.geometry.bounding_box and elem2.geometry.bounding_box:
                bbox1 = elem1.geometry.bounding_box
                bbox2 = elem2.geometry.bounding_box
                
                if self._bounding_boxes_intersect(bbox1, bbox2):
                    overlap_volume = self._calculate_overlap_volume(bbox1, bbox2)
                    
                    # Determine clash type and severity
                    if overlap_volume > self.OVERLAP_TOLERANCE:
                        severity = "error" if overlap_volume > 1.0 else "warning"
                        clash_type = "overlap"
                    else:
                        severity = "warning"
                        clash_type = "intersection"
                    
                    return ClashResult(
                        element1_guid=elem1.guid,
                        element2_guid=elem2.guid,
                        element1_type=elem1.element_type,
                        element2_type=elem2.element_type,
                        clash_type=clash_type,
                        severity=severity,
                        distance=distance,
                        overlap_volume=overlap_volume,
                        description=f"{elem1.element_type} and {elem2.element_type} {clash_type}"
                    )
            
            # Check for proximity clashes
            if distance < self.PROXIMITY_TOLERANCE:
                # Special handling for intentional connections
                if self._is_intentional_connection(elem1, elem2):
                    return None
                
                return ClashResult(
                    element1_guid=elem1.guid,
                    element2_guid=elem2.guid,
                    element1_type=elem1.element_type,
                    element2_type=elem2.element_type,
                    clash_type="proximity",
                    severity="info",
                    distance=distance,
                    description=f"{elem1.element_type} and {elem2.element_type} are very close"
                )
            
        except Exception as e:
            logger.error(f"Error checking clash between {elem1.guid} and {elem2.guid}: {str(e)}")
        
        return None
    
    def _bounding_boxes_intersect(self, bbox1: Dict, bbox2: Dict) -> bool:
        """Check if two bounding boxes intersect."""
        try:
            min1, max1 = np.array(bbox1['min']), np.array(bbox1['max'])
            min2, max2 = np.array(bbox2['min']), np.array(bbox2['max'])
            
            # Check if boxes are separated in any dimension
            return not np.any(max1 < min2) and not np.any(max2 < min1)
            
        except Exception:
            return False
    
    def _calculate_overlap_volume(self, bbox1: Dict, bbox2: Dict) -> float:
        """Calculate overlap volume between two bounding boxes."""
        try:
            min1, max1 = np.array(bbox1['min']), np.array(bbox1['max'])
            min2, max2 = np.array(bbox2['min']), np.array(bbox2['max'])
            
            # Calculate intersection bounds
            intersection_min = np.maximum(min1, min2)
            intersection_max = np.minimum(max1, max2)
            
            # Check if there's actual intersection
            if np.any(intersection_min >= intersection_max):
                return 0.0
            
            # Calculate volume
            dimensions = intersection_max - intersection_min
            return float(np.prod(dimensions))
            
        except Exception:
            return 0.0
    
    def _is_intentional_connection(self, elem1: ElementInfo, elem2: ElementInfo) -> bool:
        """Check if proximity between elements is intentional (e.g., wall-column connection)."""
        # Define intentional connection types
        intentional_connections = {
            ('wall', 'column'),
            ('wall', 'beam'),
            ('slab', 'column'),
            ('slab', 'beam'),
            ('beam', 'column')
        }
        
        connection = tuple(sorted([elem1.element_type, elem2.element_type]))
        return connection in intentional_connections
    
    def _analyze_spatial_relationships(self, elements: List[ElementInfo]) -> List[SpatialRelationship]:
        """Analyze spatial relationships between elements."""
        relationships = []
        
        # Group elements by spatial location
        spatial_groups = self._group_by_spatial_location(elements)
        
        # Analyze relationships within each group
        for group_elements in spatial_groups.values():
            if len(group_elements) < 2:
                continue
            
            group_relationships = self._analyze_group_relationships(group_elements)
            relationships.extend(group_relationships)
        
        return relationships
    
    def _group_by_spatial_location(self, elements: List[ElementInfo]) -> Dict[str, List[ElementInfo]]:
        """Group elements by spatial location (building storey, space, etc.)."""
        groups = defaultdict(list)
        
        for element in elements:
            # Create group key based on spatial properties
            key_parts = []
            
            if element.spatial.building:
                key_parts.append(f"building:{element.spatial.building}")
            if element.spatial.building_storey:
                key_parts.append(f"storey:{element.spatial.building_storey}")
            if element.spatial.space:
                key_parts.append(f"space:{element.spatial.space}")
            
            key = "|".join(key_parts) if key_parts else "unassigned"
            groups[key].append(element)
        
        return groups
    
    def _analyze_group_relationships(self, elements: List[ElementInfo]) -> List[SpatialRelationship]:
        """Analyze spatial relationships within a group of elements."""
        relationships = []
        
        for i, elem1 in enumerate(elements):
            for elem2 in elements[i+1:]:
                relationship = self._determine_spatial_relationship(elem1, elem2)
                if relationship:
                    relationships.append(relationship)
        
        return relationships
    
    def _determine_spatial_relationship(self, elem1: ElementInfo, elem2: ElementInfo) -> Optional[SpatialRelationship]:
        """Determine spatial relationship between two elements."""
        try:
            if not elem1.geometry.center_point or not elem2.geometry.center_point:
                return None
            
            center1 = np.array(elem1.geometry.center_point)
            center2 = np.array(elem2.geometry.center_point)
            distance = np.linalg.norm(center1 - center2)
            
            # Determine relationship type based on element types and proximity
            if distance < self.ADJACENCY_TOLERANCE:
                relationship_type = "adjacent"
                confidence = 0.9
            elif distance < 1.0:  # Within 1 unit
                relationship_type = "nearby"
                confidence = 0.7
            else:
                return None  # Too far apart
            
            # Check for containment relationships
            if self._is_contained_relationship(elem1, elem2):
                relationship_type = "contains"
                confidence = 0.95
            elif self._is_contained_relationship(elem2, elem1):
                relationship_type = "contained_in"
                confidence = 0.95
            
            # Check for vertical relationships
            elif abs(center1[2] - center2[2]) > abs(center1[0] - center2[0]) + abs(center1[1] - center2[1]):
                if center1[2] > center2[2]:
                    relationship_type = "above"
                else:
                    relationship_type = "below"
                confidence = 0.8
            
            return SpatialRelationship(
                element1_guid=elem1.guid,
                element2_guid=elem2.guid,
                relationship_type=relationship_type,
                confidence=confidence,
                distance=distance
            )
            
        except Exception as e:
            logger.error(f"Error determining spatial relationship: {str(e)}")
            return None
    
    def _is_contained_relationship(self, container: ElementInfo, contained: ElementInfo) -> bool:
        """Check if one element contains another."""
        # Simplified containment check based on bounding boxes
        if not container.geometry.bounding_box or not contained.geometry.bounding_box:
            return False
        
        try:
            container_min = np.array(container.geometry.bounding_box['min'])
            container_max = np.array(container.geometry.bounding_box['max'])
            contained_min = np.array(contained.geometry.bounding_box['min'])
            contained_max = np.array(contained.geometry.bounding_box['max'])
            
            # Check if contained element is within container bounds
            return (np.all(contained_min >= container_min - self.ADJACENCY_TOLERANCE) and
                    np.all(contained_max <= container_max + self.ADJACENCY_TOLERANCE))
            
        except Exception:
            return False
    
    def _calculate_quality_metrics(self, elements: List[ElementInfo], result: GeometricAnalysisResult) -> Dict[str, float]:
        """Calculate geometric quality metrics."""
        metrics = {}
        
        try:
            # Basic metrics
            metrics['geometry_coverage'] = len([e for e in elements if e.geometry.center_point]) / len(elements) if elements else 0.0
            metrics['material_coverage'] = len([e for e in elements if e.material or e.materials]) / len(elements) if elements else 0.0
            
            # Issue metrics
            total_issues = len(result.validation_issues)
            metrics['error_rate'] = len([i for i in result.validation_issues if i.severity == 'error']) / len(elements) if elements else 0.0
            metrics['warning_rate'] = len([i for i in result.validation_issues if i.severity == 'warning']) / len(elements) if elements else 0.0
            
            # Clash metrics
            metrics['clash_rate'] = len(result.clashes) / len(elements) if elements else 0.0
            metrics['critical_clash_rate'] = len([c for c in result.clashes if c.severity == 'error']) / len(elements) if elements else 0.0
            
            # Spatial relationship metrics
            expected_relationships = len(elements) * (len(elements) - 1) / 2  # Maximum possible relationships
            metrics['spatial_relationship_density'] = len(result.spatial_relationships) / expected_relationships if expected_relationships > 0 else 0.0
            
            # Geometric complexity metrics
            elements_with_bbox = [e for e in elements if e.geometry.bounding_box]
            if elements_with_bbox:
                volumes = [e.geometry.volume for e in elements_with_bbox if e.geometry.volume and e.geometry.volume > 0]
                if volumes:
                    metrics['volume_variation'] = float(np.std(volumes) / np.mean(volumes)) if np.mean(volumes) > 0 else 0.0
                    metrics['avg_volume'] = float(np.mean(volumes))
                    metrics['total_volume'] = float(np.sum(volumes))
            
            # Overall quality score (0-100)
            quality_components = [
                (1.0 - metrics['error_rate']) * 30,      # No errors: 30 points
                (1.0 - metrics['warning_rate']) * 20,    # No warnings: 20 points
                metrics['geometry_coverage'] * 25,        # Full geometry coverage: 25 points
                metrics['material_coverage'] * 15,        # Full material coverage: 15 points
                (1.0 - min(metrics['clash_rate'], 1.0)) * 10  # No clashes: 10 points
            ]
            metrics['overall_quality_score'] = sum(quality_components)
            
        except Exception as e:
            logger.error(f"Error calculating quality metrics: {str(e)}")
            metrics['calculation_error'] = 1.0
        
        return metrics
    
    def _generate_statistics(self, elements: List[ElementInfo], result: GeometricAnalysisResult) -> Dict[str, Any]:
        """Generate analysis statistics."""
        stats = {}
        
        try:
            # Element type distribution
            type_counts = defaultdict(int)
            for element in elements:
                type_counts[element.element_type] += 1
            stats['element_type_distribution'] = dict(type_counts)
            
            # Issue distribution
            issue_type_counts = defaultdict(int)
            severity_counts = defaultdict(int)
            for issue in result.validation_issues:
                issue_type_counts[issue.issue_type] += 1
                severity_counts[issue.severity] += 1
            stats['issue_type_distribution'] = dict(issue_type_counts)
            stats['issue_severity_distribution'] = dict(severity_counts)
            
            # Clash distribution
            clash_type_counts = defaultdict(int)
            clash_severity_counts = defaultdict(int)
            for clash in result.clashes:
                clash_type_counts[clash.clash_type] += 1
                clash_severity_counts[clash.severity] += 1
            stats['clash_type_distribution'] = dict(clash_type_counts)
            stats['clash_severity_distribution'] = dict(clash_severity_counts)
            
            # Spatial relationship distribution
            relationship_type_counts = defaultdict(int)
            for relationship in result.spatial_relationships:
                relationship_type_counts[relationship.relationship_type] += 1
            stats['relationship_type_distribution'] = dict(relationship_type_counts)
            
            # Geometric statistics
            elements_with_geom = [e for e in elements if e.geometry.center_point]
            if elements_with_geom:
                volumes = [e.geometry.volume for e in elements_with_geom if e.geometry.volume and e.geometry.volume > 0]
                areas = [e.geometry.area for e in elements_with_geom if e.geometry.area and e.geometry.area > 0]
                
                if volumes:
                    stats['volume_statistics'] = {
                        'count': len(volumes),
                        'total': float(np.sum(volumes)),
                        'mean': float(np.mean(volumes)),
                        'median': float(np.median(volumes)),
                        'std': float(np.std(volumes)),
                        'min': float(np.min(volumes)),
                        'max': float(np.max(volumes))
                    }
                
                if areas:
                    stats['area_statistics'] = {
                        'count': len(areas),
                        'total': float(np.sum(areas)),
                        'mean': float(np.mean(areas)),
                        'median': float(np.median(areas)),
                        'std': float(np.std(areas)),
                        'min': float(np.min(areas)),
                        'max': float(np.max(areas))
                    }
            
        except Exception as e:
            logger.error(f"Error generating statistics: {str(e)}")
            stats['calculation_error'] = str(e)
        
        return stats