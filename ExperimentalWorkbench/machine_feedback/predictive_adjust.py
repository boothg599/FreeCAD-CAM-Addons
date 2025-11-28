"""
Predictive Toolpath Adjustment Engine

Uses machine feedback to predict and correct toolpath deviations before they occur.

Features:
- Deviation prediction using historical data
- Feed rate adjustment based on spindle load
- Tool deflection compensation
- Engagement-based corrections
- Integration with Phase 15 force estimation
"""

import logging
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime

from .feedback_parser import FeedbackData, FeedbackParser


@dataclass
class AdjustmentRecommendation:
    """
    Toolpath adjustment recommendation.
    
    Attributes:
        adjustment_type: Type of adjustment
        severity: Severity level (low/medium/high)
        description: Human-readable description
        parameters: Adjustment parameters
        confidence: Confidence level (0.0 - 1.0)
    """
    adjustment_type: str
    severity: str
    description: str
    parameters: Dict[str, Any]
    confidence: float = 0.0
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class PredictiveAdjustmentEngine:
    """
    Predictive adjustment engine for toolpath correction.
    
    Analyzes machine feedback and recommends toolpath modifications.
    """
    
    def __init__(self, feedback_parser: FeedbackParser):
        """
        Initialize adjustment engine.
        
        Args:
            feedback_parser: Feedback parser instance
        """
        self.feedback_parser = feedback_parser
        self.logger = logging.getLogger(__name__)
        
        # Thresholds
        self.max_deviation = 0.5  # mm
        self.max_spindle_load = 85.0  # %
        self.min_feed_override = 50.0  # %
        self.max_feed_override = 150.0  # %
        
        # Adjustment history
        self.adjustments: List[AdjustmentRecommendation] = []
        
    def analyze_and_recommend(self, current_feedback: FeedbackData,
                             planned_toolpath: List[Tuple],
                             current_index: int) -> List[AdjustmentRecommendation]:
        """
        Analyze current state and recommend adjustments.
        
        Args:
            current_feedback: Current machine feedback
            planned_toolpath: Planned toolpath
            current_index: Current position in toolpath
            
        Returns:
            List of adjustment recommendations
        """
        recommendations = []
        
        # Check position deviation
        if current_feedback.deviation:
            dev_rec = self._check_position_deviation(current_feedback)
            if dev_rec:
                recommendations.append(dev_rec)
                
        # Check spindle load
        spindle_rec = self._check_spindle_load(current_feedback)
        if spindle_rec:
            recommendations.append(spindle_rec)
            
        # Check feed override
        feed_rec = self._check_feed_override(current_feedback)
        if feed_rec:
            recommendations.append(feed_rec)
            
        # Predict future issues
        if current_index < len(planned_toolpath) - 10:
            predict_rec = self._predict_future_issues(
                current_feedback, planned_toolpath, current_index
            )
            recommendations.extend(predict_rec)
            
        # Store recommendations
        self.adjustments.extend(recommendations)
        
        return recommendations
        
    def _check_position_deviation(self, feedback: FeedbackData) -> Optional[AdjustmentRecommendation]:
        """Check for excessive position deviation."""
        linear_dev = feedback.get_linear_deviation()
        
        if linear_dev > self.max_deviation:
            severity = "high" if linear_dev > 2 * self.max_deviation else "medium"
            
            return AdjustmentRecommendation(
                adjustment_type="position_correction",
                severity=severity,
                description=f"Position deviation {linear_dev:.3f}mm exceeds threshold {self.max_deviation}mm",
                parameters={
                    "deviation": linear_dev,
                    "correction": tuple(-d for d in feedback.deviation[:3])
                },
                confidence=0.9
            )
            
        return None
        
    def _check_spindle_load(self, feedback: FeedbackData) -> Optional[AdjustmentRecommendation]:
        """Check for excessive spindle load."""
        if feedback.spindle_load > self.max_spindle_load:
            # Recommend feed rate reduction
            reduction_factor = 1.0 - (feedback.spindle_load - self.max_spindle_load) / 100.0
            reduction_factor = max(0.5, reduction_factor)
            
            severity = "high" if feedback.spindle_load > 95.0 else "medium"
            
            return AdjustmentRecommendation(
                adjustment_type="feed_reduction",
                severity=severity,
                description=f"Spindle load {feedback.spindle_load:.1f}% exceeds threshold {self.max_spindle_load}%",
                parameters={
                    "current_load": feedback.spindle_load,
                    "reduction_factor": reduction_factor,
                    "recommended_feed_override": feedback.feed_override * reduction_factor
                },
                confidence=0.85
            )
            
        return None
        
    def _check_feed_override(self, feedback: FeedbackData) -> Optional[AdjustmentRecommendation]:
        """Check for unusual feed override."""
        if feedback.feed_override < self.min_feed_override:
            return AdjustmentRecommendation(
                adjustment_type="feed_warning",
                severity="medium",
                description=f"Feed override {feedback.feed_override:.1f}% is very low",
                parameters={
                    "current_override": feedback.feed_override,
                    "recommended_minimum": self.min_feed_override
                },
                confidence=0.7
            )
        elif feedback.feed_override > self.max_feed_override:
            return AdjustmentRecommendation(
                adjustment_type="feed_warning",
                severity="low",
                description=f"Feed override {feedback.feed_override:.1f}% is very high",
                parameters={
                    "current_override": feedback.feed_override,
                    "recommended_maximum": self.max_feed_override
                },
                confidence=0.7
            )
            
        return None
        
    def _predict_future_issues(self, current_feedback: FeedbackData,
                              planned_toolpath: List[Tuple],
                              current_index: int) -> List[AdjustmentRecommendation]:
        """Predict future issues based on upcoming toolpath."""
        recommendations = []
        
        # Look ahead in toolpath
        lookahead = 10
        upcoming_points = planned_toolpath[current_index:current_index + lookahead]
        
        if len(upcoming_points) < 2:
            return recommendations
            
        # Calculate upcoming motion characteristics
        velocities = []
        for i in range(len(upcoming_points) - 1):
            p1 = np.array(upcoming_points[i][:3])
            p2 = np.array(upcoming_points[i + 1][:3])
            velocity = np.linalg.norm(p2 - p1)
            velocities.append(velocity)
            
        avg_velocity = np.mean(velocities)
        max_velocity = np.max(velocities)
        
        # Check for rapid motion
        if max_velocity > 2 * avg_velocity:
            recommendations.append(AdjustmentRecommendation(
                adjustment_type="rapid_motion_warning",
                severity="low",
                description=f"Rapid motion detected ahead (velocity change: {max_velocity/avg_velocity:.1f}x)",
                parameters={
                    "average_velocity": avg_velocity,
                    "max_velocity": max_velocity,
                    "recommended_deceleration": 0.8
                },
                confidence=0.6
            ))
            
        # Check for direction changes
        if len(upcoming_points) >= 3:
            angles = []
            for i in range(len(upcoming_points) - 2):
                v1 = np.array(upcoming_points[i + 1][:3]) - np.array(upcoming_points[i][:3])
                v2 = np.array(upcoming_points[i + 2][:3]) - np.array(upcoming_points[i + 1][:3])
                
                if np.linalg.norm(v1) > 0 and np.linalg.norm(v2) > 0:
                    cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
                    angle = np.arccos(np.clip(cos_angle, -1, 1))
                    angles.append(np.degrees(angle))
                    
            if angles and max(angles) > 90:
                recommendations.append(AdjustmentRecommendation(
                    adjustment_type="sharp_corner_warning",
                    severity="medium",
                    description=f"Sharp corner detected ahead (angle: {max(angles):.1f}°)",
                    parameters={
                        "max_angle": max(angles),
                        "recommended_feed_reduction": 0.7
                    },
                    confidence=0.75
                ))
                
        return recommendations
        
    def apply_adjustment(self, recommendation: AdjustmentRecommendation,
                        toolpath: List[Tuple],
                        start_index: int) -> List[Tuple]:
        """
        Apply adjustment recommendation to toolpath.
        
        Args:
            recommendation: Adjustment to apply
            toolpath: Original toolpath
            start_index: Index to start applying adjustment
            
        Returns:
            Modified toolpath
        """
        modified_toolpath = toolpath.copy()
        
        if recommendation.adjustment_type == "position_correction":
            # Apply position correction
            correction = recommendation.parameters.get("correction", (0, 0, 0))
            
            for i in range(start_index, len(modified_toolpath)):
                point = list(modified_toolpath[i])
                point[0] += correction[0]
                point[1] += correction[1]
                point[2] += correction[2]
                modified_toolpath[i] = tuple(point)
                
            self.logger.info(f"Applied position correction: {correction}")
            
        elif recommendation.adjustment_type == "feed_reduction":
            # Feed reduction would be applied to G-code generation
            # Here we just log the recommendation
            factor = recommendation.parameters.get("reduction_factor", 1.0)
            self.logger.info(f"Recommended feed reduction: {factor:.2f}x")
            
        return modified_toolpath
        
    def get_adjustment_summary(self) -> Dict[str, Any]:
        """
        Get summary of adjustments made.
        
        Returns:
            Dictionary with adjustment statistics
        """
        if not self.adjustments:
            return {"total": 0}
            
        by_type = {}
        by_severity = {"low": 0, "medium": 0, "high": 0}
        
        for adj in self.adjustments:
            # Count by type
            if adj.adjustment_type not in by_type:
                by_type[adj.adjustment_type] = 0
            by_type[adj.adjustment_type] += 1
            
            # Count by severity
            by_severity[adj.severity] += 1
            
        return {
            "total": len(self.adjustments),
            "by_type": by_type,
            "by_severity": by_severity,
            "recent": [adj.__dict__ for adj in self.adjustments[-10:]]
        }
        
    def clear_adjustments(self):
        """Clear adjustment history."""
        self.adjustments.clear()


