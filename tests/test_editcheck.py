import json
import shutil
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path
import editcheck

class Tests(unittest.TestCase):
    def test_number_ranges(self):
        gaps = editcheck.sequence_gaps(["a/clip0001.mp4", "a/clip0003.mp4", "a/clip0008.mp4", "b/clip0002.mp4"])
        self.assertEqual(gaps[0]["missing_ranges"], [[2, 2], [4, 7]])
        self.assertEqual(len(gaps), 1)
    def test_rational(self):
        self.assertEqual(editcheck.rational("30000/1001"), "30000/1001")
        self.assertIsNone(editcheck.rational("0/0"))
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
    def test_real_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "media"
            root.mkdir()
            for name, size, rate in [("shot001.mp4", "160x90", "25"), ("shot003.mp4", "128x72", "30")]:
                subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"color=c=blue:s={size}:r={rate}","-t","0.4","-c:v","mpeg4",str(root/name)],check=True)
            shutil.copyfile(root/"shot001.mp4", root/"copy.mp4")
            (root/"broken.mp4").write_bytes(b"not video")
            before = {p.name: editcheck.sha256(p) for p in root.iterdir()}
            out = Path(tmp) / "report"
            subprocess.run([sys.executable, str(Path(editcheck.__file__).resolve()), str(root),"--out",str(out),"--full-decode"],check=True)
            r = json.loads((out/"report.json").read_text())
            self.assertEqual(len(r["files"]),4)
            self.assertEqual(len(r["resolution_groups"]),2)
            self.assertEqual(len(r["frame_rate_groups"]),2)
            self.assertEqual(len(r["duplicates"]),1)
            self.assertEqual(r["possible_sequence_gaps"][0]["missing_ranges"], [[2,2]])
            self.assertEqual(r["errors"][0]["path"], "broken.mp4")
            self.assertEqual(before,{p.name: editcheck.sha256(p) for p in root.iterdir()})
            self.assertIn("Full decode test", (out/"report.html").read_text())
            retry = subprocess.run([sys.executable, str(Path(editcheck.__file__).resolve()), str(root),"--out",str(root/"report")],capture_output=True)
            self.assertNotEqual(retry.returncode,0)
            self.assertFalse((root/"report").exists())

if __name__ == "__main__":
    unittest.main()
