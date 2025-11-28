"""
Live SDF streaming bridge connecting Phase 13 GPU engine to Phase 14 viewer.
Supports real-time toolpath simulation with continuous SDF updates.
"""

import threading
import time
import numpy as np


class SDFLiveRunner:
    """
    Manages live SDF streaming from GPU engine to viewer widget.
    Runs toolpath simulation in background thread with periodic updates.
    """
    
    def __init__(self, engine, viewer, update_rate=30):
        """
        Args:
            engine: SDFEngineGPU instance from Phase 13
            viewer: SDFViewer widget from Phase 14
            update_rate: Updates per second (default: 30 Hz)
        """
        self.engine = engine
        self.viewer = viewer
        self.update_rate = update_rate
        self.running = False
        self.thread = None
        
    def start(self, toolpath, cutter):
        """
        Start live simulation with given toolpath and cutter.
        
        Args:
            toolpath: List of (position, direction) tuples
            cutter: SDF cutter function from sdf_tool_models
        """
        if self.running:
            print("⚠️ Already running, stop first")
            return
            
        self.running = True
        self.thread = threading.Thread(
            target=self._run_simulation,
            args=(toolpath, cutter),
            daemon=True
        )
        self.thread.start()
        print(f"✓ Live SDF streaming started ({self.update_rate} Hz)")
        
    def _run_simulation(self, toolpath, cutter):
        """Background thread for toolpath simulation."""
        frame_time = 1.0 / self.update_rate
        
        for i, (pos, direction) in enumerate(toolpath):
            if not self.running:
                break
                
            start_time = time.time()
            
            # Apply tool step
            self.engine.step_tool(pos, direction, cutter)
            
            # Download SDF and update viewer
            sdf = self.engine.download()
            self.viewer.update_sdf(sdf)
            
            # Maintain frame rate
            elapsed = time.time() - start_time
            sleep_time = max(0, frame_time - elapsed)
            time.sleep(sleep_time)
            
            if (i + 1) % 10 == 0:
                volume = self.engine.get_volume()
                print(f"  Step {i+1}/{len(toolpath)}, Volume: {volume:.2f} mm³")
                
        print("✓ Simulation complete")
        self.running = False
        
    def stop(self):
        """Stop live simulation."""
        self.running = False
        if self.thread is not None:
            self.thread.join(timeout=2.0)
        print("✓ Live SDF streaming stopped")
        
    def is_running(self):
        """Check if simulation is currently running."""
        return self.running


class SDFSnapshotRecorder:
    """
    Records SDF snapshots during simulation for playback or analysis.
    """
    
    def __init__(self, engine):
        self.engine = engine
        self.snapshots = []
        
    def record(self, toolpath, cutter):
        """
        Record SDF snapshots for entire toolpath.
        
        Args:
            toolpath: List of (position, direction) tuples
            cutter: SDF cutter function
            
        Returns:
            List of SDF arrays
        """
        self.snapshots = []
        
        for i, (pos, direction) in enumerate(toolpath):
            self.engine.step_tool(pos, direction, cutter)
            sdf = self.engine.download()
            self.snapshots.append(sdf.copy())
            
            if (i + 1) % 10 == 0:
                print(f"  Recorded {i+1}/{len(toolpath)} snapshots")
                
        print(f"✓ Recorded {len(self.snapshots)} SDF snapshots")
        return self.snapshots
        
    def playback(self, viewer, fps=30):
        """
        Playback recorded snapshots to viewer.
        
        Args:
            viewer: SDFViewer widget
            fps: Playback frame rate
        """
        if not self.snapshots:
            print("⚠️ No snapshots to playback")
            return
            
        frame_time = 1.0 / fps
        
        for i, sdf in enumerate(self.snapshots):
            start_time = time.time()
            
            viewer.update_sdf(sdf)
            
            elapsed = time.time() - start_time
            sleep_time = max(0, frame_time - elapsed)
            time.sleep(sleep_time)
            
        print("✓ Playback complete")
        
    def save(self, filepath):
        """Save snapshots to disk."""
        np.savez_compressed(filepath, *self.snapshots)
        print(f"✓ Saved {len(self.snapshots)} snapshots to {filepath}")
        
    def load(self, filepath):
        """Load snapshots from disk."""
        data = np.load(filepath)
        self.snapshots = [data[f'arr_{i}'] for i in range(len(data.files))]
        print(f"✓ Loaded {len(self.snapshots)} snapshots from {filepath}")
        return self.snapshots
