import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from editcheck_gui import run_job

class GuiWorkflowTests(unittest.TestCase):
    @patch("editcheck_gui.shutil.which", return_value="ffmpeg")
    def test_button_workflow(self, _which):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "source"
            dest = Path(d) / "reports"
            source.mkdir()
            dest.mkdir()
            events = []
            run_job(source,dest,False,events.append)
            self.assertEqual(events[-1][0],"done")
            report = events[-1][1]
            self.assertTrue(report.is_file())
            self.assertTrue((report.parent/"report.json").is_file())
            self.assertEqual(events[-1][2]["files"],[])
            self.assertEqual(list(source.iterdir()),[])
    @patch("editcheck_gui.shutil.which", return_value=None)
    def test_dependency_error(self, _which):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"source"; source.mkdir()
            dest = Path(d)/"reports"; dest.mkdir()
            events=[]
            run_job(source,dest,True,events.append)
            self.assertEqual(events[-1][0],"error")
            self.assertIn("FFmpeg",events[-1][1])
            self.assertEqual(list(dest.iterdir()),[])
    def test_source_protection(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)
            dest = source/"reports"; dest.mkdir()
            events=[]
            run_job(source,dest,False,events.append)
            self.assertEqual(events[-1][0],"error")
            self.assertIn("outside",events[-1][1])

if __name__ == "__main__":
    unittest.main()