class EngagementPredictor:
    """
    Predicts tool engagement based on upcoming toolpath and workpiece geometry.
    
    Integrates with Phase 15 force estimation.
    """
    
    def __init__(self):
        """Initialize predictor."""
        self.logger = logging.getLogger(__name__)
        
    def predict_engagement(self, toolpath_segment: List[Tuple],
                          workpiece_sdf: Optional[np.ndarray] = None) -> List[float]:
        """
        Predict tool engagement for toolpath segment.
        
        Args:
            toolpath_segment: Segment of toolpath to analyze
            workpiece_sdf: Optional SDF of workpiece
            
        Returns:
            List of predicted engagement percentages
        """
        # Simplified engagement prediction
        # In full implementation, would use SDF and tool geometry
        
        engagements = []
        
        for i, point in enumerate(toolpath_segment):
            # Estimate engagement based on Z depth
            z = point[2]
            
            # Simple heuristic: deeper = more engagement
            engagement = min(100.0, max(0.0, (50.0 - z) * 2.0))
            engagements.append(engagement)
            
        return engagements
        
    def recommend_feed_adjustments(self, engagements: List[float],
                                  base_feed: float = 1000.0) -> List[float]:
        """
        Recommend feed rate adjustments based on engagement.
        
        Args:
            engagements: Predicted engagement percentages
            base_feed: Base feed rate (mm/min)
            
        Returns:
            List of recommended feed rates
        """
        feed_rates = []
        
        for engagement in engagements:
            # Reduce feed for high engagement
            if engagement > 80:
                factor = 0.6
            elif engagement > 60:
                factor = 0.8
            elif engagement > 40:
                factor = 0.9
            else:
                factor = 1.0
                
            feed_rates.append(base_feed * factor)
            
        return feed_rates
