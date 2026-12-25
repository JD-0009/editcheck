#!/usr/bin/env python3
"""EditCheck: a read-only footage preflight report."""
import argparse
import collections
import hashlib
import html
import json
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

MEDIA = {".mp4", ".mov", ".mxf", ".mkv", ".avi", ".m4v", ".webm", ".mts", ".m2ts", ".wav", ".mp3", ".m4a", ".aac", ".flac", ".aif", ".aiff"}

def rational(value):
    try:
        return str(Fraction(value))
    except (ValueError, TypeError, ZeroDivisionError):
        return None

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def probe(path, timeout):
    cmd = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise ValueError(result.stderr.strip()[:500] or "ffprobe failed")
    info = json.loads(result.stdout)
    video = [s for s in info.get("streams", []) if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    audio = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not video and not audio:
        raise ValueError("No video or audio stream")
    return {"duration_seconds": info.get("format", {}).get("duration"),
            "video": [{"width": s.get("width"), "height": s.get("height"), "fps": rational(s.get("avg_frame_rate")), "codec": s.get("codec_name")} for s in video],
            "audio": [{"sample_rate": s.get("sample_rate"), "channels": s.get("channels"), "codec": s.get("codec_name")} for s in audio]}

def decode(path, timeout):
    result = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v?", "-map", "0:a?", "-f", "null", "-"], capture_output=True, text=True, timeout=timeout)
    return result.stderr.strip()[:500] if result.returncode else None

def sequence_gaps(paths):
    groups = collections.defaultdict(set)
    for path in paths:
        p = Path(path)
        match = re.fullmatch(r"(.*?)(\d+)([^\d]*)", p.stem)
        if match:
            prefix, number, suffix = match.groups()
            groups[(str(p.parent), prefix, suffix, p.suffix.lower())].add(int(number))
    gaps = []
    for (parent, prefix, suffix, ext), nums in sorted(groups.items()):
        values = sorted(nums)
        ranges = [[a + 1, b - 1] for a, b in zip(values, values[1:]) if b - a > 1]
        if ranges:
            gaps.append({"directory": parent, "pattern": f"{prefix}[number]{suffix}{ext}", "missing_ranges": ranges})
    return gaps

def scan(root, timeout=30, full_decode=False, progress=None):
    files, errors, hashes = [], [], collections.defaultdict(list)
    candidates = [p for p in sorted(root.rglob("*"), key=lambda x: str(x).casefold()) if not p.is_symlink() and p.is_file() and p.suffix.lower() in MEDIA]
    for index, p in enumerate(candidates, 1):
        name = p.relative_to(root).as_posix()
        if progress:
            progress(index, len(candidates), name)
        row = {"path": name}
        try:
            row["size_bytes"] = p.stat().st_size
            row["sha256"] = sha256(p)
            hashes[row["sha256"]].append(name)
        except OSError as e:
            errors.append({"path": name, "stage": "read", "detail": str(e)})
        try:
            row.update(probe(p, timeout))
        except (ValueError, OSError, subprocess.TimeoutExpired) as e:
            errors.append({"path": name, "stage": "probe", "detail": str(e)})
        else:
            if full_decode:
                try:
                    err = decode(p, timeout)
                    if err:
                        errors.append({"path": name, "stage": "decode", "detail": err})
                except (OSError, subprocess.TimeoutExpired) as e:
                    errors.append({"path": name, "stage": "decode", "detail": str(e)})
        files.append(row)
    resolution, fps, audio = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for f in files:
        for v in f.get("video", []):
            resolution[f"{v['width']}x{v['height']}"].append(f["path"])
            fps[v["fps"] or "unknown"].append(f["path"])
        for a in f.get("audio", []):
            audio[f"{a['sample_rate']} Hz / {a['channels']} channel(s)"].append(f["path"])
    return {"schema_version": 1, "decode_test_enabled": full_decode, "files": files,
            "errors": errors, "duplicates": [group for group in hashes.values() if len(group) > 1],
            "possible_sequence_gaps": sequence_gaps(f["path"] for f in files),
            "resolution_groups": dict(resolution), "frame_rate_groups": dict(fps), "audio_groups": dict(audio)}

def make_html(report):
    e = lambda x: html.escape(str(x), quote=True)
    files = report["files"]
    rows = "".join("<tr>" + "".join(f"<td>{e(v)}</td>" for v in [f["path"], f.get("duration_seconds", "—"),
        ", ".join(f"{v['width']}×{v['height']} · {v['fps']} fps" for v in f.get("video", [])) or "—",
        ", ".join(f"{a['sample_rate']} Hz · {a['channels']} ch" for a in f.get("audio", [])) or "—",
        f.get("size_bytes", "—")]) + "</tr>" for f in files)
    sections = []
    for title, key in [("Read / decode issues", "errors"), ("Exact duplicates", "duplicates"), ("Possible numbering gaps", "possible_sequence_gaps"), ("Resolution groups", "resolution_groups"), ("Frame-rate groups", "frame_rate_groups"), ("Audio groups", "audio_groups")]:
        value = report[key]
        sections.append(f"<section><h2>{e(title)}</h2><pre>{e(json.dumps(value, indent=2, ensure_ascii=False)) if value else 'None found'}</pre></section>")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EditCheck report</title>
<style>body{{margin:0;background:#f4f5f8;color:#182135;font:16px/1.5 system-ui,sans-serif}}main{{max-width:1000px;margin:0 auto;padding:24px}}h1{{margin:0;font-size:42px}}.cards{{display:flex;flex-wrap:wrap;gap:12px;margin:24px 0}}.card,section{{background:white;border:1px solid #dddfea;border-radius:10px;padding:16px;overflow:auto}}.card b{{display:block;font-size:30px}}section{{margin:12px 0}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.5 monospace}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px;border-bottom:1px solid #dddfea;text-align:left}}small{{color:#505a6c}}</style>
<main><small>EDITCHECK · v0.2 / MEDIA PREFLIGHT</small><h1>Scan report</h1><p>Read-only inspection. Number gaps and mixed formats are review cues, not proof that a clip is missing or unusable.</p>
<div class="cards"><div class="card"><b>{len(files)}</b>Media files</div><div class="card"><b>{len(report['errors'])}</b>Read/decode issues</div><div class="card"><b>{len(report['duplicates'])}</b>Duplicate groups</div><div class="card"><b>{len(report['possible_sequence_gaps'])}</b>Number-gap groups</div></div>
<p>Full decode test: <strong>{'enabled' if report['decode_test_enabled'] else 'not run — metadata only'}</strong>.</p>
<section><h2>Inventory</h2><table><thead><tr><th>File</th><th>Duration (s)</th><th>Video</th><th>Audio</th><th>Bytes</th></tr></thead><tbody>{rows}</tbody></table></section>{''.join(sections)}</main></html>"""

def write_report(report, root, out):
    root, out = root.resolve(), out.resolve()
    if out == root or root in out.parents:
        raise ValueError("Report directory must be outside source footage")
    out.mkdir(parents=True, exist_ok=False)
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "report.html").write_text(make_html(report), encoding="utf-8")
    return out / "report.html"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder of original footage")
    parser.add_argument("--out", required=True, type=Path, help="New report directory outside the footage folder")
    parser.add_argument("--timeout", type=int, default=60, help="Per-file FFmpeg/ffprobe timeout in seconds")
    parser.add_argument("--full-decode", action="store_true", help="Decode video/audio streams to catch more errors (slower)")
    args = parser.parse_args()
    root, out = args.folder.resolve(), args.out.resolve()
    if not root.is_dir():
        parser.error("folder must be an existing directory")
    if out == root or root in out.parents:
        parser.error("report directory must be outside source footage")
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    if not shutil.which("ffprobe") or (args.full_decode and not shutil.which("ffmpeg")):
        parser.error("Install FFmpeg and add its binaries to PATH")
    if out.exists():
        parser.error("report directory already exists; select a new destination")
    report = scan(root, args.timeout, args.full_decode)
    write_report(report, root, out)
    print(f"Scanned {len(report['files'])} files; {len(report['errors'])} read/decode issues. Open {out / 'report.html'}")

if __name__ == "__main__":
    main()
