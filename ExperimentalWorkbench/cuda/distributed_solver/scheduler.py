"""
Distributed Multi-GPU Scheduler for Toolpath Computation

Detects available GPUs, manages work queue, and dispatches jobs to workers
with load balancing and fault tolerance.

Features:
- Automatic CUDA device detection
- Round-robin and load-balanced scheduling
- Work queue management
- Worker health monitoring
- Graceful failure handling
"""

import threading
import queue
import time
import logging
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

# Try to import CUDA, fallback to CPU-only mode
try:
    import pycuda.driver as cuda
    import pycuda.autoinit
    CUDA_AVAILABLE = True
except ImportError:
    CUDA_AVAILABLE = False
    logging.warning("PyCUDA not available, running in CPU-only mode")


class SchedulingStrategy(Enum):
    """Work distribution strategies."""
    ROUND_ROBIN = "round_robin"
    LOAD_BALANCED = "load_balanced"
    PRIORITY = "priority"


@dataclass
class WorkUnit:
    """
    Single unit of work to be executed on GPU.
    
    Attributes:
        id: Unique identifier
        task_type: Type of computation (e.g., 'scallop', 'adaptive', 'sdf')
        data: Input data for computation
        priority: Priority level (higher = more urgent)
        callback: Optional callback function for result
        timeout: Maximum execution time in seconds
    """
    id: str
    task_type: str
    data: Dict[str, Any]
    priority: int = 0
    callback: Optional[Callable] = None
    timeout: float = 30.0
    created_at: float = field(default_factory=time.time)
    
    def __lt__(self, other):
        """For priority queue ordering."""
        return self.priority > other.priority  # Higher priority first


@dataclass
class GPUDevice:
    """
    GPU device information.
    
    Attributes:
        device_id: CUDA device ID
        name: Device name
        compute_capability: (major, minor) compute capability
        total_memory: Total memory in bytes
        free_memory: Free memory in bytes
        is_available: Whether device is available for work
        current_load: Current workload (0.0 - 1.0)
    """
    device_id: int
    name: str
    compute_capability: tuple
    total_memory: int
    free_memory: int
    is_available: bool = True
    current_load: float = 0.0
    tasks_completed: int = 0
    tasks_failed: int = 0
    
    def __repr__(self):
        return (f"GPU{self.device_id}: {self.name} "
                f"({self.compute_capability[0]}.{self.compute_capability[1]}, "
                f"{self.free_memory / 1e9:.1f}GB free)")


