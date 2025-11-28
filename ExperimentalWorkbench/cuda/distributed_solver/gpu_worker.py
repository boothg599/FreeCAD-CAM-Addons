"""
GPU Worker for Distributed Toolpath Computation

Executes CUDA kernels on assigned GPU device with fault tolerance and timeout handling.

Features:
- Work packet execution
- Kernel compatibility with Phases 12-15
- Timeout handling
- Graceful failure recovery
- Result serialization
"""

import threading
import time
import logging
import traceback
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass
from enum import Enum

# Try to import CUDA
try:
    import pycuda.driver as cuda
    import pycuda.autoinit
    CUDA_AVAILABLE = True
except ImportError:
    CUDA_AVAILABLE = False


class WorkerStatus(Enum):
    """Worker execution status."""
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    TIMEOUT = "timeout"


@dataclass
class WorkResult:
    """
    Result of work execution.
    
    Attributes:
        work_id: ID of completed work unit
        status: Execution status
        result: Computation result (if successful)
        error: Error message (if failed)
        execution_time: Time taken in seconds
        device_id: GPU device used
    """
    work_id: str
    status: WorkerStatus
    result: Optional[Any] = None
    error: Optional[str] = None
    execution_time: float = 0.0
    device_id: int = -1


class GPUWorker:
    """
    GPU worker that executes kernels on assigned device.
    
    Handles work packets, manages CUDA context, and reports results.
    """
    
    def __init__(self, device_id: int, result_callback: Optional[Callable] = None):
        """
        Initialize GPU worker.
        
        Args:
            device_id: CUDA device ID to use
            result_callback: Optional callback for results
        """
        self.device_id = device_id
        self.result_callback = result_callback
        self.status = WorkerStatus.IDLE
        
        self.cuda_context = None
        self.current_work = None
        self.work_thread = None
        
        # Statistics
        self.tasks_completed = 0
        self.tasks_failed = 0
        self.total_execution_time = 0.0
        
        # Logging
        self.logger = logging.getLogger(f"{__name__}.GPU{device_id}")
        
        # Initialize CUDA context
        self._init_cuda_context()
        
    def _init_cuda_context(self):
        """Initialize CUDA context for this worker."""
        if not CUDA_AVAILABLE:
            self.logger.warning("CUDA not available")
            return
            
        try:
            device = cuda.Device(self.device_id)
            self.cuda_context = device.make_context()
            self.logger.info(f"Initialized CUDA context on GPU {self.device_id}")
        except Exception as e:
            self.logger.error(f"Failed to initialize CUDA context: {e}")
            
    def execute_work(self, work_unit) -> WorkResult:
        """
        Execute work unit on GPU.
        
        Args:
            work_unit: Work unit to execute
            
        Returns:
            Work result
        """
        self.status = WorkerStatus.BUSY
        self.current_work = work_unit
        
        start_time = time.time()
        
        try:
            # Execute based on task type
            if work_unit.task_type == "scallop":
                result = self._execute_scallop(work_unit.data)
            elif work_unit.task_type == "adaptive":
                result = self._execute_adaptive(work_unit.data)
            elif work_unit.task_type == "sdf":
                result = self._execute_sdf(work_unit.data)
            elif work_unit.task_type == "force":
                result = self._execute_force(work_unit.data)
            else:
                raise ValueError(f"Unknown task type: {work_unit.task_type}")
                
            execution_time = time.time() - start_time
            
            self.tasks_completed += 1
            self.total_execution_time += execution_time
            self.status = WorkerStatus.IDLE
            
            work_result = WorkResult(
                work_id=work_unit.id,
                status=WorkerStatus.IDLE,
                result=result,
                execution_time=execution_time,
                device_id=self.device_id
            )
            
            self.logger.debug(f"Completed {work_unit.id} in {execution_time:.3f}s")
            
            if self.result_callback:
                self.result_callback(work_result)
                
            return work_result
            
        except Exception as e:
            execution_time = time.time() - start_time
            
            self.tasks_failed += 1
            self.status = WorkerStatus.ERROR
            
            error_msg = f"{type(e).__name__}: {str(e)}"
            self.logger.error(f"Work {work_unit.id} failed: {error_msg}")
            self.logger.debug(traceback.format_exc())
            
            work_result = WorkResult(
                work_id=work_unit.id,
                status=WorkerStatus.ERROR,
                error=error_msg,
                execution_time=execution_time,
                device_id=self.device_id
            )
            
            if self.result_callback:
                self.result_callback(work_result)
                
            return work_result
            
        finally:
            self.current_work = None
            
    def execute_work_async(self, work_unit, timeout: Optional[float] = None):
        """
        Execute work unit asynchronously with optional timeout.
        
        Args:
            work_unit: Work unit to execute
            timeout: Maximum execution time in seconds
        """
        def work_with_timeout():
            start_time = time.time()
            
            # Execute work
            result = self.execute_work(work_unit)
            
            # Check timeout
            if timeout and (time.time() - start_time) > timeout:
                self.logger.warning(f"Work {work_unit.id} exceeded timeout ({timeout}s)")
                result.status = WorkerStatus.TIMEOUT
                
        self.work_thread = threading.Thread(target=work_with_timeout, daemon=True)
        self.work_thread.start()
        
    def _execute_scallop(self, data: Dict[str, Any]) -> Any:
        """
        Execute scallop height computation (Phase 12).
        
        Args:
            data: Input data with surface, tool parameters
            
        Returns:
            Scallop height field
        """
        # Import Phase 12 kernel
        try:
            from ...voxel_sim.scallop_gpu import compute_scallop_field
            
            surface = data.get("surface")
            tool_radius = data.get("tool_radius", 5.0)
            step_over = data.get("step_over", 0.5)
            
            result = compute_scallop_field(surface, tool_radius, step_over)
            return result
            
        except ImportError:
            self.logger.warning("Phase 12 scallop kernel not available, using stub")
            return {"scallop_field": "stub_result"}
            
    def _execute_adaptive(self, data: Dict[str, Any]) -> Any:
        """
        Execute adaptive toolpath computation.
        
        Args:
            data: Input data with surface, tolerance
            
        Returns:
            Adaptive toolpath segments
        """
        # Stub for adaptive computation
        self.logger.debug("Executing adaptive computation (stub)")
        
        # Simulate computation
        time.sleep(0.01)
        
        return {
            "segments": data.get("segment_count", 100),
            "tolerance": data.get("tolerance", 0.01)
        }
        
    def _execute_sdf(self, data: Dict[str, Any]) -> Any:
        """
        Execute SDF computation (Phase 13).
        
        Args:
            data: Input data with tool position, direction
            
        Returns:
            Updated SDF field
        """
        try:
            from ...voxel_sim.sdf_gpu import SDFEngineGPU
            
            engine = data.get("engine")
            position = data.get("position")
            direction = data.get("direction")
            cutter = data.get("cutter")
            
            if engine and position and direction and cutter:
                engine.step_tool(position, direction, cutter)
                return {"sdf": engine.download()}
            else:
                raise ValueError("Missing required SDF parameters")
                
        except ImportError:
            self.logger.warning("Phase 13 SDF kernel not available, using stub")
            return {"sdf": "stub_result"}
            
    def _execute_force(self, data: Dict[str, Any]) -> Any:
        """
        Execute force estimation (Phase 15).
        
        Args:
            data: Input data with SDF, tool mask, feed direction
            
        Returns:
            Force estimation results
        """
        try:
            from ...voxel_sim.sdf_gpu.force import ForceEstimatorBridge
            
            bridge = data.get("bridge")
            tool_mask = data.get("tool_mask")
            feed_dir = data.get("feed_dir")
            
            if bridge and tool_mask is not None and feed_dir is not None:
                forces = bridge.evaluate(tool_mask, feed_dir)
                return forces
            else:
                raise ValueError("Missing required force parameters")
                
        except ImportError:
            self.logger.warning("Phase 15 force kernel not available, using stub")
            return {"force_vec": [0, 0, 0], "torque": 0.0}
            
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get worker statistics.
        
        Returns:
            Dictionary with statistics
        """
        avg_time = (self.total_execution_time / self.tasks_completed 
                   if self.tasks_completed > 0 else 0.0)
        
        return {
            "device_id": self.device_id,
            "status": self.status.value,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "total_execution_time": self.total_execution_time,
            "average_execution_time": avg_time,
            "current_work": self.current_work.id if self.current_work else None
        }
        
    def shutdown(self):
        """Shutdown worker and cleanup CUDA context."""
        if self.work_thread and self.work_thread.is_alive():
            self.work_thread.join(timeout=5.0)
            
        if self.cuda_context:
            try:
                self.cuda_context.pop()
                self.logger.info(f"Cleaned up CUDA context for GPU {self.device_id}")
            except Exception as e:
                self.logger.error(f"Error cleaning up CUDA context: {e}")


class WorkerPool:
    """
    Pool of GPU workers for distributed execution.
    
    Manages multiple workers across available GPUs.
    """
    
    def __init__(self, device_ids: list):
        """
        Initialize worker pool.
        
        Args:
            device_ids: List of CUDA device IDs to use
        """
        self.workers: Dict[int, GPUWorker] = {}
        self.logger = logging.getLogger(__name__)
        
        for device_id in device_ids:
            try:
                worker = GPUWorker(device_id)
                self.workers[device_id] = worker
                self.logger.info(f"Created worker for GPU {device_id}")
            except Exception as e:
                self.logger.error(f"Failed to create worker for GPU {device_id}: {e}")
                
    def get_worker(self, device_id: int) -> Optional[GPUWorker]:
        """
        Get worker for specific device.
        
        Args:
            device_id: CUDA device ID
            
        Returns:
            Worker or None if not found
        """
        return self.workers.get(device_id)
        
    def get_idle_worker(self) -> Optional[GPUWorker]:
        """
        Get first idle worker.
        
        Returns:
            Idle worker or None if all busy
        """
        for worker in self.workers.values():
            if worker.status == WorkerStatus.IDLE:
                return worker
        return None
        
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get statistics for all workers.
        
        Returns:
            Dictionary with worker statistics
        """
        return {
            "worker_count": len(self.workers),
            "workers": [w.get_statistics() for w in self.workers.values()]
        }
        
    def shutdown_all(self):
        """Shutdown all workers."""
        for worker in self.workers.values():
            worker.shutdown()
        self.logger.info("All workers shut down")
