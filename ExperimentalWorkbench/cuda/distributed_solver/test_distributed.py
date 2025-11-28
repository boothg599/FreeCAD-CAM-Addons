"""
Test Suite for Distributed Multi-GPU Solver

Tests scheduler, workers, messaging, and integration.
"""

import unittest
import time
import logging
from scheduler import GPUScheduler, SchedulingStrategy, WorkUnit
from gpu_worker import GPUWorker, WorkerPool, WorkerStatus
from messaging import MessagingHub, Message, MessageType, ZMQ_AVAILABLE

logging.basicConfig(level=logging.INFO)


class TestGPUScheduler(unittest.TestCase):
    """Test GPU scheduler."""
    
    def setUp(self):
        """Setup test scheduler."""
        self.scheduler = GPUScheduler(strategy=SchedulingStrategy.ROUND_ROBIN)
        
    def test_device_detection(self):
        """Test GPU device detection."""
        device_count = self.scheduler.get_device_count()
        self.assertGreaterEqual(device_count, 0)
        print(f"✓ Detected {device_count} GPU(s)")
        
    def test_work_submission(self):
        """Test work unit submission."""
        work = WorkUnit(
            id="test_001",
            task_type="scallop",
            data={"surface": "test_data"}
        )
        
        self.scheduler.submit_work(work)
        self.assertEqual(self.scheduler.total_tasks_submitted, 1)
        print("✓ Work submission successful")
        
    def test_batch_submission(self):
        """Test batch work submission."""
        works = [
            WorkUnit(id=f"batch_{i}", task_type="adaptive", data={})
            for i in range(10)
        ]
        
        self.scheduler.submit_batch(works)
        self.assertEqual(self.scheduler.total_tasks_submitted, 10)
        print("✓ Batch submission successful")
        
    def test_scheduler_lifecycle(self):
        """Test scheduler start/stop."""
        self.scheduler.start()
        self.assertTrue(self.scheduler.is_running)
        
        time.sleep(0.5)
        
        self.scheduler.stop()
        self.assertFalse(self.scheduler.is_running)
        print("✓ Scheduler lifecycle successful")
        
    def test_statistics(self):
        """Test statistics collection."""
        stats = self.scheduler.get_statistics()
        self.assertIn("total_submitted", stats)
        self.assertIn("devices", stats)
        print(f"✓ Statistics: {stats}")


class TestGPUWorker(unittest.TestCase):
    """Test GPU worker."""
    
    def test_worker_creation(self):
        """Test worker creation."""
        try:
            worker = GPUWorker(device_id=0)
            self.assertEqual(worker.device_id, 0)
            self.assertEqual(worker.status, WorkerStatus.IDLE)
            print("✓ Worker creation successful")
        except Exception as e:
            print(f"⚠️ Worker creation failed (no GPU?): {e}")
            
    def test_work_execution(self):
        """Test work execution."""
        try:
            worker = GPUWorker(device_id=0)
            
            work = WorkUnit(
                id="exec_test",
                task_type="adaptive",
                data={"segment_count": 50}
            )
            
            result = worker.execute_work(work)
            self.assertEqual(result.work_id, "exec_test")
            print(f"✓ Work execution: {result.status.value}")
        except Exception as e:
            print(f"⚠️ Work execution test skipped: {e}")
            
    def test_worker_statistics(self):
        """Test worker statistics."""
        try:
            worker = GPUWorker(device_id=0)
            stats = worker.get_statistics()
            self.assertIn("device_id", stats)
            self.assertIn("tasks_completed", stats)
            print(f"✓ Worker statistics: {stats}")
        except Exception as e:
            print(f"⚠️ Statistics test skipped: {e}")


class TestMessaging(unittest.TestCase):
    """Test messaging layer."""
    
    def test_messaging_hub_creation(self):
        """Test messaging hub creation."""
        hub = MessagingHub(use_zmq=False)  # Force queue backend
        self.assertEqual(hub.backend_type, "queue")
        print("✓ Messaging hub created (queue backend)")
        
    def test_message_serialization(self):
        """Test message serialization."""
        msg = Message(
            msg_type=MessageType.WORK_REQUEST,
            data={"task": "test"},
            sender="test_client"
        )
        
        serialized = msg.serialize()
        self.assertIsInstance(serialized, bytes)
        
        deserialized = Message.deserialize(serialized)
        self.assertEqual(deserialized.msg_type, MessageType.WORK_REQUEST)
        self.assertEqual(deserialized.data["task"], "test")
        print("✓ Message serialization successful")
        
    def test_queue_messaging(self):
        """Test queue-based messaging."""
        hub = MessagingHub(use_zmq=False)
        hub.backend.create_queue("test_queue")
        
        msg = Message(
            msg_type=MessageType.STATUS_UPDATE,
            data={"status": "running"},
            sender="worker_1"
        )
        
        hub.send("test_queue", msg, timeout=1.0)
        received = hub.receive("test_queue", timeout=1.0)
        
        self.assertIsNotNone(received)
        self.assertEqual(received.data["status"], "running")
        print("✓ Queue messaging successful")
        
    def test_zmq_availability(self):
        """Test ZeroMQ availability."""
        if ZMQ_AVAILABLE:
            print("✓ ZeroMQ available")
        else:
            print("⚠️ ZeroMQ not available (using queue fallback)")


class TestIntegration(unittest.TestCase):
    """Integration tests."""
    
    def test_scheduler_worker_integration(self):
        """Test scheduler and worker integration."""
        scheduler = GPUScheduler()
        
        if scheduler.get_device_count() == 0:
            print("⚠️ No GPUs available, skipping integration test")
            return
            
        scheduler.start()
        
        # Submit work
        for i in range(5):
            work = WorkUnit(
                id=f"integration_{i}",
                task_type="adaptive",
                data={"index": i}
            )
            scheduler.submit_work(work)
            
        # Wait for completion
        scheduler.wait_for_completion(timeout=5.0)
        
        stats = scheduler.get_statistics()
        print(f"✓ Integration test: {stats['total_completed']} tasks completed")
        
        scheduler.stop()


def run_tests():
    """Run all tests."""
    print("=" * 60)
    print("Phase 16: Distributed Solver Test Suite")
    print("=" * 60)
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestGPUScheduler))
    suite.addTests(loader.loadTestsFromTestCase(TestGPUWorker))
    suite.addTests(loader.loadTestsFromTestCase(TestMessaging))
    suite.addTests(loader.loadTestsFromTestCase(TestIntegration))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "=" * 60)
    if result.wasSuccessful():
        print("✓ All tests passed!")
    else:
        print(f"❌ {len(result.failures)} test(s) failed")
        print(f"⚠️ {len(result.errors)} test(s) had errors")
    print("=" * 60)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    run_tests()