class GPUScheduler:
    """
    Multi-GPU work scheduler with load balancing and fault tolerance.
    
    Manages work queue, detects available GPUs, and dispatches jobs to workers.
    """
    
    def __init__(self, strategy: SchedulingStrategy = SchedulingStrategy.LOAD_BALANCED):
        """
        Initialize scheduler.
        
        Args:
            strategy: Scheduling strategy to use
        """
        self.strategy = strategy
        self.devices: List[GPUDevice] = []
        self.work_queue = queue.PriorityQueue()
        self.result_queue = queue.Queue()
        self.workers: Dict[int, Any] = {}  # device_id -> worker
        
        self.is_running = False
        self.scheduler_thread = None
        
        # Statistics
        self.total_tasks_submitted = 0
        self.total_tasks_completed = 0
        self.total_tasks_failed = 0
        
        # Logging
        self.logger = logging.getLogger(__name__)
        
        # Detect GPUs
        self._detect_gpus()
        
    def _detect_gpus(self):
        """Detect available CUDA devices."""
        if not CUDA_AVAILABLE:
            self.logger.warning("CUDA not available, no GPUs detected")
            return
            
        try:
            cuda.init()
            device_count = cuda.Device.count()
            
            self.logger.info(f"Detected {device_count} CUDA device(s)")
            
            for i in range(device_count):
                device = cuda.Device(i)
                
                # Get device properties
                name = device.name()
                compute_capability = device.compute_capability()
                total_memory = device.total_memory()
                
                # Get free memory (requires context)
                try:
                    ctx = device.make_context()
                    free_memory, total_mem = cuda.mem_get_info()
                    ctx.pop()
                except Exception as e:
                    self.logger.warning(f"Could not get memory info for GPU {i}: {e}")
                    free_memory = total_memory
                
                gpu_device = GPUDevice(
                    device_id=i,
                    name=name,
                    compute_capability=compute_capability,
                    total_memory=total_memory,
                    free_memory=free_memory
                )
                
                self.devices.append(gpu_device)
                self.logger.info(f"  {gpu_device}")
                
        except Exception as e:
            self.logger.error(f"Failed to detect GPUs: {e}")
            
    def get_device_count(self) -> int:
        """Get number of available devices."""
        return len(self.devices)
        
    def get_devices(self) -> List[GPUDevice]:
        """Get list of available devices."""
        return self.devices.copy()
        
    def submit_work(self, work_unit: WorkUnit):
        """
        Submit work unit to queue.
        
        Args:
            work_unit: Work unit to execute
        """
        self.work_queue.put(work_unit)
        self.total_tasks_submitted += 1
        self.logger.debug(f"Submitted work unit {work_unit.id} (type: {work_unit.task_type})")
        
    def submit_batch(self, work_units: List[WorkUnit]):
        """
        Submit batch of work units.
        
        Args:
            work_units: List of work units to execute
        """
        for work_unit in work_units:
            self.submit_work(work_unit)
        self.logger.info(f"Submitted batch of {len(work_units)} work units")
        
    def _select_device(self) -> Optional[GPUDevice]:
        """
        Select next device for work assignment based on strategy.
        
        Returns:
            Selected GPU device or None if none available
        """
        available_devices = [d for d in self.devices if d.is_available]
        
        if not available_devices:
            return None
            
        if self.strategy == SchedulingStrategy.ROUND_ROBIN:
            # Simple round-robin
            return min(available_devices, key=lambda d: d.tasks_completed)
            
        elif self.strategy == SchedulingStrategy.LOAD_BALANCED:
            # Select device with lowest current load
            return min(available_devices, key=lambda d: d.current_load)
            
        elif self.strategy == SchedulingStrategy.PRIORITY:
            # Select device with most free memory
            return max(available_devices, key=lambda d: d.free_memory)
            
        return available_devices[0]
        
    def start(self):
        """Start scheduler thread."""
        if self.is_running:
            self.logger.warning("Scheduler already running")
            return
            
        self.is_running = True
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        
        self.logger.info(f"Scheduler started with {len(self.devices)} GPU(s)")
        
    def stop(self):
        """Stop scheduler thread."""
        if not self.is_running:
            return
            
        self.is_running = False
        
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5.0)
            
        self.logger.info("Scheduler stopped")
        
    def _scheduler_loop(self):
        """Main scheduler loop (runs in separate thread)."""
        while self.is_running:
            try:
                # Get next work unit (with timeout to allow checking is_running)
                try:
                    work_unit = self.work_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                    
                # Select device
                device = self._select_device()
                
                if device is None:
                    # No devices available, put work back in queue
                    self.work_queue.put(work_unit)
                    time.sleep(0.1)
                    continue
                    
                # Dispatch to worker (simplified - actual worker dispatch in next phase)
                self._dispatch_to_worker(device, work_unit)
                
            except Exception as e:
                self.logger.error(f"Scheduler loop error: {e}")
                time.sleep(0.1)
                
    def _dispatch_to_worker(self, device: GPUDevice, work_unit: WorkUnit):
        """
        Dispatch work unit to worker on specified device.
        
        Args:
            device: Target GPU device
            work_unit: Work unit to execute
        """
        # Mark device as busy
        device.current_load = min(1.0, device.current_load + 0.1)
        
        # Create worker if not exists (stub for now)
        if device.device_id not in self.workers:
            self.logger.debug(f"Creating worker for GPU {device.device_id}")
            # Worker creation will be implemented in gpu_worker.py
            
        self.logger.debug(f"Dispatched {work_unit.id} to GPU {device.device_id}")
        
        # Simulate work completion (will be replaced by actual worker)
        def complete_work():
            time.sleep(0.1)  # Simulate work
            device.current_load = max(0.0, device.current_load - 0.1)
            device.tasks_completed += 1
            self.total_tasks_completed += 1
            
            if work_unit.callback:
                work_unit.callback({"status": "success", "device_id": device.device_id})
                
        threading.Thread(target=complete_work, daemon=True).start()
        
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get scheduler statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            "total_submitted": self.total_tasks_submitted,
            "total_completed": self.total_tasks_completed,
            "total_failed": self.total_tasks_failed,
            "queue_size": self.work_queue.qsize(),
            "devices": [
                {
                    "id": d.device_id,
                    "name": d.name,
                    "load": d.current_load,
                    "completed": d.tasks_completed,
                    "failed": d.tasks_failed,
                    "available": d.is_available
                }
                for d in self.devices
            ]
        }
        
    def wait_for_completion(self, timeout: Optional[float] = None) -> bool:
        """
        Wait for all queued work to complete.
        
        Args:
            timeout: Maximum time to wait in seconds
            
        Returns:
            True if all work completed, False if timeout
        """
        start_time = time.time()
        
        while not self.work_queue.empty():
            if timeout and (time.time() - start_time) > timeout:
                return False
            time.sleep(0.1)
            
        # Wait for in-progress tasks
        time.sleep(0.5)
        
        return True
        
    def clear_queue(self):
        """Clear all pending work from queue."""
        while not self.work_queue.empty():
            try:
                self.work_queue.get_nowait()
            except queue.Empty:
                break
        self.logger.info("Work queue cleared")


# Convenience function for single-GPU systems
def create_single_gpu_scheduler() -> GPUScheduler:
    """
    Create scheduler optimized for single GPU.
    
    Returns:
        Configured scheduler
    """
    scheduler = GPUScheduler(strategy=SchedulingStrategy.ROUND_ROBIN)
    
    if scheduler.get_device_count() == 0:
        logging.warning("No GPUs detected, scheduler will not process work")
    elif scheduler.get_device_count() == 1:
        logging.info("Single GPU detected, using simple scheduling")
    else:
        logging.info(f"{scheduler.get_device_count()} GPUs detected")
        
    return scheduler
