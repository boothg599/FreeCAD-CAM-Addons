"""
ZeroMQ Client for CNC Machine Feedback

Alternative to MQTT using ZeroMQ SUB/PUB pattern for machine telemetry.

Features:
- SUB socket for machine telemetry
- REQ/REP for command/response
- Message buffering
- Simulator mode
"""

import logging
import threading
import time
import json
from typing import Dict, Any, Optional, Callable, List
from datetime import datetime

from .mqtt_client import MachineState  # Reuse state dataclass

# Try to import ZeroMQ
try:
    import zmq
    ZMQ_AVAILABLE = True
except ImportError:
    ZMQ_AVAILABLE = False
    logging.warning("ZeroMQ not available, ZMQ client disabled")


class ZMQMachineClient:
    """
    ZeroMQ client for CNC machine feedback.
    
    Uses SUB socket to receive telemetry and REQ socket for commands.
    """
    
    def __init__(self, telemetry_address: str = "tcp://localhost:5557",
                 command_address: str = "tcp://localhost:5558"):
        """
        Initialize ZMQ client.
        
        Args:
            telemetry_address: Address for telemetry SUB socket
            command_address: Address for command REQ socket
        """
        if not ZMQ_AVAILABLE:
            raise RuntimeError("ZeroMQ not available")
            
        self.telemetry_address = telemetry_address
        self.command_address = command_address
        
        self.context = zmq.Context()
        self.telemetry_socket = None
        self.command_socket = None
        
        self.machine_state = MachineState()
        self.state_lock = threading.Lock()
        
        self.callbacks: Dict[str, List[Callable]] = {}
        self.message_buffer: List[Dict[str, Any]] = []
        self.max_buffer_size = 1000
        
        self.is_running = False
        self.receive_thread = None
        
        self.logger = logging.getLogger(__name__)
        
    def connect(self) -> bool:
        """
        Connect to ZMQ machine interface.
        
        Returns:
            True if connected successfully
        """
        try:
            # Create SUB socket for telemetry
            self.telemetry_socket = self.context.socket(zmq.SUB)
            self.telemetry_socket.connect(self.telemetry_address)
            self.telemetry_socket.setsockopt_string(zmq.SUBSCRIBE, "")  # Subscribe to all
            
            # Create REQ socket for commands
            self.command_socket = self.context.socket(zmq.REQ)
            self.command_socket.connect(self.command_address)
            
            # Start receive thread
            self.is_running = True
            self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
            self.receive_thread.start()
            
            self.logger.info(f"Connected to ZMQ machine interface")
            self.logger.info(f"  Telemetry: {self.telemetry_address}")
            self.logger.info(f"  Commands: {self.command_address}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to ZMQ machine interface: {e}")
            return False
            
    def disconnect(self):
        """Disconnect from ZMQ machine interface."""
        self.is_running = False
        
        if self.receive_thread:
            self.receive_thread.join(timeout=2.0)
            
        if self.telemetry_socket:
            self.telemetry_socket.close()
        if self.command_socket:
            self.command_socket.close()
            
        self.logger.info("Disconnected from ZMQ machine interface")
        
    def _receive_loop(self):
        """Receive loop for telemetry messages."""
        while self.is_running:
            try:
                # Receive with timeout
                if self.telemetry_socket.poll(100):  # 100ms timeout
                    message = self.telemetry_socket.recv_string()
                    self._process_message(message)
                    
            except Exception as e:
                self.logger.error(f"Error in receive loop: {e}")
                time.sleep(0.1)
                
    def _process_message(self, message: str):
        """Process received telemetry message."""
        try:
            # Parse JSON message
            data = json.loads(message)
            
            topic = data.get("topic", "unknown")
            payload = data.get("data", {})
            
            # Update machine state
            self._update_state(topic, payload)
            
            # Buffer message
            self.message_buffer.append({
                "topic": topic,
                "data": payload,
                "timestamp": datetime.now()
            })
            
            # Trim buffer
            if len(self.message_buffer) > self.max_buffer_size:
                self.message_buffer = self.message_buffer[-self.max_buffer_size:]
                
            # Call callbacks
            self._call_callbacks(topic, payload)
            
        except Exception as e:
            self.logger.error(f"Error processing message: {e}")
            
    def _update_state(self, topic: str, data: Dict[str, Any]):
        """Update machine state from message."""
        with self.state_lock:
            self.machine_state.timestamp = datetime.now()
            self.machine_state.connected = True
            
            if topic == "position":
                x = data.get("x", self.machine_state.position[0])
                y = data.get("y", self.machine_state.position[1])
                z = data.get("z", self.machine_state.position[2])
                a = data.get("a", self.machine_state.position[3])
                b = data.get("b", self.machine_state.position[4])
                c = data.get("c", self.machine_state.position[5])
                self.machine_state.position = (x, y, z, a, b, c)
                
            elif topic == "spindle_load":
                self.machine_state.spindle_load = data.get("load", 0.0)
                
            elif topic == "feed_override":
                self.machine_state.feed_override = data.get("override", 100.0)
                
    def get_state(self) -> MachineState:
        """
        Get current machine state.
        
        Returns:
            Current machine state (copy)
        """
        with self.state_lock:
            return MachineState(
                position=self.machine_state.position,
                spindle_load=self.machine_state.spindle_load,
                feed_override=self.machine_state.feed_override,
                timestamp=self.machine_state.timestamp,
                connected=self.machine_state.connected
            )
            
    def send_command(self, command: str, params: Dict[str, Any] = None, 
                    timeout: int = 5000) -> Optional[Dict[str, Any]]:
        """
        Send command to machine and wait for response.
        
        Args:
            command: Command name
            params: Command parameters
            timeout: Response timeout in milliseconds
            
        Returns:
            Response data or None if timeout
        """
        if not self.command_socket:
            self.logger.error("Command socket not connected")
            return None
            
        try:
            # Send command
            cmd_msg = {
                "command": command,
                "params": params or {}
            }
            self.command_socket.send_string(json.dumps(cmd_msg))
            
            # Wait for response
            if self.command_socket.poll(timeout):
                response = self.command_socket.recv_string()
                return json.loads(response)
            else:
                self.logger.warning(f"Command '{command}' timeout")
                return None
                
        except Exception as e:
            self.logger.error(f"Error sending command: {e}")
            return None
            
    def register_callback(self, topic: str, callback: Callable):
        """
        Register callback for topic.
        
        Args:
            topic: Topic to listen to
            callback: Callback function(topic, data)
        """
        if topic not in self.callbacks:
            self.callbacks[topic] = []
        self.callbacks[topic].append(callback)
        self.logger.debug(f"Registered callback for {topic}")
        
    def _call_callbacks(self, topic: str, data: Dict[str, Any]):
        """Call registered callbacks for topic."""
        if topic in self.callbacks:
            for callback in self.callbacks[topic]:
                try:
                    callback(topic, data)
                except Exception as e:
                    self.logger.error(f"Callback error for {topic}: {e}")
                    
    def get_message_buffer(self) -> List[Dict[str, Any]]:
        """
        Get message buffer.
        
        Returns:
            List of buffered messages
        """
        return self.message_buffer.copy()
        
    def clear_buffer(self):
        """Clear message buffer."""
        self.message_buffer.clear()


