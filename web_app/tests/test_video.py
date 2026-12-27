import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Import the routes without starting the capture and encoding workers.
with patch('threading.Thread.start'):
    from web_ui import app, inner_status, param


class RemoveFramesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.active = self.root / '20230119_153047'
        self.active.mkdir()
        (self.active / '00000001.jpg').write_bytes(b'frame')

        settings = patch.dict(param, capture_dir=temp.name, video_dir=temp.name)
        settings.start()
        self.addCleanup(settings.stop)
        status = patch.dict(vars(inner_status), capture_running=True,
                            capture_job_name=self.active.name,
                            capture_job_dir=str(self.active))
        status.start()
        self.addCleanup(status.stop)
        self.client = app.test_client()

    def remove(self, directory):
        return self.client.post('/encode/trigger', data={
            'trigger': 'remove', 'frames_dir': directory
        }, follow_redirects=True)

    def test_active_frames_are_kept(self):
        response = self.remove(self.active.name + ' (count: 1)')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.active.is_dir())
        self.assertEqual((self.active / '00000001.jpg').read_bytes(), b'frame')
        self.assertIn(b'Stop the capture', response.data)

    def test_can_remove_another_directory_during_capture(self):
        finished = self.root / '20230118_080000'
        finished.mkdir()
        self.remove(finished.name)
        self.assertFalse(finished.exists())
        self.assertTrue(self.active.is_dir())

    def test_can_remove_frames_after_capture_stops(self):
        inner_status.capture_running = False
        self.remove(self.active.name)
        self.assertFalse(self.active.exists())
