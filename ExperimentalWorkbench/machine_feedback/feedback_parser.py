"""
Machine Feedback Parser

Converts raw machine feedback messages to structured data for analysis.

Features:
- Unified parsing for MQTT and ZMQ messages
- Position deviation calculation
- Spindle load analysis
- Feed override tracking
- Probe data extraction
"""

import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import numpy as np


@dataclass
class FeedbackData:
    """
    Structured machine feedback data.
    
    Attributes:
        position: Current machine position (X, Y, Z, A, B, C)
        planned_position: Planned position from toolpath
        deviation: Position deviation (actual - planned)
        spindle_load: Spindle load percentage
        feed_override: Feed rate override percentage
        timestamp: Measurement timestamp
    """
    position: Tuple[float, float, float, float, float, float]
    planned_position: Optional[Tuple[float, float, float, float, float, float]] = None
    deviation: Optional[Tuple[float, float, float, float, float, float]] = None
    spindle_load: float = 0.0
    feed_override: float = 100.0
    timestamp: datetime = field(default_factory=datetime.now)
    
    def compute_deviation(self):
        """Compute position deviation if planned position available."""
        if self.planned_position:
            self.deviation = tuple(
                actual - planned 
                for actual, planned in zip(self.position, self.planned_position)
            )
            
    def get_linear_deviation(self) -> float:
        """
        Get linear (XYZ) position deviation magnitude.
        
        Returns:
            Deviation magnitude in mm
        """
        if self.deviation:
            return np.sqrt(sum(d**2 for d in self.deviation[:3]))
        return 0.0
        
    def get_angular_deviation(self) -> float:
        """
        Get angular (ABC) position deviation magnitude.
        
        Returns:
            Deviation magnitude in degrees
        """
        if self.deviation:
            return np.sqrt(sum(d**2 for d in self.deviation[3:]))
        return 0.0
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "position": {
                "x": self.position[0],
                "y": self.position[1],
                "z": self.position[2],
                "a": self.position[3],
                "b": self.position[4],
                "c": self.position[5]
            },
            "planned_position": {
                "x": self.planned_position[0] if self.planned_position else None,
                "y": self.planned_position[1] if self.planned_position else None,
                "z": self.planned_position[2] if self.planned_position else None,
                "a": self.planned_position[3] if self.planned_position else None,
                "b": self.planned_position[4] if self.planned_position else None,
                "c": self.planned_position[5] if self.planned_position else None
            } if self.planned_position else None,
            "deviation": {
                "x": self.deviation[0] if self.deviation else None,
                "y": self.deviation[1] if self.deviation else None,
                "z": self.deviation[2] if self.deviation else None,
                "a": self.deviation[3] if self.deviation else None,
                "b": self.deviation[4] if self.deviation else None,
                "c": self.deviation[5] if self.deviation else None,
                "linear": self.get_linear_deviation(),
                "angular": self.get_angular_deviation()
            } if self.deviation else None,
            "spindle_load": self.spindle_load,
            "feed_override": self.feed_override,
            "timestamp": self.timestamp.isoformat()
        }


