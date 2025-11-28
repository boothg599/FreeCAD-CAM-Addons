"""
MQTT Client for CNC Machine Feedback

Subscribes to machine telemetry topics and provides real-time feedback data.

Topics:
- machine/position: Current machine position (X, Y, Z, A, B, C)
- machine/spindle/load: Spindle load percentage
- machine/override/feed: Feed rate override percentage
- machine/probe: Probe measurements
- machine/status: General machine status

Features:
- Auto-reconnect
- Message buffering
- Callback registration
- Simulator mode for testing
"""

import logging
import threading
import time
import json
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, field
from datetime import datetime

# Try to import paho-mqtt
try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False
    logging.warning("paho-mqtt not available, MQTT client disabled")


@dataclass
class MachineState:
    """
    Current machine state from feedback.
    
    Attributes:
        position: (X, Y, Z, A, B, C) position
        spindle_load: Spindle load percentage (0-100)
        feed_override: Feed rate override percentage (0-200)
        timestamp: Timestamp of last update
        connected: Whether machine is connected
    """
    position: tuple = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    spindle_load: float = 0.0
    feed_override: float = 100.0
    timestamp: datetime = field(default_factory=datetime.now)
    connected: bool = False
    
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
            "spindle_load": self.spindle_load,
            "feed_override": self.feed_override,
            "timestamp": self.timestamp.isoformat(),
            "connected": self.connected
        }


class MQTTMachineClient:
    """
    MQTT client for CNC machine feedback.
    
    Subscribes to machine telemetry and provides real-time state updates.
    """
    
    def __init__(self, broker: str = "localhost", port: int = 1883, 
                 client_id: str = "freecad_cam"):
        """
        Initialize MQTT client.
        
        Args:
            broker: MQTT broker address
            port: MQTT broker port
            client_id: Client identifier
        """
        if not MQTT_AVAILABLE:
            raise RuntimeError("paho-mqtt not available")
            
        self.broker = broker
        self.port = port
        self.client_id = client_id
        
        self.client = mqtt.Client(client_id=client_id)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        
        self.machine_state = MachineState()
        self.state_lock = threading.Lock()
        
        self.callbacks: Dict[str, List[Callable]] = {}
        self.message_buffer: List[Dict[str, Any]] = []
        self.max_buffer_size = 1000
        
        self.is_connected = False
        self.logger = logging.getLogger(__name__)
        
        # Topics to subscribe
        self.topics = [
            "machine/position",
            "machine/spindle/load",
            "machine/override/feed",
            "machine/probe",
            "machine/status"
        ]
        
    def connect(self, timeout: float = 10.0) -> bool:
        """
        Connect to MQTT broker.
        
        Args:
            timeout: Connection timeout in seconds
            
        Returns:
            True if connected successfully
        """
        try:
            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()
            
            # Wait for connection
            start_time = time.time()
            while not self.is_connected and (time.time() - start_time) < timeout:
                time.sleep(0.1)
                
            if self.is_connected:
                self.logger.info(f"Connected to MQTT broker at {self.broker}:{self.port}")
                return True
            else:
                self.logger.error("Connection timeout")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to connect to MQTT broker: {e}")
            return False
            
    def disconnect(self):
        """Disconnect from MQTT broker."""
        self.client.loop_stop()
        self.client.disconnect()
        self.is_connected = False
        self.logger.info("Disconnected from MQTT broker")
        
    def _on_connect(self, client, userdata, flags, rc):
        """Callback for connection event."""
        if rc == 0:
            self.is_connected = True
            self.logger.info("MQTT connection established")
            
            # Subscribe to topics
            for topic in self.topics:
                client.subscribe(topic)
                self.logger.debug(f"Subscribed to {topic}")
                
        else:
            self.logger.error(f"MQTT connection failed with code {rc}")
            
    def _on_disconnect(self, client, userdata, rc):
        """Callback for disconnection event."""
        self.is_connected = False
        
        with self.state_lock:
            self.machine_state.connected = False
            
        if rc != 0:
            self.logger.warning(f"Unexpected disconnection (code {rc}), will auto-reconnect")
        else:
            self.logger.info("MQTT disconnected")
            
    def _on_message(self, client, userdata, msg):
        """Callback for incoming message."""
        try:
            topic = msg.topic
            payload = msg.payload.decode('utf-8')
            
            # Parse JSON payload
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                # Try to parse as plain text
                data = {"value": payload}
                
            # Update machine state
            self._update_state(topic, data)
            
            # Buffer message
            self.message_buffer.append({
                "topic": topic,
                "data": data,
                "timestamp": datetime.now()
            })
            
            # Trim buffer if too large
            if len(self.message_buffer) > self.max_buffer_size:
                self.message_buffer = self.message_buffer[-self.max_buffer_size:]
                
            # Call registered callbacks
            self._call_callbacks(topic, data)
            
        except Exception as e:
            self.logger.error(f"Error processing message: {e}")
            
    def _update_state(self, topic: str, data: Dict[str, Any]):
        """Update machine state from message."""
        with self.state_lock:
            self.machine_state.timestamp = datetime.now()
            self.machine_state.connected = True
            
            if topic == "machine/position":
                # Update position
                x = data.get("x", self.machine_state.position[0])
                y = data.get("y", self.machine_state.position[1])
                z = data.get("z", self.machine_state.position[2])
                a = data.get("a", self.machine_state.position[3])
                b = data.get("b", self.machine_state.position[4])
                c = data.get("c", self.machine_state.position[5])
                self.machine_state.position = (x, y, z, a, b, c)
                
            elif topic == "machine/spindle/load":
                self.machine_state.spindle_load = data.get("load", 0.0)
                
            elif topic == "machine/override/feed":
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