class ZMQSimulator:
    """
    ZeroMQ simulator for testing without real machine.
    
    Publishes simulated machine telemetry via PUB socket.
    """
    
    def __init__(self, telemetry_address: str = "tcp://*:5557",
                 command_address: str = "tcp://*:5558"):
        """
        Initialize simulator.
        
        Args:
            telemetry_address: Address to bind PUB socket
            command_address: Address to bind REP socket
        """
        if not ZMQ_AVAILABLE:
            raise RuntimeError("ZeroMQ not available")
            
        self.telemetry_address = telemetry_address
        self.command_address = command_address
        
        self.context = zmq.Context()
        self.telemetry_socket = None
        self.command_socket = None
        
        self.is_running = False
        self.sim_thread = None
        self.cmd_thread = None
        
        # Simulated state
        self.position = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.velocity = [1.0, 1.0, 0.5, 0.0, 0.0, 0.0]
        
        self.logger = logging.getLogger(__name__)
        
    def start(self):
        """Start simulator."""
        if self.is_running:
            return
            
        try:
            # Create PUB socket for telemetry
            self.telemetry_socket = self.context.socket(zmq.PUB)
            self.telemetry_socket.bind(self.telemetry_address)
            
            # Create REP socket for commands
            self.command_socket = self.context.socket(zmq.REP)
            self.command_socket.bind(self.command_address)
            
            # Start threads
            self.is_running = True
            
            self.sim_thread = threading.Thread(target=self._simulation_loop, daemon=True)
            self.sim_thread.start()
            
            self.cmd_thread = threading.Thread(target=self._command_loop, daemon=True)
            self.cmd_thread.start()
            
            self.logger.info("ZMQ simulator started")
            self.logger.info(f"  Telemetry: {self.telemetry_address}")
            self.logger.info(f"  Commands: {self.command_address}")
            
        except Exception as e:
            self.logger.error(f"Failed to start simulator: {e}")
            
    def stop(self):
        """Stop simulator."""
        self.is_running = False
        
        if self.sim_thread:
            self.sim_thread.join(timeout=2.0)
        if self.cmd_thread:
            self.cmd_thread.join(timeout=2.0)
            
        if self.telemetry_socket:
            self.telemetry_socket.close()
        if self.command_socket:
            self.command_socket.close()
            
        self.logger.info("ZMQ simulator stopped")
        
    def _simulation_loop(self):
        """Simulation loop for telemetry."""
        dt = 0.1  # 10 Hz
        
        while self.is_running:
            # Update position
            for i in range(6):
                self.position[i] += self.velocity[i] * dt
                
            # Publish position
            position_msg = {
                "topic": "position",
                "data": {
                    "x": self.position[0],
                    "y": self.position[1],
                    "z": self.position[2],
                    "a": self.position[3],
                    "b": self.position[4],
                    "c": self.position[5]
                }
            }
            self.telemetry_socket.send_string(json.dumps(position_msg))
            
            # Publish spindle load
            spindle_msg = {
                "topic": "spindle_load",
                "data": {"load": 50.0 + 20.0 * (self.position[2] % 10) / 10.0}
            }
            self.telemetry_socket.send_string(json.dumps(spindle_msg))
            
            # Publish feed override
            feed_msg = {
                "topic": "feed_override",
                "data": {"override": 100.0}
            }
            self.telemetry_socket.send_string(json.dumps(feed_msg))
            
            time.sleep(dt)
            
    def _command_loop(self):
        """Command handling loop."""
        while self.is_running:
            try:
                if self.command_socket.poll(100):
                    message = self.command_socket.recv_string()
                    response = self._handle_command(message)
                    self.command_socket.send_string(json.dumps(response))
                    
            except Exception as e:
                self.logger.error(f"Error in command loop: {e}")
                
    def _handle_command(self, message: str) -> Dict[str, Any]:
        """Handle command message."""
        try:
            cmd = json.loads(message)
            command = cmd.get("command")
            params = cmd.get("params", {})
            
            if command == "get_position":
                return {
                    "status": "ok",
                    "position": {
                        "x": self.position[0],
                        "y": self.position[1],
                        "z": self.position[2],
                        "a": self.position[3],
                        "b": self.position[4],
                        "c": self.position[5]
                    }
                }
            elif command == "set_velocity":
                self.velocity = params.get("velocity", self.velocity)
                return {"status": "ok"}
            else:
                return {"status": "error", "message": f"Unknown command: {command}"}
                
        except Exception as e:
            return {"status": "error", "message": str(e)}
