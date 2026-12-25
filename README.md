# EditCheck v0.2 — local media preflight

A lightweight, read-only command-line prototype for editors preparing footage before import. It inventories supported video/audio files recursively, captures metadata, detects exact duplicates by SHA-256, flags numeric filename gaps within each folder/pattern, and groups video resolution, average frame rate and audio format. Optional full decoding identifies additional stream errors. It writes a standalone, offline HTML report and machine-readable JSON.

## Requirements
- Python 3.9+ (Tkinter/Tk for the graphical interface)
- FFmpeg / ffprobe installed and available on PATH
- No Python packages or cloud accounts needed.

## Run

### Graphical app (recommended for editors)

On Windows, extract the ZIP and double-click `Launch-EditCheck.bat`. Python and FFmpeg must already be installed and on PATH. On macOS/Linux with Tk installed, run `python3 editcheck_gui.py`.

1. Choose a footage folder using Browse.
2. Choose an existing destination folder outside the footage folder.
3. Enable Full audio/video decoding if desired.
4. Click Scan footage. A status and progress bar show the file being scanned.
5. Open the HTML report. Each scan saves to a new unique subfolder.

The app works offline and makes no changes to original media. It is a source-based prototype, not a standalone executable or installer.

### Command line
Windows PowerShell: `python editcheck.py "D:\Footage" --out "D:\EditCheck-report"`

macOS/Linux: `python3 editcheck.py ~/Footage --out ~/EditCheck-report`

Add `--full-decode --timeout 600` for more intensive stream integrity checking; large files may need longer. Open the generated `report.html` in a browser. The report output must be new and outside the footage directory. The tool does not rename, move, delete, repair or upload originals.

## Important limitations
Numbering gaps are possible omissions, not confirmed missing clips; cameras can skip numbers intentionally. Mixed media settings may be intentional. Average FPS is not a variable-frame-rate detector. SHA-256 duplicates are byte-identical only; perceptually similar or differently encoded clips are not detected. Default metadata probing does not prove every frame decodes. Even full decoding cannot establish visual correctness, audio sync or absence of every corruption. Unknown media extensions are excluded; symbolic links are skipped. Report filenames may reveal private information; review a report before sharing.

## Prototype status
Six automated tests pass on Linux with Python 3.12 / FFmpeg 7.1.6, including the GUI scan-controller workflow. Three actual 1080×1920 exports passed the v0.1 full-decoding test. The native GUI was not visually tested in the headless cloud environment; a real Windows launch and folder-picker interaction remain pending. This is an early prototype with no verified outside adoption. Windows checks are defined in the repository’s Actions workflow; see its latest run for actual results. Future work: clearer review labels, optional known-shot manifest to distinguish gaps, VFR checks, and Windows onboarding.

## Tests
`python -m unittest discover -s tests -v` from this folder.

License: MIT. See LICENSE.
