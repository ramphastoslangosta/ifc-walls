"""
Trend analysis system for IFC project insights and patterns.

This module provides comprehensive trend analysis across multiple projects,
including statistical analysis, pattern recognition, and predictive insights.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from scipy import stats
from scipy.stats import pearsonr, spearmanr
import warnings

from .enhanced_ifc_extractor import ElementInfo
from .geometric_analyzer import GeometricAnalysisResult
from .comparison_engine import ComparisonResult

logger = logging.getLogger(__name__)
warnings.filterwarnings('ignore', category=FutureWarning)


@dataclass
class ProjectData:
    """Data for a single project."""
    project_id: str
    project_name: str
    file_path: str
    analysis_date: datetime
    
    # Project metadata
    project_type: str = "unknown"  # residential, commercial, industrial, etc.
    project_size: str = "unknown"  # small, medium, large
    design_phase: str = "unknown"  # concept, detailed, construction
    
    # Element data
    elements: Dict[str, List[ElementInfo]] = field(default_factory=dict)
    geometric_analysis: Optional[GeometricAnalysisResult] = None
    
    # Metrics
    element_counts: Dict[str, int] = field(default_factory=dict)
    quality_metrics: Dict[str, float] = field(default_factory=dict)
    geometric_metrics: Dict[str, float] = field(default_factory=dict)
    spatial_metrics: Dict[str, float] = field(default_factory=dict)


@dataclass
class TrendPattern:
    """Represents a detected trend pattern."""
    pattern_type: str
    description: str
    confidence: float  # 0.0 to 1.0
    strength: float    # Effect size or correlation strength
    
    # Data points
    x_values: List[Any]
    y_values: List[float]
    
    # Statistical measures
    correlation: Optional[float] = None
    p_value: Optional[float] = None
    trend_direction: str = "stable"  # increasing, decreasing, stable
    
    # Affected projects
    project_ids: List[str] = field(default_factory=list)


@dataclass
class ClusterAnalysis:
    """Results of cluster analysis on projects."""
    cluster_method: str
    n_clusters: int
    cluster_labels: List[int]
    cluster_centers: Optional[np.ndarray] = None
    cluster_descriptions: Dict[int, str] = field(default_factory=dict)
    silhouette_score: Optional[float] = None


@dataclass
class TrendAnalysisResult:
    """Complete trend analysis results."""
    analysis_timestamp: datetime
    total_projects: int
    analyzed_projects: int
    
    # Trend patterns
    trends: List[TrendPattern] = field(default_factory=list)
    
    # Statistical insights
    correlations: Dict[str, Dict[str, float]] = field(default_factory=dict)
    outliers: List[str] = field(default_factory=list)  # Project IDs
    
    # Clustering results
    clusters: Optional[ClusterAnalysis] = None
    
    # Predictive insights
    predictions: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)
    
    # Summary statistics
    summary_stats: Dict[str, Dict[str, float]] = field(default_factory=dict)


class TrendAnalyzer:
    """Analyzer for trends and patterns across multiple IFC projects."""
    
    def __init__(self, 
                 min_projects: int = 3,
                 significance_level: float = 0.05,
                 enable_clustering: bool = True,
                 enable_predictions: bool = True):
        """Initialize trend analyzer."""
        self.min_projects = min_projects
        self.significance_level = significance_level
        self.enable_clustering = enable_clustering
        self.enable_predictions = enable_predictions
        
        self.projects = {}  # project_id -> ProjectData
        self.scaler = StandardScaler()
    
    def add_project(self, project_data: ProjectData):
        """Add project data for trend analysis."""
        self.projects[project_data.project_id] = project_data
        logger.info(f"Added project {project_data.project_id} to trend analysis")
    
    def add_projects(self, projects: List[ProjectData]):
        """Add multiple projects for analysis."""
        for project in projects:
            self.add_project(project)
    
    def analyze_trends(self) -> TrendAnalysisResult:
        """Perform comprehensive trend analysis."""
        logger.info(f"Starting trend analysis on {len(self.projects)} projects")
        
        if len(self.projects) < self.min_projects:
            logger.warning(f"Insufficient projects for trend analysis. Need at least {self.min_projects}, have {len(self.projects)}")
            return TrendAnalysisResult(
                analysis_timestamp=datetime.now(),
                total_projects=len(self.projects),
                analyzed_projects=0
            )
        
        # Prepare data
        df = self._prepare_dataframe()
        if df.empty:
            logger.warning("No data available for trend analysis")
            return TrendAnalysisResult(
                analysis_timestamp=datetime.now(),
                total_projects=len(self.projects),
                analyzed_projects=0
            )
        
        result = TrendAnalysisResult(
            analysis_timestamp=datetime.now(),
            total_projects=len(self.projects),
            analyzed_projects=len(df)
        )
        
        # Detect trends
        logger.info("Detecting trend patterns")
        result.trends = self._detect_trends(df)
        
        # Calculate correlations
        logger.info("Calculating correlations")
        result.correlations = self._calculate_correlations(df)
        
        # Identify outliers
        logger.info("Identifying outliers")
        result.outliers = self._identify_outliers(df)
        
        # Perform clustering
        if self.enable_clustering and len(df) >= 3:
            logger.info("Performing cluster analysis")
            result.clusters = self._perform_clustering(df)
        
        # Generate predictions
        if self.enable_predictions:
            logger.info("Generating predictions")
            result.predictions = self._generate_predictions(df)
        
        # Calculate summary statistics
        result.summary_stats = self._calculate_summary_stats(df)
        
        # Generate recommendations
        result.recommendations = self._generate_recommendations(result)
        
        logger.info(f"Trend analysis completed: {len(result.trends)} trends detected")
        return result
    
    def _prepare_dataframe(self) -> pd.DataFrame:
        """Prepare data for analysis in DataFrame format."""
        try:
            data_rows = []
            
            for project_id, project in self.projects.items():
                row = {
                    'project_id': project_id,
                    'project_name': project.project_name,
                    'project_type': project.project_type,
                    'project_size': project.project_size,
                    'design_phase': project.design_phase,
                    'analysis_date': project.analysis_date
                }
                
                # Element counts
                for element_type, count in project.element_counts.items():
                    row[f'count_{element_type}'] = count
                
                # Quality metrics
                for metric, value in project.quality_metrics.items():
                    row[f'quality_{metric}'] = value
                
                # Geometric metrics
                for metric, value in project.geometric_metrics.items():
                    row[f'geom_{metric}'] = value
                
                # Spatial metrics
                for metric, value in project.spatial_metrics.items():
                    row[f'spatial_{metric}'] = value
                
                # Calculate derived metrics
                total_elements = sum(project.element_counts.values())
                row['total_elements'] = total_elements
                
                if total_elements > 0:
                    # Element type ratios
                    for element_type, count in project.element_counts.items():
                        row[f'ratio_{element_type}'] = count / total_elements
                    
                    # Complexity metrics
                    unique_types = len([c for c in project.element_counts.values() if c > 0])
                    row['type_diversity'] = unique_types
                    row['avg_elements_per_type'] = total_elements / max(unique_types, 1)
                
                data_rows.append(row)
            
            df = pd.DataFrame(data_rows)
            
            # Convert categorical variables to numeric
            categorical_cols = ['project_type', 'project_size', 'design_phase']
            for col in categorical_cols:
                if col in df.columns:
                    df[f'{col}_encoded'] = pd.Categorical(df[col]).codes
            
            logger.info(f"Prepared dataframe with {len(df)} projects and {len(df.columns)} features")
            return df
            
        except Exception as e:
            logger.error(f"Error preparing dataframe: {str(e)}")
            return pd.DataFrame()
    
    def _detect_trends(self, df: pd.DataFrame) -> List[TrendPattern]:
        """Detect trend patterns in the data."""
        trends = []
        
        try:
            # Get numeric columns for trend analysis
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            
            # Remove identifier columns
            exclude_cols = ['project_id', 'analysis_date']
            numeric_cols = [col for col in numeric_cols if col not in exclude_cols]
            
            if 'analysis_date' not in df.columns:
                logger.warning("No analysis_date column found, skipping time-based trends")
                return trends
            
            # Convert dates for analysis
            df['days_since_start'] = (df['analysis_date'] - df['analysis_date'].min()).dt.days
            
            # Analyze trends over time
            for col in numeric_cols[:20]:  # Limit to top 20 metrics
                try:
                    # Skip if all values are the same
                    if df[col].nunique() <= 1:
                        continue
                    
                    x = df['days_since_start'].values
                    y = df[col].values
                    
                    # Remove NaN values
                    mask = ~(np.isnan(x) | np.isnan(y))
                    if mask.sum() < 3:  # Need at least 3 points
                        continue
                    
                    x_clean = x[mask]
                    y_clean = y[mask]
                    
                    # Calculate correlation
                    correlation, p_value = pearsonr(x_clean, y_clean)
                    
                    # Determine trend significance
                    if abs(correlation) >= 0.3 and p_value < self.significance_level:
                        # Perform linear regression
                        slope, intercept, r_value, p_val, std_err = stats.linregress(x_clean, y_clean)
                        
                        # Determine trend direction
                        if slope > 0:
                            direction = "increasing"
                            desc = f"{col} shows increasing trend over time"
                        elif slope < 0:
                            direction = "decreasing"
                            desc = f"{col} shows decreasing trend over time"
                        else:
                            direction = "stable"
                            desc = f"{col} remains relatively stable over time"
                        
                        trend = TrendPattern(
                            pattern_type="temporal",
                            description=desc,
                            confidence=1 - p_val,
                            strength=abs(correlation),
                            x_values=x_clean.tolist(),
                            y_values=y_clean.tolist(),
                            correlation=correlation,
                            p_value=p_val,
                            trend_direction=direction,
                            project_ids=df.iloc[mask]['project_id'].tolist()
                        )
                        
                        trends.append(trend)
                        
                except Exception as e:
                    logger.debug(f"Error analyzing trend for {col}: {str(e)}")
                    continue
            
            # Analyze categorical trends
            self._detect_categorical_trends(df, trends)
            
        except Exception as e:
            logger.error(f"Error detecting trends: {str(e)}")
        
        # Sort trends by significance
        trends.sort(key=lambda t: t.strength * t.confidence, reverse=True)
        return trends[:10]  # Return top 10 trends
    
    def _detect_categorical_trends(self, df: pd.DataFrame, trends: List[TrendPattern]):
        """Detect trends related to categorical variables."""
        try:
            categorical_cols = ['project_type', 'project_size', 'design_phase']
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            numeric_cols = [col for col in numeric_cols if not col.startswith('project_id')]
            
            for cat_col in categorical_cols:
                if cat_col not in df.columns:
                    continue
                
                unique_categories = df[cat_col].unique()
                if len(unique_categories) < 2:
                    continue
                
                for num_col in numeric_cols[:5]:  # Limit analysis
                    try:
                        # Group by category and calculate means
                        group_means = df.groupby(cat_col)[num_col].mean()
                        
                        if len(group_means) < 2:
                            continue
                        
                        # Perform ANOVA to test for differences
                        groups = [df[df[cat_col] == cat][num_col].dropna().values 
                                for cat in unique_categories]
                        groups = [g for g in groups if len(g) > 0]
                        
                        if len(groups) < 2:
                            continue
                        
                        f_stat, p_value = stats.f_oneway(*groups)
                        
                        if p_value < self.significance_level:
                            # Significant difference between categories
                            max_cat = group_means.idxmax()
                            min_cat = group_means.idxmin()
                            
                            desc = f"{num_col} varies significantly by {cat_col}. Highest in {max_cat}, lowest in {min_cat}"
                            
                            trend = TrendPattern(
                                pattern_type="categorical",
                                description=desc,
                                confidence=1 - p_value,
                                strength=f_stat / (f_stat + 100),  # Normalized strength
                                x_values=unique_categories.tolist(),
                                y_values=group_means.tolist(),
                                p_value=p_value,
                                trend_direction="varies",
                                project_ids=df['project_id'].tolist()
                            )
                            
                            trends.append(trend)
                            
                    except Exception as e:
                        logger.debug(f"Error in categorical trend analysis: {str(e)}")
                        continue
                        
        except Exception as e:
            logger.error(f"Error detecting categorical trends: {str(e)}")
    
    def _calculate_correlations(self, df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Calculate correlations between metrics."""
        correlations = {}
        
        try:
            # Get numeric columns
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            numeric_cols = [col for col in numeric_cols if col not in ['project_id']]
            
            # Calculate correlation matrix
            corr_matrix = df[numeric_cols].corr()
            
            # Extract significant correlations
            for i, col1 in enumerate(numeric_cols):
                correlations[col1] = {}
                for j, col2 in enumerate(numeric_cols):
                    if i < j:  # Avoid duplicates and self-correlation
                        corr_val = corr_matrix.loc[col1, col2]
                        if not np.isnan(corr_val) and abs(corr_val) >= 0.3:
                            correlations[col1][col2] = float(corr_val)
            
            # Remove empty dictionaries
            correlations = {k: v for k, v in correlations.items() if v}
            
        except Exception as e:
            logger.error(f"Error calculating correlations: {str(e)}")
        
        return correlations
    
    def _identify_outliers(self, df: pd.DataFrame) -> List[str]:
        """Identify outlier projects using statistical methods."""
        outliers = []
        
        try:
            # Get numeric columns for outlier detection
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            numeric_cols = [col for col in numeric_cols if col not in ['project_id']]
            
            if len(numeric_cols) < 2:
                return outliers
            
            # Use IQR method for outlier detection
            outlier_scores = np.zeros(len(df))
            
            for col in numeric_cols:
                values = df[col].dropna()
                if len(values) < 4:  # Need sufficient data
                    continue
                
                Q1 = values.quantile(0.25)
                Q3 = values.quantile(0.75)
                IQR = Q3 - Q1
                
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                
                # Count outliers per project
                outlier_mask = (df[col] < lower_bound) | (df[col] > upper_bound)
                outlier_scores += outlier_mask.astype(int)
            
            # Projects with outliers in multiple metrics
            outlier_threshold = max(2, len(numeric_cols) * 0.1)  # At least 2 or 10% of metrics
            outlier_projects = df[outlier_scores >= outlier_threshold]['project_id'].tolist()
            
            outliers.extend(outlier_projects)
            
        except Exception as e:
            logger.error(f"Error identifying outliers: {str(e)}")
        
        return list(set(outliers))  # Remove duplicates
    
    def _perform_clustering(self, df: pd.DataFrame) -> Optional[ClusterAnalysis]:
        """Perform clustering analysis on projects."""
        try:
            # Prepare features for clustering
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            feature_cols = [col for col in numeric_cols if col not in ['project_id']]
            
            if len(feature_cols) < 2:
                logger.warning("Insufficient features for clustering")
                return None
            
            # Handle missing values
            features = df[feature_cols].fillna(df[feature_cols].mean())
            
            # Standardize features
            features_scaled = self.scaler.fit_transform(features)
            
            # Determine optimal number of clusters
            n_clusters = min(5, max(2, len(df) // 3))  # Between 2 and 5 clusters
            
            # Perform K-means clustering
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            cluster_labels = kmeans.fit_predict(features_scaled)
            
            # Calculate silhouette score
            try:
                from sklearn.metrics import silhouette_score
                silhouette = silhouette_score(features_scaled, cluster_labels)
            except:
                silhouette = None
            
            # Generate cluster descriptions
            cluster_descriptions = {}
            for cluster_id in range(n_clusters):
                cluster_mask = cluster_labels == cluster_id
                cluster_data = df[cluster_mask]
                
                if len(cluster_data) == 0:
                    continue
                
                # Find distinguishing characteristics
                desc_parts = []
                
                # Most common project type
                if 'project_type' in cluster_data.columns:
                    most_common_type = cluster_data['project_type'].mode()
                    if not most_common_type.empty:
                        desc_parts.append(f"mostly {most_common_type.iloc[0]} projects")
                
                # Size characteristics
                total_elements_mean = cluster_data.get('total_elements', pd.Series([0])).mean()
                if total_elements_mean > 0:
                    if total_elements_mean > df['total_elements'].mean() * 1.5:
                        desc_parts.append("large-scale")
                    elif total_elements_mean < df['total_elements'].mean() * 0.5:
                        desc_parts.append("small-scale")
                    else:
                        desc_parts.append("medium-scale")
                
                cluster_descriptions[cluster_id] = ", ".join(desc_parts) if desc_parts else f"cluster {cluster_id}"
            
            return ClusterAnalysis(
                cluster_method="kmeans",
                n_clusters=n_clusters,
                cluster_labels=cluster_labels.tolist(),
                cluster_centers=kmeans.cluster_centers_,
                cluster_descriptions=cluster_descriptions,
                silhouette_score=silhouette
            )
            
        except Exception as e:
            logger.error(f"Error performing clustering: {str(e)}")
            return None
    
    def _generate_predictions(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate predictive insights."""
        predictions = {}
        
        try:
            # Predict quality metrics based on project characteristics
            if 'quality_overall_quality_score' in df.columns and 'total_elements' in df.columns:
                # Simple quality prediction model
                x = df['total_elements'].values.reshape(-1, 1)
                y = df['quality_overall_quality_score'].values
                
                # Remove NaN values
                mask = ~(np.isnan(x.flatten()) | np.isnan(y))
                if mask.sum() >= 3:
                    x_clean = x[mask]
                    y_clean = y[mask]
                    
                    # Fit simple linear model
                    slope, intercept, r_value, p_value, std_err = stats.linregress(x_clean.flatten(), y_clean)
                    
                    if p_value < 0.1:  # Relaxed significance for predictions
                        predictions['quality_by_size'] = {
                            'slope': float(slope),
                            'intercept': float(intercept),
                            'r_squared': float(r_value ** 2),
                            'description': f"Quality score {'increases' if slope > 0 else 'decreases'} with project size"
                        }
            
            # Predict typical element counts
            element_count_cols = [col for col in df.columns if col.startswith('count_')]
            if element_count_cols and 'total_elements' in df.columns:
                predictions['typical_ratios'] = {}
                
                for col in element_count_cols:
                    element_type = col.replace('count_', '')
                    ratio_col = f'ratio_{element_type}'
                    
                    if ratio_col in df.columns:
                        mean_ratio = df[ratio_col].mean()
                        std_ratio = df[ratio_col].std()
                        
                        if not np.isnan(mean_ratio):
                            predictions['typical_ratios'][element_type] = {
                                'mean_ratio': float(mean_ratio),
                                'std_ratio': float(std_ratio) if not np.isnan(std_ratio) else 0.0
                            }
            
        except Exception as e:
            logger.error(f"Error generating predictions: {str(e)}")
        
        return predictions
    
    def _calculate_summary_stats(self, df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Calculate summary statistics for key metrics."""
        summary_stats = {}
        
        try:
            # Key metric categories
            categories = {
                'element_counts': [col for col in df.columns if col.startswith('count_')],
                'quality_metrics': [col for col in df.columns if col.startswith('quality_')],
                'geometric_metrics': [col for col in df.columns if col.startswith('geom_')],
                'ratios': [col for col in df.columns if col.startswith('ratio_')]
            }
            
            for category, columns in categories.items():
                if not columns:
                    continue
                
                summary_stats[category] = {}
                
                for col in columns:
                    values = df[col].dropna()
                    if len(values) > 0:
                        metric_name = col.replace(f'{category.rstrip("s")}_', '').replace('count_', '').replace('quality_', '').replace('geom_', '').replace('ratio_', '')
                        
                        summary_stats[category][metric_name] = {
                            'mean': float(values.mean()),
                            'std': float(values.std()) if len(values) > 1 else 0.0,
                            'min': float(values.min()),
                            'max': float(values.max()),
                            'median': float(values.median())
                        }
            
        except Exception as e:
            logger.error(f"Error calculating summary stats: {str(e)}")
        
        return summary_stats
    
    def _generate_recommendations(self, result: TrendAnalysisResult) -> List[str]:
        """Generate recommendations based on trend analysis."""
        recommendations = []
        
        try:
            # Recommendations based on trends
            significant_trends = [t for t in result.trends if t.confidence > 0.8]
            
            if significant_trends:
                increasing_trends = [t for t in significant_trends if t.trend_direction == "increasing"]
                decreasing_trends = [t for t in significant_trends if t.trend_direction == "decreasing"]
                
                if increasing_trends:
                    recommendations.append(f"📈 {len(increasing_trends)} metrics showing increasing trends - monitor for continued growth")
                
                if decreasing_trends:
                    recommendations.append(f"📉 {len(decreasing_trends)} metrics showing decreasing trends - investigate causes")
            
            # Recommendations based on outliers
            if result.outliers:
                recommendations.append(f"⚠️ {len(result.outliers)} outlier projects identified - review for lessons learned or quality issues")
            
            # Recommendations based on clustering
            if result.clusters and result.clusters.silhouette_score:
                if result.clusters.silhouette_score > 0.5:
                    recommendations.append("🎯 Clear project clusters identified - consider specialized workflows for different project types")
                else:
                    recommendations.append("🤝 Projects show mixed characteristics - unified approach may be appropriate")
            
            # Recommendations based on correlations
            strong_correlations = []
            for metric1, correlations in result.correlations.items():
                for metric2, corr_value in correlations.items():
                    if abs(corr_value) > 0.7:
                        strong_correlations.append((metric1, metric2, corr_value))
            
            if strong_correlations:
                recommendations.append(f"🔗 {len(strong_correlations)} strong correlations found - leverage these relationships for predictions")
            
            # Quality-based recommendations
            if 'quality_metrics' in result.summary_stats:
                quality_stats = result.summary_stats['quality_metrics']
                if 'overall_quality_score' in quality_stats:
                    avg_quality = quality_stats['overall_quality_score']['mean']
                    if avg_quality < 70:
                        recommendations.append("🔧 Average quality score below 70 - focus on quality improvement processes")
                    elif avg_quality > 85:
                        recommendations.append("✅ High average quality score - maintain current standards")
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {str(e)}")
            recommendations.append("❓ Error generating specific recommendations - review analysis results manually")
        
        return recommendations
    
    def get_project_benchmark(self, project_id: str) -> Dict[str, Any]:
        """Get benchmark comparison for a specific project."""
        if project_id not in self.projects:
            return {}
        
        try:
            df = self._prepare_dataframe()
            if df.empty:
                return {}
            
            project_row = df[df['project_id'] == project_id].iloc[0]
            other_projects = df[df['project_id'] != project_id]
            
            benchmark = {}
            
            # Compare key metrics
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            for col in numeric_cols:
                if col in ['project_id']:
                    continue
                
                project_value = project_row[col]
                if np.isnan(project_value):
                    continue
                
                other_values = other_projects[col].dropna()
                if len(other_values) == 0:
                    continue
                
                percentile = (other_values < project_value).mean() * 100
                
                benchmark[col] = {
                    'value': float(project_value),
                    'percentile': float(percentile),
                    'mean': float(other_values.mean()),
                    'std': float(other_values.std()) if len(other_values) > 1 else 0.0
                }
            
            return benchmark
            
        except Exception as e:
            logger.error(f"Error generating project benchmark: {str(e)}")
            return {}
    
    def compare_project_groups(self, group1_ids: List[str], group2_ids: List[str]) -> Dict[str, Any]:
        """Compare two groups of projects."""
        try:
            df = self._prepare_dataframe()
            if df.empty:
                return {}
            
            group1_data = df[df['project_id'].isin(group1_ids)]
            group2_data = df[df['project_id'].isin(group2_ids)]
            
            if len(group1_data) == 0 or len(group2_data) == 0:
                return {}
            
            comparison = {
                'group1_size': len(group1_data),
                'group2_size': len(group2_data),
                'differences': {}
            }
            
            # Compare numeric metrics
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            for col in numeric_cols:
                if col in ['project_id']:
                    continue
                
                values1 = group1_data[col].dropna()
                values2 = group2_data[col].dropna()
                
                if len(values1) == 0 or len(values2) == 0:
                    continue
                
                # Perform t-test
                t_stat, p_value = stats.ttest_ind(values1, values2, equal_var=False)
                
                if p_value < 0.05:  # Significant difference
                    comparison['differences'][col] = {
                        'group1_mean': float(values1.mean()),
                        'group2_mean': float(values2.mean()),
                        'difference': float(values2.mean() - values1.mean()),
                        't_statistic': float(t_stat),
                        'p_value': float(p_value),
                        'significant': True
                    }
            
            return comparison
            
        except Exception as e:
            logger.error(f"Error comparing project groups: {str(e)}")
            return {}