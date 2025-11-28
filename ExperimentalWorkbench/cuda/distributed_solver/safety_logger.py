"""
Safety and Logging System for Distributed Solver

Provides comprehensive logging, kill switch, and safety monitoring.

Features:
- Structured logging for all components
- Kill switch for emergency stop
- GPU usage monitoring
- Worker failure tracking
- Performance metrics
"""

import logging
import threading
import time
import json
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path


class SafetyMonitor:
    """
    Safety monitor with kill switch for distributed computation.
    
    Monitors system health and provides emergency stop capability.
    """
    
    def __init__(self):
        """Initialize safety monitor."""
        self.kill_switch_active = False
        self.kill_switch_lock = threading.Lock()
        
        self.warnings: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []
        
        self.logger = logging.getLogger(__name__)
        
    def activate_kill_switch(self, reason: str = "Manual activation"):
        """
        Activate kill switch to stop all computation.
        
        Args:
            reason: Reason for activation
        """
        with self.kill_switch_lock:
            if not self.kill_switch_active:
                self.kill_switch_active = True
                self.logger.critical(f"🛑 KILL SWITCH ACTIVATED: {reason}")
                
                self.errors.append({
                    "type": "kill_switch",
                    "reason": reason,
                    "timestamp": datetime.now().isoformat()
                })
                
    def deactivate_kill_switch(self):
        """Deactivate kill switch."""
        with self.kill_switch_lock:
            if self.kill_switch_active:
                self.kill_switch_active = False
                self.logger.info("✓ Kill switch deactivated")
                
    def is_kill_switch_active(self) -> bool:
        """Check if kill switch is active."""
        with self.kill_switch_lock:
            return self.kill_switch_active
            
    def add_warning(self, component: str, message: str, details: Dict[str, Any] = None):
        """
        Add warning.
        
        Args:
            component: Component name
            message: Warning message
            details: Additional details
        """
        warning = {
            "component": component,
            "message": message,
            "details": details or {},
            "timestamp": datetime.now().isoformat()
        }
        
        self.warnings.append(warning)
        self.logger.warning(f"⚠️ {component}: {message}")
        
        # Trim warnings list
        if len(self.warnings) > 1000:
            self.warnings = self.warnings[-1000:]
            
    def add_error(self, component: str, message: str, details: Dict[str, Any] = None):
        """
        Add error.
        
        Args:
            component: Component name
            message: Error message
            details: Additional details
        """
        error = {
            "component": component,
            "message": message,
            "details": details or {},
            "timestamp": datetime.now().isoformat()
        }
        
        self.errors.append(error)
        self.logger.error(f"❌ {component}: {message}")
        
        # Trim errors list
        if len(self.errors) > 1000:
            self.errors = self.errors[-1000:]
            
    def get_recent_warnings(self, count: int = 10) -> List[Dict[str, Any]]:
        """Get recent warnings."""
        return self.warnings[-count:]
        
    def get_recent_errors(self, count: int = 10) -> List[Dict[str, Any]]:
        """Get recent errors."""
        return self.errors[-count:]
        
    def get_status(self) -> Dict[str, Any]:
        """Get safety monitor status."""
        return {
            "kill_switch_active": self.kill_switch_active,
            "warning_count": len(self.warnings),
            "error_count": len(self.errors),
            "recent_warnings": self.get_recent_warnings(5),
            "recent_errors": self.get_recent_errors(5)
        }


class DistributedLogger:
    """
    Comprehensive logger for distributed solver.
    
    Logs GPU usage, worker failures, machine feedback, and adjustments.
    """
    
    def __init__(self, log_dir: str = "logs"):
        """
        Initialize logger.
        
        Args:
            log_dir: Directory for log files
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # Create log files
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.gpu_log_file = self.log_dir / f"gpu_usage_{timestamp}.jsonl"
        self.worker_log_file = self.log_dir / f"worker_events_{timestamp}.jsonl"
        self.feedback_log_file = self.log_dir / f"machine_feedback_{timestamp}.jsonl"
        self.adjustment_log_file = self.log_dir / f"adjustments_{timestamp}.jsonl"
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Distributed logger initialized: {self.log_dir}")
        
    def log_gpu_usage(self, device_id: int, usage_data: Dict[str, Any]):
        """
        Log GPU usage.
        
        Args:
            device_id: GPU device ID
            usage_data: Usage data (load, memory, etc.)
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "device_id": device_id,
            **usage_data
        }
        
        self._append_jsonl(self.gpu_log_file, entry)
        
    def log_worker_event(self, worker_id: int, event_type: str, details: Dict[str, Any]):
        """
        Log worker event.
        
        Args:
            worker_id: Worker ID
            event_type: Event type (start, complete, fail, timeout)
            details: Event details
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "worker_id": worker_id,
            "event_type": event_type,
            **details
        }
        
        self._append_jsonl(self.worker_log_file, entry)
        
    def log_machine_feedback(self, feedback_data: Dict[str, Any]):
        """
        Log machine feedback.
        
        Args:
            feedback_data: Feedback data from machine
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            **feedback_data
        }
        
        self._append_jsonl(self.feedback_log_file, entry)
        
    def log_adjustment(self, adjustment_type: str, parameters: Dict[str, Any]):
        """
        Log predictive adjustment.
        
        Args:
            adjustment_type: Type of adjustment
            parameters: Adjustment parameters
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "adjustment_type": adjustment_type,
            **parameters
        }
        
        self._append_jsonl(self.adjustment_log_file, entry)
        
    def _append_jsonl(self, filepath: Path, data: Dict[str, Any]):
        """Append JSON line to file."""
        try:
            with open(filepath, 'a') as f:
                f.write(json.dumps(data) + '\n')
        except Exception as e:
            self.logger.error(f"Failed to write log: {e}")
            
    def get_log_summary(self) -> Dict[str, Any]:
        """Get summary of logged data."""
        return {
            "log_directory": str(self.log_dir),
            "files": {
                "gpu_usage": str(self.gpu_log_file),
                "worker_events": str(self.worker_log_file),
                "machine_feedback": str(self.feedback_log_file),
                "adjustments": str(self.adjustment_log_file)
            },
            "sizes": {
                "gpu_usage": self.gpu_log_file.stat().st_size if self.gpu_log_file.exists() else 0,
                "worker_events": self.worker_log_file.stat().st_size if self.worker_log_file.exists() else 0,
                "machine_feedback": self.feedback_log_file.stat().st_size if self.feedback_log_file.exists() else 0,
                "adjustments": self.adjustment_log_file.stat().st_size if self.adjustment_log_file.exists() else 0
            }
        }


# Global safety monitor instance
_safety_monitor = None


def get_safety_monitor() -> SafetyMonitor:
    """Get global safety monitor instance."""
    global _safety_monitor
    if _safety_monitor is None:
        _safety_monitor = SafetyMonitor()
    return _safety_monitor


def activate_kill_switch(reason: str = "Manual activation"):
    """Activate global kill switch."""
    get_safety_monitor().activate_kill_switch(reason)


def is_safe_to_continue() -> bool:
    """Check if safe to continue computation."""
    return not get_safety_monitor().is_kill_switch_active()
