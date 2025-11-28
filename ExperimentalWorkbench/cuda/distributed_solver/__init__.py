"""
Phase 16: Distributed Multi-GPU Toolpath Solver

Distributed computation framework for GPU-accelerated toolpath generation.

Components:
- scheduler: Multi-GPU work scheduler with load balancing
- gpu_worker: GPU kernel execution with fault tolerance
- messaging: ZeroMQ/queue-based communication layer

Features:
- Automatic GPU detection
- Load-balanced work distribution
- Fault tolerance and timeout handling
- ZeroMQ with Python queue fallback
- Integration with Phases 12-15 kernels
"""

from .scheduler import GPUScheduler, SchedulingStrategy, WorkUnit, GPUDevice, create_single_gpu_scheduler
from .gpu_worker import GPUWorker, WorkerPool, WorkerStatus, WorkResult
from .messaging import (
    MessagingHub, Message, MessageType,
    create_work_distributor, create_work_client,
    ZMQ_AVAILABLE
)

__all__ = [
    # Scheduler
    'GPUScheduler',
    'SchedulingStrategy',
    'WorkUnit',
    'GPUDevice',
    'create_single_gpu_scheduler',
    
    # Worker
    'GPUWorker',
    'WorkerPool',
    'WorkerStatus',
    'WorkResult',
    
    # Messaging
    'MessagingHub',
    'Message',
    'MessageType',
    'create_work_distributor',
    'create_work_client',
    'ZMQ_AVAILABLE',
]
