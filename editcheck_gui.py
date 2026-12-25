#!/usr/bin/env python3
"""Local desktop interface for EditCheck; requires Python Tk."""
import datetime
import queue
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import webbrowser
from uuid import uuid4
from editcheck import scan, write_report

def run_job(source, destination, full_decode, emit):
    """Run the same workflow as the GUI Scan button, without any UI dependency."""
    try:
        source, destination = Path(source).resolve(), Path(destination).resolve()
        if not source.is_dir():
            raise ValueError("Choose an existing footage folder.")
        if not destination.is_dir():
            raise ValueError("Choose an existing report parent folder.")
        if destination == source or source in destination.parents:
            raise ValueError("Choose a report folder outside the source footage.")
        if not shutil.which("ffprobe") or (full_decode and not shutil.which("ffmpeg")):
            raise ValueError("FFmpeg is required. Install FFmpeg and add ffprobe and ffmpeg to PATH, then reopen EditCheck.")
        out = destination / ("EditCheck-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6])
        report = scan(source, timeout=600, full_decode=full_decode,
                      progress=lambda i, n, name: emit(("progress", i, n, name)))
        path = write_report(report, source, out)
        emit(("done", path, report))
    except Exception as exc:
        emit(("error", str(exc)))

class EditCheckWindow:
    def __init__(self, root):
        self.root = root
        root.title("EditCheck — Media Preflight")
        root.minsize(660, 520)
        root.geometry("760x570")
        self.events = queue.Queue()
        self.running = False
        self.report_path = None
        self.src = tk.StringVar()
        self.dest = tk.StringVar(value=str(Path.home()))
        self.full = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Choose a footage folder to begin.")
        self.summary = tk.StringVar(value="The originals remain untouched.")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background="#f4f6fa")
        style.configure("TLabel", background="#f4f6fa", foreground="#202b3c", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 26, "bold"))
        style.configure("Sub.TLabel", foreground="#53647b", font=("Segoe UI", 10))
        style.configure("Accent.TButton", background="#1558c4", foreground="#ffffff", padding=11, font=("Segoe UI", 11, "bold"))
        style.map("Accent.TButton", background=[("disabled", "#8498b8"), ("active", "#0d47ac")])
        frame = ttk.Frame(root, padding=26)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text="EDITCHECK  /  v0.2", style="Sub.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, text="Media preflight", style="Title.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4,3))
        ttk.Label(frame,text="Check your footage before importing it into your editor.",style="Sub.TLabel").grid(row=2,column=0,columnspan=2,sticky="w",pady=(0,22))
        self.controls = []
        for row, title, var in [(3, "01  Footage folder", self.src),(5, "02  Where to save reports", self.dest)]:
            ttk.Label(frame,text=title).grid(row=row,column=0,columnspan=2,sticky="w")
            entry = ttk.Entry(frame,textvariable=var)
            entry.grid(row=row+1,column=0,sticky="ew",pady=(6,14))
            button = ttk.Button(frame,text="Browse…",command=lambda v=var:self.pick(v))
            button.grid(row=row+1,column=1,sticky="e",padx=(8,0),pady=(6,14))
            self.controls.extend((entry,button))
        check = ttk.Checkbutton(frame,text="Full audio/video decoding (slower, detects more stream errors)",variable=self.full)
        check.grid(row=7,column=0,columnspan=2,sticky="w",pady=(4,14))
        self.controls.append(check)
        self.scan_button = ttk.Button(frame,text="Scan footage",style="Accent.TButton",command=self.start)
        self.scan_button.grid(row=8,column=0,columnspan=2,sticky="ew")
        self.bar = ttk.Progressbar(frame,mode="determinate",maximum=1)
        self.bar.grid(row=9,column=0,columnspan=2,sticky="ew",pady=(20,6))
        ttk.Label(frame,textvariable=self.status,wraplength=650).grid(row=10,column=0,columnspan=2,sticky="w")
        ttk.Label(frame,textvariable=self.summary,wraplength=650,style="Sub.TLabel").grid(row=11,column=0,columnspan=2,sticky="w",pady=(8,12))
        self.open_button = ttk.Button(frame,text="Open HTML report",command=self.open_report,state="disabled")
        self.open_button.grid(row=12,column=0,columnspan=2,sticky="w")
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(100,self.poll)

    def pick(self, var):
        folder = filedialog.askdirectory(parent=self.root, mustexist=True)
        if folder:
            var.set(folder)

    def start(self):
        if self.running:
            return
        if not self.src.get().strip() or not self.dest.get().strip():
            messagebox.showerror("EditCheck","Select both folders.",parent=self.root)
            return
        self.running = True
        self.report_path = None
        self.open_button.configure(state="disabled")
        self.scan_button.configure(state="disabled")
        for control in self.controls:
            control.configure(state="disabled")
        self.bar.configure(value=0, maximum=1)
        self.status.set("Preparing scan…")
        self.summary.set("Working locally; no originals will be modified.")
        threading.Thread(target=run_job,args=(self.src.get(),self.dest.get(),self.full.get(),self.events.put),daemon=True).start()

    def finish(self):
        self.running = False
        self.scan_button.configure(state="normal")
        for control in self.controls:
            control.configure(state="normal")

    def poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    _, i, n, name = event
                    self.bar.configure(maximum=n,value=i-1)
                    self.status.set(f"File {i}/{n}: {name}")
                elif event[0] == "error":
                    self.finish()
                    self.status.set("Scan could not complete.")
                    self.summary.set(event[1])
                elif event[0] == "done":
                    _, self.report_path, report = event
                    self.finish()
                    self.bar.configure(maximum=max(1,len(report["files"])),value=max(1,len(report["files"])))
                    self.status.set(f"Scan complete · {len(report['files'])} media files")
                    self.summary.set(f"{len(report['errors'])} read/decode issues · {len(report['duplicates'])} exact duplicate groups · {len(report['possible_sequence_gaps'])} potential number-gap groups")
                    self.open_button.configure(state="normal")
        except queue.Empty:
            pass
        self.root.after(100,self.poll)

    def open_report(self):
        if self.report_path and not webbrowser.open(self.report_path.as_uri()):
            messagebox.showinfo("Report saved",str(self.report_path),parent=self.root)

    def close(self):
        if self.running:
            messagebox.showinfo("Scan running","Please wait for the current scan to finish.",parent=self.root)
        else:
            self.root.destroy()

def main():
    root = tk.Tk()
    EditCheckWindow(root)
    root.mainloop()

if __name__ == "__main__":
    main()
