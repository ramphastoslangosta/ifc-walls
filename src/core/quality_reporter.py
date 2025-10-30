"""
Quality metrics and reporting system for IFC analysis.

This module provides comprehensive quality assessment, metrics calculation,
automated reporting, and dashboard data generation.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
from pathlib import Path
import json
from collections import defaultdict
import numpy as np
from jinja2 import Template, Environment, FileSystemLoader
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from io import BytesIO
import base64

from .enhanced_ifc_extractor import ElementInfo
from .geometric_analyzer import GeometricAnalysisResult, GeometricValidationIssue, ClashResult
from .comparison_engine import ComparisonResult
from .trend_analyzer import TrendAnalysisResult, ProjectData

logger = logging.getLogger(__name__)

# Set matplotlib backend for headless environments
plt.switch_backend('Agg')
sns.set_style("whitegrid")


@dataclass
class QualityMetric:
    """Represents a quality metric with scoring."""
    name: str
    description: str
    value: float
    max_value: float
    weight: float = 1.0
    category: str = "general"
    
    @property
    def score(self) -> float:
        """Calculate normalized score (0-100)."""
        if self.max_value == 0:
            return 0.0
        return min(100.0, (self.value / self.max_value) * 100.0)
    
    @property
    def weighted_score(self) -> float:
        """Calculate weighted score."""
        return self.score * self.weight


@dataclass
class QualityAssessment:
    """Complete quality assessment for a project."""
    project_id: str
    project_name: str
    assessment_date: datetime
    
    # Individual metrics
    metrics: List[QualityMetric] = field(default_factory=list)
    
    # Category scores
    category_scores: Dict[str, float] = field(default_factory=dict)
    
    # Overall scores
    overall_score: float = 0.0
    weighted_score: float = 0.0
    
    # Quality grade
    grade: str = "Unknown"
    
    # Issues and recommendations
    critical_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    
    # Supporting data
    element_quality: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    geometric_quality: Optional[GeometricAnalysisResult] = None
    comparison_quality: Optional[ComparisonResult] = None


@dataclass
class QualityReport:
    """Comprehensive quality report."""
    report_id: str
    report_title: str
    generation_date: datetime
    
    # Assessments
    assessments: List[QualityAssessment] = field(default_factory=list)
    
    # Summary statistics
    summary_stats: Dict[str, Any] = field(default_factory=dict)
    
    # Trend analysis
    trend_analysis: Optional[TrendAnalysisResult] = None
    
    # Report metadata
    report_type: str = "standard"  # standard, comparative, trend
    include_charts: bool = True
    include_details: bool = True
    
    # Generated content
    html_content: Optional[str] = None
    charts: Dict[str, str] = field(default_factory=dict)  # chart_name -> base64_image


class QualityReporter:
    """Quality reporter for comprehensive assessment and reporting."""
    
    # Quality scoring weights and thresholds
    QUALITY_WEIGHTS = {
        'completeness': 0.25,      # Data completeness
        'accuracy': 0.30,          # Geometric and data accuracy
        'consistency': 0.20,       # Internal consistency
        'compliance': 0.15,        # Standard compliance
        'performance': 0.10        # Performance metrics
    }
    
    GRADE_THRESHOLDS = {
        'A': 90.0,   # Excellent
        'B': 80.0,   # Good
        'C': 70.0,   # Acceptable
        'D': 60.0,   # Poor
        'F': 0.0     # Failing
    }
    
    def __init__(self, template_dir: Optional[Path] = None):
        """Initialize quality reporter."""
        self.template_dir = template_dir or Path(__file__).parent / "templates"
        self.jinja_env = None
        
        # Initialize Jinja2 environment if templates exist
        if self.template_dir.exists():
            self.jinja_env = Environment(loader=FileSystemLoader(str(self.template_dir)))
    
    def assess_project_quality(self, 
                             project_data: ProjectData,
                             geometric_analysis: Optional[GeometricAnalysisResult] = None,
                             comparison_result: Optional[ComparisonResult] = None) -> QualityAssessment:
        """Perform comprehensive quality assessment for a project."""
        logger.info(f"Assessing quality for project {project_data.project_id}")
        
        assessment = QualityAssessment(
            project_id=project_data.project_id,
            project_name=project_data.project_name,
            assessment_date=datetime.now(),
            geometric_quality=geometric_analysis,
            comparison_quality=comparison_result
        )
        
        # Calculate quality metrics
        self._calculate_completeness_metrics(assessment, project_data)
        self._calculate_accuracy_metrics(assessment, project_data, geometric_analysis)
        self._calculate_consistency_metrics(assessment, project_data)
        self._calculate_compliance_metrics(assessment, project_data)
        self._calculate_performance_metrics(assessment, project_data, geometric_analysis)
        
        # Calculate category scores
        self._calculate_category_scores(assessment)
        
        # Calculate overall scores
        self._calculate_overall_scores(assessment)
        
        # Determine grade
        assessment.grade = self._determine_grade(assessment.overall_score)
        
        # Generate issues and recommendations
        self._identify_critical_issues(assessment, geometric_analysis)
        self._generate_quality_recommendations(assessment)
        
        logger.info(f"Quality assessment completed: {assessment.grade} grade, {assessment.overall_score:.1f} score")
        return assessment
    
    def _calculate_completeness_metrics(self, assessment: QualityAssessment, project_data: ProjectData):
        """Calculate data completeness metrics."""
        metrics = []
        
        # Element completeness
        total_elements = sum(project_data.element_counts.values())
        elements_with_names = 0
        elements_with_materials = 0
        elements_with_geometry = 0
        
        for element_type, element_list in project_data.elements.items():
            for element in element_list:
                if element.name:
                    elements_with_names += 1
                if element.material or element.materials:
                    elements_with_materials += 1
                if element.geometry.center_point:
                    elements_with_geometry += 1
        
        if total_elements > 0:
            metrics.extend([
                QualityMetric(
                    name="element_naming",
                    description="Percentage of elements with names",
                    value=elements_with_names,
                    max_value=total_elements,
                    weight=1.0,
                    category="completeness"
                ),
                QualityMetric(
                    name="material_assignment",
                    description="Percentage of elements with materials",
                    value=elements_with_materials,
                    max_value=total_elements,
                    weight=1.2,
                    category="completeness"
                ),
                QualityMetric(
                    name="geometric_representation",
                    description="Percentage of elements with geometry",
                    value=elements_with_geometry,
                    max_value=total_elements,
                    weight=1.5,
                    category="completeness"
                )
            ])
        
        # Property completeness
        property_counts = []
        for element_type, element_list in project_data.elements.items():
            for element in element_list:
                property_counts.append(len(element.properties))
        
        if property_counts:
            avg_properties = np.mean(property_counts)
            expected_properties = 10  # Reasonable expectation
            
            metrics.append(QualityMetric(
                name="property_richness",
                description="Average properties per element",
                value=avg_properties,
                max_value=expected_properties,
                weight=0.8,
                category="completeness"
            ))
        
        # Spatial structure completeness
        spatial_assignments = 0
        for element_type, element_list in project_data.elements.items():
            for element in element_list:
                if (element.spatial.building_storey or 
                    element.spatial.space or 
                    element.spatial.building):
                    spatial_assignments += 1
        
        if total_elements > 0:
            metrics.append(QualityMetric(
                name="spatial_assignment",
                description="Percentage of elements assigned to spatial structure",
                value=spatial_assignments,
                max_value=total_elements,
                weight=1.0,
                category="completeness"
            ))
        
        assessment.metrics.extend(metrics)
    
    def _calculate_accuracy_metrics(self, assessment: QualityAssessment, 
                                  project_data: ProjectData,
                                  geometric_analysis: Optional[GeometricAnalysisResult]):
        """Calculate accuracy-related metrics."""
        metrics = []
        
        if geometric_analysis:
            total_elements = geometric_analysis.analyzed_elements
            
            if total_elements > 0:
                # Geometric accuracy
                valid_geometries = total_elements - len([
                    issue for issue in geometric_analysis.validation_issues 
                    if issue.severity == 'error'
                ])
                
                metrics.append(QualityMetric(
                    name="geometric_accuracy",
                    description="Percentage of elements with valid geometry",
                    value=valid_geometries,
                    max_value=total_elements,
                    weight=1.5,
                    category="accuracy"
                ))
                
                # Dimensional consistency
                dimension_issues = len([
                    issue for issue in geometric_analysis.validation_issues 
                    if issue.issue_type in ['negative_dimension', 'zero_dimension', 'extreme_aspect_ratio']
                ])
                
                valid_dimensions = total_elements - dimension_issues
                metrics.append(QualityMetric(
                    name="dimensional_consistency",
                    description="Percentage of elements with consistent dimensions",
                    value=valid_dimensions,
                    max_value=total_elements,
                    weight=1.2,
                    category="accuracy"
                ))
        
        # Type consistency
        type_consistency_score = self._calculate_type_consistency(project_data)
        metrics.append(QualityMetric(
            name="type_consistency",
            description="Consistency of element types and properties",
            value=type_consistency_score,
            max_value=100.0,
            weight=1.0,
            category="accuracy"
        ))
        
        assessment.metrics.extend(metrics)
    
    def _calculate_consistency_metrics(self, assessment: QualityAssessment, project_data: ProjectData):
        """Calculate internal consistency metrics."""
        metrics = []
        
        # Naming consistency
        naming_score = self._calculate_naming_consistency(project_data)
        metrics.append(QualityMetric(
            name="naming_consistency",
            description="Consistency of element naming patterns",
            value=naming_score,
            max_value=100.0,
            weight=1.0,
            category="consistency"
        ))
        
        # Material consistency
        material_score = self._calculate_material_consistency(project_data)
        metrics.append(QualityMetric(
            name="material_consistency",
            description="Consistency of material assignments",
            value=material_score,
            max_value=100.0,
            weight=1.2,
            category="consistency"
        ))
        
        # Property consistency
        property_score = self._calculate_property_consistency(project_data)
        metrics.append(QualityMetric(
            name="property_consistency",
            description="Consistency of property sets",
            value=property_score,
            max_value=100.0,
            weight=0.8,
            category="consistency"
        ))
        
        assessment.metrics.extend(metrics)
    
    def _calculate_compliance_metrics(self, assessment: QualityAssessment, project_data: ProjectData):
        """Calculate compliance with standards metrics."""
        metrics = []
        
        # IFC schema compliance
        schema_score = self._calculate_schema_compliance(project_data)
        metrics.append(QualityMetric(
            name="schema_compliance",
            description="Compliance with IFC schema requirements",
            value=schema_score,
            max_value=100.0,
            weight=1.5,
            category="compliance"
        ))
        
        # Classification compliance
        classification_score = self._calculate_classification_compliance(project_data)
        metrics.append(QualityMetric(
            name="classification_compliance",
            description="Presence of element classifications",
            value=classification_score,
            max_value=100.0,
            weight=1.0,
            category="compliance"
        ))
        
        assessment.metrics.extend(metrics)
    
    def _calculate_performance_metrics(self, assessment: QualityAssessment,
                                     project_data: ProjectData,
                                     geometric_analysis: Optional[GeometricAnalysisResult]):
        """Calculate performance-related metrics."""
        metrics = []
        
        # Model complexity
        total_elements = sum(project_data.element_counts.values())
        if total_elements > 0:
            # Reasonable complexity score based on element count and diversity
            element_diversity = len(project_data.element_counts)
            complexity_score = min(100.0, (element_diversity / max(total_elements / 100, 1)) * 100)
            
            metrics.append(QualityMetric(
                name="model_complexity",
                description="Appropriate model complexity and detail level",
                value=complexity_score,
                max_value=100.0,
                weight=1.0,
                category="performance"
            ))
        
        # Clash performance
        if geometric_analysis and geometric_analysis.analyzed_elements > 0:
            clash_rate = len(geometric_analysis.clashes) / geometric_analysis.analyzed_elements
            clash_score = max(0.0, 100.0 - (clash_rate * 1000))  # Penalize high clash rates
            
            metrics.append(QualityMetric(
                name="clash_performance",
                description="Low rate of geometric clashes",
                value=clash_score,
                max_value=100.0,
                weight=1.3,
                category="performance"
            ))
        
        assessment.metrics.extend(metrics)
    
    def _calculate_type_consistency(self, project_data: ProjectData) -> float:
        """Calculate type consistency score."""
        try:
            consistency_scores = []
            
            for element_type, element_list in project_data.elements.items():
                if len(element_list) < 2:
                    continue
                
                # Check consistency within element type
                type_names = [elem.type_name for elem in element_list if elem.type_name]
                if type_names:
                    # More type variety is generally good, but extreme variety might indicate inconsistency
                    unique_types = len(set(type_names))
                    type_ratio = unique_types / len(element_list)
                    # Optimal ratio is around 0.1-0.3 (some variety but not too much)
                    if type_ratio <= 0.3:
                        consistency_scores.append(100.0 - (type_ratio * 100))
                    else:
                        consistency_scores.append(70.0)  # Penalty for too much variety
            
            return np.mean(consistency_scores) if consistency_scores else 75.0
            
        except Exception as e:
            logger.error(f"Error calculating type consistency: {str(e)}")
            return 75.0
    
    def _calculate_naming_consistency(self, project_data: ProjectData) -> float:
        """Calculate naming consistency score."""
        try:
            named_elements = 0
            consistent_names = 0
            
            for element_type, element_list in project_data.elements.items():
                type_names = [elem.name for elem in element_list if elem.name]
                named_elements += len(type_names)
                
                if type_names:
                    # Check for consistent naming patterns (e.g., prefixes, numbering)
                    # Simple heuristic: check if names have similar length and patterns
                    avg_length = np.mean([len(name) for name in type_names])
                    length_consistency = 1.0 - (np.std([len(name) for name in type_names]) / max(avg_length, 1))
                    consistent_names += len(type_names) * length_consistency
            
            if named_elements == 0:
                return 0.0
            
            return (consistent_names / named_elements) * 100.0
            
        except Exception as e:
            logger.error(f"Error calculating naming consistency: {str(e)}")
            return 50.0
    
    def _calculate_material_consistency(self, project_data: ProjectData) -> float:
        """Calculate material consistency score."""
        try:
            element_material_pairs = []
            
            for element_type, element_list in project_data.elements.items():
                materials = [elem.material for elem in element_list if elem.material]
                if materials:
                    unique_materials = len(set(materials))
                    total_elements = len(materials)
                    # Good consistency means fewer materials per element type
                    consistency = 1.0 - min(1.0, (unique_materials - 1) / max(total_elements, 1))
                    element_material_pairs.append(consistency)
            
            return np.mean(element_material_pairs) * 100.0 if element_material_pairs else 50.0
            
        except Exception as e:
            logger.error(f"Error calculating material consistency: {str(e)}")
            return 50.0
    
    def _calculate_property_consistency(self, project_data: ProjectData) -> float:
        """Calculate property consistency score."""
        try:
            consistency_scores = []
            
            for element_type, element_list in project_data.elements.items():
                if len(element_list) < 2:
                    continue
                
                # Get all property keys for this element type
                all_properties = set()
                property_counts = []
                
                for element in element_list:
                    props = element.properties or {}
                    all_properties.update(props.keys())
                    property_counts.append(len(props))
                
                if all_properties:
                    # Check how many elements have each property
                    property_coverage = []
                    for prop_key in all_properties:
                        coverage = sum(1 for elem in element_list if prop_key in (elem.properties or {}))
                        property_coverage.append(coverage / len(element_list))
                    
                    # Good consistency means most elements have most properties
                    avg_coverage = np.mean(property_coverage)
                    consistency_scores.append(avg_coverage * 100.0)
            
            return np.mean(consistency_scores) if consistency_scores else 60.0
            
        except Exception as e:
            logger.error(f"Error calculating property consistency: {str(e)}")
            return 60.0
    
    def _calculate_schema_compliance(self, project_data: ProjectData) -> float:
        """Calculate IFC schema compliance score."""
        try:
            # Basic compliance checks
            compliance_score = 100.0
            total_elements = sum(project_data.element_counts.values())
            
            if total_elements == 0:
                return 0.0
            
            # Check for required spatial structure
            has_building = any(
                element.spatial.building for element_list in project_data.elements.values()
                for element in element_list
            )
            has_storeys = any(
                element.spatial.building_storey for element_list in project_data.elements.values()
                for element in element_list
            )
            
            if not has_building:
                compliance_score -= 20.0
            if not has_storeys:
                compliance_score -= 15.0
            
            # Check for proper element relationships
            unassigned_elements = 0
            for element_list in project_data.elements.values():
                for element in element_list:
                    if not (element.spatial.building or element.spatial.building_storey or element.spatial.space):
                        unassigned_elements += 1
            
            if unassigned_elements > 0:
                penalty = (unassigned_elements / total_elements) * 30.0
                compliance_score -= penalty
            
            return max(0.0, compliance_score)
            
        except Exception as e:
            logger.error(f"Error calculating schema compliance: {str(e)}")
            return 70.0
    
    def _calculate_classification_compliance(self, project_data: ProjectData) -> float:
        """Calculate classification compliance score."""
        try:
            classified_elements = 0
            total_elements = 0
            
            for element_list in project_data.elements.values():
                for element in element_list:
                    total_elements += 1
                    if element.classification:
                        classified_elements += 1
            
            if total_elements == 0:
                return 0.0
            
            return (classified_elements / total_elements) * 100.0
            
        except Exception as e:
            logger.error(f"Error calculating classification compliance: {str(e)}")
            return 30.0  # Low default since classification is often missing
    
    def _calculate_category_scores(self, assessment: QualityAssessment):
        """Calculate scores for each quality category."""
        category_metrics = defaultdict(list)
        
        for metric in assessment.metrics:
            category_metrics[metric.category].append(metric)
        
        for category, metrics in category_metrics.items():
            if metrics:
                total_weighted_score = sum(m.weighted_score for m in metrics)
                total_weight = sum(m.weight for m in metrics)
                
                category_score = total_weighted_score / total_weight if total_weight > 0 else 0.0
                assessment.category_scores[category] = category_score
    
    def _calculate_overall_scores(self, assessment: QualityAssessment):
        """Calculate overall quality scores."""
        # Simple average of category scores
        if assessment.category_scores:
            assessment.overall_score = np.mean(list(assessment.category_scores.values()))
        else:
            assessment.overall_score = 0.0
        
        # Weighted score using predefined weights
        weighted_total = 0.0
        weight_sum = 0.0
        
        for category, score in assessment.category_scores.items():
            weight = self.QUALITY_WEIGHTS.get(category, 0.1)
            weighted_total += score * weight
            weight_sum += weight
        
        if weight_sum > 0:
            assessment.weighted_score = weighted_total / weight_sum
        else:
            assessment.weighted_score = assessment.overall_score
    
    def _determine_grade(self, score: float) -> str:
        """Determine quality grade based on score."""
        for grade, threshold in self.GRADE_THRESHOLDS.items():
            if score >= threshold:
                return grade
        return 'F'
    
    def _identify_critical_issues(self, assessment: QualityAssessment,
                                 geometric_analysis: Optional[GeometricAnalysisResult]):
        """Identify critical issues from analysis results."""
        critical_issues = []
        warnings = []
        
        # Check for critical geometric issues
        if geometric_analysis:
            error_issues = [issue for issue in geometric_analysis.validation_issues if issue.severity == 'error']
            critical_clashes = [clash for clash in geometric_analysis.clashes if clash.severity == 'error']
            
            if error_issues:
                critical_issues.append(f"{len(error_issues)} critical geometric errors detected")
            
            if critical_clashes:
                critical_issues.append(f"{len(critical_clashes)} critical element clashes found")
            
            # Warning-level issues
            warning_issues = [issue for issue in geometric_analysis.validation_issues if issue.severity == 'warning']
            if warning_issues:
                warnings.append(f"{len(warning_issues)} geometric warnings require attention")
        
        # Check for low category scores
        for category, score in assessment.category_scores.items():
            if score < 50.0:
                critical_issues.append(f"Low {category} score ({score:.1f}%) requires immediate attention")
            elif score < 70.0:
                warnings.append(f"{category.title()} score ({score:.1f}%) could be improved")
        
        assessment.critical_issues = critical_issues
        assessment.warnings = warnings
    
    def _generate_quality_recommendations(self, assessment: QualityAssessment):
        """Generate quality improvement recommendations."""
        recommendations = []
        
        # Category-specific recommendations
        for category, score in assessment.category_scores.items():
            if score < 60.0:
                if category == "completeness":
                    recommendations.append("🔍 Improve data completeness: add missing element names, materials, and properties")
                elif category == "accuracy":
                    recommendations.append("🎯 Address accuracy issues: fix geometric errors and validate element properties")
                elif category == "consistency":
                    recommendations.append("🔄 Enhance consistency: standardize naming conventions and property sets")
                elif category == "compliance":
                    recommendations.append("📋 Improve compliance: ensure proper IFC schema usage and element classification")
                elif category == "performance":
                    recommendations.append("⚡ Optimize performance: resolve clashes and review model complexity")
        
        # Overall score recommendations
        if assessment.overall_score < 60.0:
            recommendations.append("🚨 Overall quality is below acceptable standards - comprehensive review required")
        elif assessment.overall_score < 80.0:
            recommendations.append("📈 Quality is acceptable but has room for improvement - focus on lowest-scoring areas")
        else:
            recommendations.append("✅ Quality is good - maintain current standards and monitor for regressions")
        
        assessment.recommendations = recommendations
    
    def generate_quality_report(self, assessments: List[QualityAssessment],
                              trend_analysis: Optional[TrendAnalysisResult] = None,
                              report_type: str = "standard") -> QualityReport:
        """Generate comprehensive quality report."""
        logger.info(f"Generating quality report for {len(assessments)} assessments")
        
        report = QualityReport(
            report_id=f"QR_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            report_title=f"Quality Assessment Report - {datetime.now().strftime('%Y-%m-%d')}",
            generation_date=datetime.now(),
            assessments=assessments,
            trend_analysis=trend_analysis,
            report_type=report_type
        )
        
        # Calculate summary statistics
        self._calculate_summary_statistics(report)
        
        # Generate charts
        if report.include_charts:
            self._generate_quality_charts(report)
        
        # Generate HTML content
        if self.jinja_env:
            self._generate_html_report(report)
        
        logger.info(f"Quality report generated: {report.report_id}")
        return report
    
    def _calculate_summary_statistics(self, report: QualityReport):
        """Calculate summary statistics for the report."""
        if not report.assessments:
            return
        
        assessments = report.assessments
        
        # Overall statistics
        overall_scores = [a.overall_score for a in assessments]
        weighted_scores = [a.weighted_score for a in assessments]
        
        report.summary_stats['overall'] = {
            'count': len(assessments),
            'mean_score': float(np.mean(overall_scores)),
            'median_score': float(np.median(overall_scores)),
            'std_score': float(np.std(overall_scores)),
            'min_score': float(np.min(overall_scores)),
            'max_score': float(np.max(overall_scores)),
            'weighted_mean': float(np.mean(weighted_scores))
        }
        
        # Grade distribution
        grades = [a.grade for a in assessments]
        grade_counts = {grade: grades.count(grade) for grade in set(grades)}
        report.summary_stats['grade_distribution'] = grade_counts
        
        # Category statistics
        category_stats = {}
        all_categories = set()
        for assessment in assessments:
            all_categories.update(assessment.category_scores.keys())
        
        for category in all_categories:
            category_scores = [
                a.category_scores.get(category, 0.0) for a in assessments
                if category in a.category_scores
            ]
            
            if category_scores:
                category_stats[category] = {
                    'mean': float(np.mean(category_scores)),
                    'median': float(np.median(category_scores)),
                    'std': float(np.std(category_scores)),
                    'min': float(np.min(category_scores)),
                    'max': float(np.max(category_scores))
                }
        
        report.summary_stats['categories'] = category_stats
        
        # Issue statistics
        total_critical = sum(len(a.critical_issues) for a in assessments)
        total_warnings = sum(len(a.warnings) for a in assessments)
        
        report.summary_stats['issues'] = {
            'total_critical': total_critical,
            'total_warnings': total_warnings,
            'avg_critical_per_project': total_critical / len(assessments),
            'avg_warnings_per_project': total_warnings / len(assessments)
        }
    
    def _generate_quality_charts(self, report: QualityReport):
        """Generate quality visualization charts."""
        try:
            # Overall score distribution chart
            self._create_score_distribution_chart(report)
            
            # Category radar chart
            self._create_category_radar_chart(report)
            
            # Grade distribution pie chart
            self._create_grade_distribution_chart(report)
            
            # Trend chart if trend analysis available
            if report.trend_analysis:
                self._create_trend_chart(report)
                
        except Exception as e:
            logger.error(f"Error generating quality charts: {str(e)}")
    
    def _create_score_distribution_chart(self, report: QualityReport):
        """Create overall score distribution chart."""
        try:
            scores = [a.overall_score for a in report.assessments]
            
            plt.figure(figsize=(10, 6))
            plt.hist(scores, bins=10, alpha=0.7, color='skyblue', edgecolor='navy')
            plt.axvline(np.mean(scores), color='red', linestyle='--', label=f'Mean: {np.mean(scores):.1f}')
            plt.xlabel('Overall Quality Score')
            plt.ylabel('Number of Projects')
            plt.title('Quality Score Distribution')
            plt.legend()
            plt.grid(True, alpha=0.3)
            
            # Save as base64
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            report.charts['score_distribution'] = image_base64
            plt.close()
            
        except Exception as e:
            logger.error(f"Error creating score distribution chart: {str(e)}")
    
    def _create_category_radar_chart(self, report: QualityReport):
        """Create category performance radar chart."""
        try:
            if not report.summary_stats.get('categories'):
                return
            
            categories = list(report.summary_stats['categories'].keys())
            means = [report.summary_stats['categories'][cat]['mean'] for cat in categories]
            
            # Create radar chart
            angles = np.linspace(0, 2 * np.pi, len(categories), endpoint=False)
            means += [means[0]]  # Complete the circle
            angles = np.concatenate((angles, [angles[0]]))
            
            fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(projection='polar'))
            ax.plot(angles, means, 'o-', linewidth=2, color='blue')
            ax.fill(angles, means, alpha=0.25, color='blue')
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels([cat.title() for cat in categories])
            ax.set_ylim(0, 100)
            ax.set_yticks([20, 40, 60, 80, 100])
            ax.set_title('Quality Categories Performance', y=1.08)
            ax.grid(True)
            
            # Save as base64
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            report.charts['category_radar'] = image_base64
            plt.close()
            
        except Exception as e:
            logger.error(f"Error creating radar chart: {str(e)}")
    
    def _create_grade_distribution_chart(self, report: QualityReport):
        """Create grade distribution pie chart."""
        try:
            grade_dist = report.summary_stats.get('grade_distribution', {})
            if not grade_dist:
                return
            
            labels = list(grade_dist.keys())
            sizes = list(grade_dist.values())
            colors = ['#2E8B57', '#4682B4', '#DAA520', '#FF6347', '#DC143C'][:len(labels)]
            
            plt.figure(figsize=(8, 8))
            plt.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
            plt.title('Quality Grade Distribution')
            plt.axis('equal')
            
            # Save as base64
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            report.charts['grade_distribution'] = image_base64
            plt.close()
            
        except Exception as e:
            logger.error(f"Error creating grade distribution chart: {str(e)}")
    
    def _create_trend_chart(self, report: QualityReport):
        """Create quality trend chart."""
        try:
            if not report.trend_analysis or not report.trend_analysis.trends:
                return
            
            # Find quality-related trends
            quality_trends = [
                t for t in report.trend_analysis.trends 
                if 'quality' in t.description.lower()
            ][:3]  # Top 3 quality trends
            
            if not quality_trends:
                return
            
            plt.figure(figsize=(12, 6))
            
            for i, trend in enumerate(quality_trends):
                plt.subplot(1, len(quality_trends), i + 1)
                plt.plot(trend.x_values, trend.y_values, 'o-', linewidth=2)
                plt.title(trend.description[:30] + '...' if len(trend.description) > 30 else trend.description)
                plt.xlabel('Time')
                plt.ylabel('Value')
                plt.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Save as base64
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
            buffer.seek(0)
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            report.charts['quality_trends'] = image_base64
            plt.close()
            
        except Exception as e:
            logger.error(f"Error creating trend chart: {str(e)}")
    
    def _generate_html_report(self, report: QualityReport):
        """Generate HTML content for the report."""
        try:
            template_name = f"{report.report_type}_report.html"
            
            if self.jinja_env:
                try:
                    template = self.jinja_env.get_template(template_name)
                except:
                    # Fallback to basic template
                    template = self.jinja_env.get_template("basic_report.html")
                
                report.html_content = template.render(
                    report=report,
                    generation_date=report.generation_date.strftime("%Y-%m-%d %H:%M:%S"),
                    charts_available=len(report.charts) > 0
                )
            else:
                # Generate basic HTML without template
                report.html_content = self._generate_basic_html(report)
                
        except Exception as e:
            logger.error(f"Error generating HTML report: {str(e)}")
            report.html_content = f"<html><body><h1>Report Generation Error</h1><p>{str(e)}</p></body></html>"
    
    def _generate_basic_html(self, report: QualityReport) -> str:
        """Generate basic HTML report without templates."""
        html_parts = [
            f"<html><head><title>{report.report_title}</title></head><body>",
            f"<h1>{report.report_title}</h1>",
            f"<p>Generated: {report.generation_date.strftime('%Y-%m-%d %H:%M:%S')}</p>",
            f"<h2>Summary</h2>",
            f"<p>Total Projects: {len(report.assessments)}</p>"
        ]
        
        if report.summary_stats.get('overall'):
            stats = report.summary_stats['overall']
            html_parts.extend([
                f"<p>Average Quality Score: {stats['mean_score']:.1f}</p>",
                f"<p>Score Range: {stats['min_score']:.1f} - {stats['max_score']:.1f}</p>"
            ])
        
        # Add individual assessments
        html_parts.append("<h2>Project Assessments</h2>")
        for assessment in report.assessments:
            html_parts.extend([
                f"<h3>{assessment.project_name} (Grade: {assessment.grade})</h3>",
                f"<p>Overall Score: {assessment.overall_score:.1f}</p>",
                f"<p>Critical Issues: {len(assessment.critical_issues)}</p>"
            ])
        
        html_parts.append("</body></html>")
        return "\n".join(html_parts)
    
    def export_report(self, report: QualityReport, output_path: Path, format: str = "html"):
        """Export quality report to file."""
        try:
            if format.lower() == "html" and report.html_content:
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(report.html_content)
            elif format.lower() == "json":
                # Export as JSON (excluding HTML content and charts)
                report_dict = {
                    'report_id': report.report_id,
                    'report_title': report.report_title,
                    'generation_date': report.generation_date.isoformat(),
                    'report_type': report.report_type,
                    'summary_stats': report.summary_stats,
                    'assessments': [
                        {
                            'project_id': a.project_id,
                            'project_name': a.project_name,
                            'overall_score': a.overall_score,
                            'weighted_score': a.weighted_score,
                            'grade': a.grade,
                            'category_scores': a.category_scores,
                            'critical_issues': a.critical_issues,
                            'warnings': a.warnings,
                            'recommendations': a.recommendations
                        }
                        for a in report.assessments
                    ]
                }
                
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(report_dict, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Report exported to {output_path} in {format} format")
            
        except Exception as e:
            logger.error(f"Error exporting report: {str(e)}")
            raise