class MQTTSimulator:
    """
    MQTT simulator for testing without real machine.
    
    Publishes simulated machine telemetry.
    """
    
    def __init__(self, broker: str = "localhost", port: int = 1883):
        """
        Initialize simulator.
        
        Args:
            broker: MQTT broker address
            port: MQTT broker port
        """
        if not MQTT_AVAILABLE:
            raise RuntimeError("paho-mqtt not available")
            
        self.broker = broker
        self.port = port
        self.client = mqtt.Client(client_id="machine_simulator")
        
        self.is_running = False
        self.sim_thread = None
        
        # Simulated state
        self.position = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.velocity = [1.0, 1.0, 0.5, 0.0, 0.0, 0.0]  # mm/s
        
        self.logger = logging.getLogger(__name__)
        
    def start(self):
        """Start simulator."""
        if self.is_running:
            return
            
        try:
            self.client.connect(self.broker, self.port)
            self.client.loop_start()
            
            self.is_running = True
            self.sim_thread = threading.Thread(target=self._simulation_loop, daemon=True)
            self.sim_thread.start()
            
            self.logger.info("MQTT simulator started")
            
        except Exception as e:
            self.logger.error(f"Failed to start simulator: {e}")
            
    def stop(self):
        """Stop simulator."""
        self.is_running = False
        
        if self.sim_thread:
            self.sim_thread.join(timeout=2.0)
            
        self.client.loop_stop()
        self.client.disconnect()
        
        self.logger.info("MQTT simulator stopped")
        
    def _simulation_loop(self):
        """Simulation loop."""
        dt = 0.1  # 10 Hz update rate
        
        while self.is_running:
            # Update position
            for i in range(6):
                self.position[i] += self.velocity[i] * dt
                
            # Publish position
            position_msg = {
                "x": self.position[0],
                "y": self.position[1],
                "z": self.position[2],
                "a": self.position[3],
                "b": self.position[4],
                "c": self.position[5]
            }
            self.client.publish("machine/position", json.dumps(position_msg))
            
            # Publish spindle load (simulated)
            spindle_load = 50.0 + 20.0 * (self.position[2] % 10) / 10.0
            self.client.publish("machine/spindle/load", json.dumps({"load": spindle_load}))
            
            # Publish feed override
            self.client.publish("machine/override/feed", json.dumps({"override": 100.0}))
            
            time.sleep(dt)