class FeedbackParser:
    """
    Parser for machine feedback messages.
    
    Converts raw messages to structured FeedbackData objects.
    """
    
    def __init__(self):
        """Initialize parser."""
        self.logger = logging.getLogger(__name__)
        self.feedback_history: List[FeedbackData] = []
        self.max_history_size = 10000
        
    def parse_message(self, topic: str, data: Dict[str, Any], 
                     planned_position: Optional[Tuple] = None) -> FeedbackData:
        """
        Parse message into FeedbackData.
        
        Args:
            topic: Message topic
            data: Message data
            planned_position: Optional planned position for deviation calculation
            
        Returns:
            Parsed feedback data
        """
        # Extract position (default to zeros if not present)
        position = (
            data.get("x", 0.0),
            data.get("y", 0.0),
            data.get("z", 0.0),
            data.get("a", 0.0),
            data.get("b", 0.0),
            data.get("c", 0.0)
        )
        
        # Extract other fields
        spindle_load = data.get("load", data.get("spindle_load", 0.0))
        feed_override = data.get("override", data.get("feed_override", 100.0))
        
        # Create feedback data
        feedback = FeedbackData(
            position=position,
            planned_position=planned_position,
            spindle_load=spindle_load,
            feed_override=feed_override,
            timestamp=datetime.now()
        )
        
        # Compute deviation if planned position available
        if planned_position:
            feedback.compute_deviation()
            
        # Add to history
        self.feedback_history.append(feedback)
        
        # Trim history
        if len(self.feedback_history) > self.max_history_size:
            self.feedback_history = self.feedback_history[-self.max_history_size:]
            
        return feedback
        
    def get_recent_feedback(self, count: int = 100) -> List[FeedbackData]:
        """
        Get recent feedback data.
        
        Args:
            count: Number of recent items to return
            
        Returns:
            List of recent feedback data
        """
        return self.feedback_history[-count:]
        
    def get_feedback_in_timerange(self, start: datetime, end: datetime) -> List[FeedbackData]:
        """
        Get feedback data within time range.
        
        Args:
            start: Start time
            end: End time
            
        Returns:
            List of feedback data in range
        """
        return [
            fb for fb in self.feedback_history
            if start <= fb.timestamp <= end
        ]
        
    def compute_statistics(self, count: int = 100) -> Dict[str, Any]:
        """
        Compute statistics over recent feedback.
        
        Args:
            count: Number of recent items to analyze
            
        Returns:
            Dictionary with statistics
        """
        recent = self.get_recent_feedback(count)
        
        if not recent:
            return {}
            
        # Extract metrics
        linear_deviations = [fb.get_linear_deviation() for fb in recent if fb.deviation]
        angular_deviations = [fb.get_angular_deviation() for fb in recent if fb.deviation]
        spindle_loads = [fb.spindle_load for fb in recent]
        feed_overrides = [fb.feed_override for fb in recent]
        
        stats = {
            "count": len(recent),
            "time_range": {
                "start": recent[0].timestamp.isoformat(),
                "end": recent[-1].timestamp.isoformat()
            }
        }
        
        if linear_deviations:
            stats["linear_deviation"] = {
                "min": float(np.min(linear_deviations)),
                "max": float(np.max(linear_deviations)),
                "mean": float(np.mean(linear_deviations)),
                "std": float(np.std(linear_deviations))
            }
            
        if angular_deviations:
            stats["angular_deviation"] = {
                "min": float(np.min(angular_deviations)),
                "max": float(np.max(angular_deviations)),
                "mean": float(np.mean(angular_deviations)),
                "std": float(np.std(angular_deviations))
            }
            
        if spindle_loads:
            stats["spindle_load"] = {
                "min": float(np.min(spindle_loads)),
                "max": float(np.max(spindle_loads)),
                "mean": float(np.mean(spindle_loads)),
                "std": float(np.std(spindle_loads))
            }
            
        if feed_overrides:
            stats["feed_override"] = {
                "min": float(np.min(feed_overrides)),
                "max": float(np.max(feed_overrides)),
                "mean": float(np.mean(feed_overrides)),
                "std": float(np.std(feed_overrides))
            }
            
        return stats
        
    def detect_anomalies(self, threshold_deviation: float = 0.5,
                        threshold_spindle: float = 90.0) -> List[Dict[str, Any]]:
        """
        Detect anomalies in recent feedback.
        
        Args:
            threshold_deviation: Maximum acceptable deviation (mm)
            threshold_spindle: Maximum acceptable spindle load (%)
            
        Returns:
            List of detected anomalies
        """
        anomalies = []
        
        for fb in self.feedback_history[-100:]:  # Check last 100
            # Check position deviation
            if fb.deviation:
                linear_dev = fb.get_linear_deviation()
                if linear_dev > threshold_deviation:
                    anomalies.append({
                        "type": "position_deviation",
                        "severity": "high" if linear_dev > 2 * threshold_deviation else "medium",
                        "value": linear_dev,
                        "threshold": threshold_deviation,
                        "timestamp": fb.timestamp.isoformat()
                    })
                    
            # Check spindle load
            if fb.spindle_load > threshold_spindle:
                anomalies.append({
                    "type": "spindle_overload",
                    "severity": "high" if fb.spindle_load > 95.0 else "medium",
                    "value": fb.spindle_load,
                    "threshold": threshold_spindle,
                    "timestamp": fb.timestamp.isoformat()
                })
                
        return anomalies
        
    def clear_history(self):
        """Clear feedback history."""
        self.feedback_history.clear()
        self.logger.info("Feedback history cleared")


class ToolpathTracker:
    """
    Tracks planned toolpath and compares with actual machine position.
    
    Provides real-time deviation monitoring.
    """
    
    def __init__(self):
        """Initialize tracker."""
        self.toolpath: List[Tuple] = []
        self.current_index = 0
        self.logger = logging.getLogger(__name__)
        
    def load_toolpath(self, toolpath: List[Tuple]):
        """
        Load planned toolpath.
        
        Args:
            toolpath: List of (x, y, z, a, b, c) positions
        """
        self.toolpath = toolpath
        self.current_index = 0
        self.logger.info(f"Loaded toolpath with {len(toolpath)} points")
        
    def get_planned_position(self, timestamp: Optional[datetime] = None) -> Optional[Tuple]:
        """
        Get planned position at current time.
        
        Args:
            timestamp: Optional timestamp (uses current if None)
            
        Returns:
            Planned position or None if toolpath empty
        """
        if not self.toolpath or self.current_index >= len(self.toolpath):
            return None
            
        return self.toolpath[self.current_index]
        
    def advance(self, steps: int = 1):
        """
        Advance to next toolpath point.
        
        Args:
            steps: Number of steps to advance
        """
        self.current_index = min(self.current_index + steps, len(self.toolpath) - 1)
        
    def get_progress(self) -> float:
        """
        Get toolpath progress percentage.
        
        Returns:
            Progress (0.0 - 1.0)
        """
        if not self.toolpath:
            return 0.0
        return self.current_index / len(self.toolpath)
        
    def reset(self):
        """Reset tracker to beginning."""
        self.current_index = 0
