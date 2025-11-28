"""
Phase 16: Asynchronous CNC Machine Feedback Loop

Real-time machine feedback integration for predictive toolpath correction.

Components:
- mqtt_client: MQTT-based machine telemetry
- zmq_client: ZeroMQ-based machine telemetry
- feedback_parser: Message parsing and deviation calculation
- predictive_adjust: Predictive adjustment engine

Features:
- MQTT and ZeroMQ support with auto-detection
- Real-time position deviation tracking
- Spindle load monitoring
- Feed override tracking
- Predictive toolpath correction
- Anomaly detection
"""

from .mqtt_client import MQTTMachineClient, MQTTSimulator, MachineState, MQTT_AVAILABLE
from .zmq_client import ZMQMachineClient, ZMQSimulator, ZMQ_AVAILABLE
from .feedback_parser import FeedbackParser, FeedbackData, ToolpathTracker
from .predictive_adjust import PredictiveAdjustmentEngine, AdjustmentRecommendation, EngagementPredictor

__all__ = [
    # MQTT
    'MQTTMachineClient',
    'MQTTSimulator',
    'MQTT_AVAILABLE',
    
    # ZeroMQ
    'ZMQMachineClient',
    'ZMQSimulator',
    'ZMQ_AVAILABLE',
    
    # Common
    'MachineState',
    
    # Parser
    'FeedbackParser',
    'FeedbackData',
    'ToolpathTracker',
    
    # Adjustment
    'PredictiveAdjustmentEngine',
    'AdjustmentRecommendation',
    'EngagementPredictor',
]
