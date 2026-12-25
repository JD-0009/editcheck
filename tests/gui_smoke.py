"""Windows/interactive desktop smoke test using only generated footage."""
import sys
import time
import tempfile
import subprocess
from pathlib import Path
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from editcheck_gui import EditCheckWindow

with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "media"; src.mkdir()
    dest = Path(tmp) / "reports"; dest.mkdir()
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=160x90:r=25","-t","0.4","-c:v","mpeg4",str(src/"clip001.mp4")], check=True)
    root = tk.Tk()
    root.withdraw()
    try:
        app = EditCheckWindow(root)
        app.src.set(str(src))
        app.dest.set(str(dest))
        app.full.set(True)
        app.scan_button.invoke()
        deadline = time.monotonic() + 60
        while app.running and time.monotonic() < deadline:
            root.update()
            time.sleep(0.05)
        assert not app.running, "GUI scan timed out"
        assert app.report_path and app.report_path.is_file(), app.summary.get()
        assert app.status.get() == "Scan complete · 1 media files", app.status.get()
        assert len(list(src.iterdir())) == 1
        print("Native GUI Scan button generated an HTML report successfully.")
    finally:
        root.destroy()
