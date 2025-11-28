"""
Messaging Layer for Distributed GPU Computation

Provides ZeroMQ-based communication with fallback to Python queues.

Patterns:
- REQ/REP: Request-reply for work distribution
- PUB/SUB: Publish-subscribe for status updates
- PUSH/PULL: Pipeline for result collection

Features:
- Automatic ZeroMQ detection and fallback
- Message serialization (JSON/pickle)
- Connection management
- Timeout handling
"""

import json
import pickle
import logging
import threading
import queue
from typing import Any, Dict, Optional, Callable
from enum import Enum

# Try to import ZeroMQ
try:
    import zmq
    ZMQ_AVAILABLE = True
except ImportError:
    ZMQ_AVAILABLE = False
    logging.warning("ZeroMQ not available, using Python queue fallback")


class MessageType(Enum):
    """Message types for distributed communication."""
    WORK_REQUEST = "work_request"
    WORK_RESPONSE = "work_response"
    STATUS_UPDATE = "status_update"
    RESULT = "result"
    ERROR = "error"
    SHUTDOWN = "shutdown"


class SerializationFormat(Enum):
    """Serialization formats."""
    JSON = "json"
    PICKLE = "pickle"


class Message:
    """
    Message container for distributed communication.
    
    Attributes:
        msg_type: Type of message
        data: Message payload
        sender: Sender identifier
        timestamp: Message timestamp
    """
    
    def __init__(self, msg_type: MessageType, data: Any, sender: str = "unknown"):
        self.msg_type = msg_type
        self.data = data
        self.sender = sender
        self.timestamp = None  # Will be set on send
        
    def serialize(self, format: SerializationFormat = SerializationFormat.JSON) -> bytes:
        """
        Serialize message to bytes.
        
        Args:
            format: Serialization format
            
        Returns:
            Serialized message
        """
        msg_dict = {
            "type": self.msg_type.value,
            "data": self.data,
            "sender": self.sender,
            "timestamp": self.timestamp
        }
        
        if format == SerializationFormat.JSON:
            try:
                return json.dumps(msg_dict).encode('utf-8')
            except (TypeError, ValueError):
                # Fallback to pickle for non-JSON-serializable data
                return pickle.dumps(msg_dict)
        else:
            return pickle.dumps(msg_dict)
            
    @staticmethod
    def deserialize(data: bytes, format: SerializationFormat = SerializationFormat.JSON) -> 'Message':
        """
        Deserialize message from bytes.
        
        Args:
            data: Serialized message
            format: Serialization format
            
        Returns:
            Deserialized message
        """
        if format == SerializationFormat.JSON:
            try:
                msg_dict = json.loads(data.decode('utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError):
                # Fallback to pickle
                msg_dict = pickle.loads(data)
        else:
            msg_dict = pickle.loads(data)
            
        msg = Message(
            msg_type=MessageType(msg_dict["type"]),
            data=msg_dict["data"],
            sender=msg_dict["sender"]
        )
        msg.timestamp = msg_dict.get("timestamp")
        
        return msg


class ZMQMessenger:
    """
    ZeroMQ-based messenger for distributed communication.
    
    Supports REQ/REP, PUB/SUB, and PUSH/PULL patterns.
    """
    
    def __init__(self, mode: str = "server", address: str = "tcp://127.0.0.1:5555"):
        """
        Initialize ZMQ messenger.
        
        Args:
            mode: 'server' or 'client'
            address: ZMQ address (e.g., 'tcp://127.0.0.1:5555')
        """
        if not ZMQ_AVAILABLE:
            raise RuntimeError("ZeroMQ not available")
            
        self.mode = mode
        self.address = address
        self.context = zmq.Context()
        self.sockets: Dict[str, zmq.Socket] = {}
        self.logger = logging.getLogger(__name__)
        
    def create_req_socket(self) -> zmq.Socket:
        """Create REQ (request) socket."""
        socket = self.context.socket(zmq.REQ)
        socket.connect(self.address)
        self.sockets["req"] = socket
        self.logger.info(f"Created REQ socket connected to {self.address}")
        return socket
        
    def create_rep_socket(self) -> zmq.Socket:
        """Create REP (reply) socket."""
        socket = self.context.socket(zmq.REP)
        socket.bind(self.address)
        self.sockets["rep"] = socket
        self.logger.info(f"Created REP socket bound to {self.address}")
        return socket
        
    def create_pub_socket(self, address: Optional[str] = None) -> zmq.Socket:
        """Create PUB (publish) socket."""
        addr = address or self.address.replace("5555", "5556")
        socket = self.context.socket(zmq.PUB)
        socket.bind(addr)
        self.sockets["pub"] = socket
        self.logger.info(f"Created PUB socket bound to {addr}")
        return socket
        
    def create_sub_socket(self, address: Optional[str] = None, topic: str = "") -> zmq.Socket:
        """Create SUB (subscribe) socket."""
        addr = address or self.address.replace("5555", "5556")
        socket = self.context.socket(zmq.SUB)
        socket.connect(addr)
        socket.setsockopt_string(zmq.SUBSCRIBE, topic)
        self.sockets["sub"] = socket
        self.logger.info(f"Created SUB socket connected to {addr} (topic: '{topic}')")
        return socket
        
    def send_message(self, socket_name: str, message: Message, timeout: int = 5000):
        """
        Send message through socket.
        
        Args:
            socket_name: Name of socket to use
            message: Message to send
            timeout: Send timeout in milliseconds
        """
        socket = self.sockets.get(socket_name)
        if not socket:
            raise ValueError(f"Socket '{socket_name}' not found")
            
        socket.setsockopt(zmq.SNDTIMEO, timeout)
        data = message.serialize()
        socket.send(data)
        
    def receive_message(self, socket_name: str, timeout: int = 5000) -> Optional[Message]:
        """
        Receive message from socket.
        
        Args:
            socket_name: Name of socket to use
            timeout: Receive timeout in milliseconds
            
        Returns:
            Received message or None if timeout
        """
        socket = self.sockets.get(socket_name)
        if not socket:
            raise ValueError(f"Socket '{socket_name}' not found")
            
        socket.setsockopt(zmq.RCVTIMEO, timeout)
        
        try:
            data = socket.recv()
            return Message.deserialize(data)
        except zmq.Again:
            # Timeout
            return None
            
    def close(self):
        """Close all sockets and context."""
        for name, socket in self.sockets.items():
            socket.close()
            self.logger.debug(f"Closed socket '{name}'")
        self.context.term()
        self.logger.info("ZMQ messenger closed")


class QueueMessenger:
    """
    Python queue-based messenger (fallback when ZeroMQ unavailable).
    
    Provides similar interface to ZMQMessenger using threading queues.
    """
    
    def __init__(self):
        """Initialize queue messenger."""
        self.queues: Dict[str, queue.Queue] = {}
        self.logger = logging.getLogger(__name__)
        
    def create_queue(self, name: str) -> queue.Queue:
        """
        Create named queue.
        
        Args:
            name: Queue name
            
        Returns:
            Created queue
        """
        q = queue.Queue()
        self.queues[name] = q
        self.logger.info(f"Created queue '{name}'")
        return q
        
    def send_message(self, queue_name: str, message: Message, timeout: Optional[float] = 5.0):
        """
        Send message to queue.
        
        Args:
            queue_name: Name of queue
            message: Message to send
            timeout: Send timeout in seconds
        """
        q = self.queues.get(queue_name)
        if not q:
            raise ValueError(f"Queue '{queue_name}' not found")
            
        try:
            q.put(message, timeout=timeout)
        except queue.Full:
            self.logger.warning(f"Queue '{queue_name}' full, message dropped")
            
    def receive_message(self, queue_name: str, timeout: Optional[float] = 5.0) -> Optional[Message]:
        """
        Receive message from queue.
        
        Args:
            queue_name: Name of queue
            timeout: Receive timeout in seconds
            
        Returns:
            Received message or None if timeout
        """
        q = self.queues.get(queue_name)
        if not q:
            raise ValueError(f"Queue '{queue_name}' not found")
            
        try:
            return q.get(timeout=timeout)
        except queue.Empty:
            return None
            
    def close(self):
        """Clear all queues."""
        for name, q in self.queues.items():
            while not q.empty():
                try:
                    q.get_nowait()
                except queue.Empty:
                    break
        self.logger.info("Queue messenger closed")


class MessagingHub:
    """
    High-level messaging hub that automatically selects ZMQ or queue backend.
    
    Provides unified interface for distributed communication.
    """
    
    def __init__(self, use_zmq: bool = True, address: str = "tcp://127.0.0.1:5555"):
        """
        Initialize messaging hub.
        
        Args:
            use_zmq: Try to use ZeroMQ if available
            address: ZMQ address (ignored if using queues)
        """
        self.logger = logging.getLogger(__name__)
        
        if use_zmq and ZMQ_AVAILABLE:
            try:
                self.backend = ZMQMessenger(address=address)
                self.backend_type = "zmq"
                self.logger.info("Using ZeroMQ backend")
            except Exception as e:
                self.logger.warning(f"Failed to initialize ZMQ, falling back to queues: {e}")
                self.backend = QueueMessenger()
                self.backend_type = "queue"
        else:
            self.backend = QueueMessenger()
            self.backend_type = "queue"
            self.logger.info("Using Python queue backend")
            
    def is_zmq(self) -> bool:
        """Check if using ZeroMQ backend."""
        return self.backend_type == "zmq"
        
    def send(self, channel: str, message: Message, timeout: float = 5.0):
        """
        Send message.
        
        Args:
            channel: Channel/socket/queue name
            message: Message to send
            timeout: Timeout in seconds
        """
        if self.is_zmq():
            self.backend.send_message(channel, message, int(timeout * 1000))
        else:
            self.backend.send_message(channel, message, timeout)
            
    def receive(self, channel: str, timeout: float = 5.0) -> Optional[Message]:
        """
        Receive message.
        
        Args:
            channel: Channel/socket/queue name
            timeout: Timeout in seconds
            
        Returns:
            Received message or None
        """
        if self.is_zmq():
            return self.backend.receive_message(channel, int(timeout * 1000))
        else:
            return self.backend.receive_message(channel, timeout)
            
    def close(self):
        """Close messaging hub."""
        self.backend.close()


# Convenience functions
def create_work_distributor(use_zmq: bool = True) -> MessagingHub:
    """
    Create messaging hub for work distribution.
    
    Args:
        use_zmq: Try to use ZeroMQ
        
    Returns:
        Configured messaging hub
    """
    hub = MessagingHub(use_zmq=use_zmq)
    
    if hub.is_zmq():
        hub.backend.create_rep_socket()  # Server receives work requests
        hub.backend.create_pub_socket()  # Server publishes status
    else:
        hub.backend.create_queue("work_requests")
        hub.backend.create_queue("work_responses")
        hub.backend.create_queue("status_updates")
        
    return hub


def create_work_client(use_zmq: bool = True) -> MessagingHub:
    """
    Create messaging hub for work client.
    
    Args:
        use_zmq: Try to use ZeroMQ
        
    Returns:
        Configured messaging hub
    """
    hub = MessagingHub(use_zmq=use_zmq)
    
    if hub.is_zmq():
        hub.backend.create_req_socket()  # Client sends work requests
        hub.backend.create_sub_socket()  # Client subscribes to status
    else:
        # Reuse queues from distributor
        pass
        
    return hub
