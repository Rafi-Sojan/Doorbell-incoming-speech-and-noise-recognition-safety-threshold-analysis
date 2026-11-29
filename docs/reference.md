# Terminal Run Reference

This guide covers the Windows PowerShell commands for the 144-clip board demo.
Run commands from the project root, the folder containing `README.md`.

## 1. Prepare Python

Create and activate the project environment if it does not already exist, then
install the dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For later terminal sessions, only activate the existing environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

## 2. Find and check the board port

Connect the board through its COM/UART port, then list available serial ports
and query the board. The current demo uses COM6:

```powershell
python board_link.py ports
python board_link.py --port COM6 info
```

If Windows assigned a different port, replace `COM6` in the commands below.
Close any serial monitor or other program using that port before running the
scripts.

## 3. Capture and save the 144 clips

Run this while the board is connected. The capture runs at real time and takes
at least 144 seconds:

```powershell
python scripts/stream_and_save.py --port COM6 --baud 921600 --team 24 --clear-flash
```

**Flash-erasure safeguard:** `--clear-flash` explicitly erases an existing
`/rec.bin` before recording. Use it only when replacing the previous recording
is intended. If flash is already empty, omit the option:

```powershell
python scripts/stream_and_save.py --port COM6 --baud 921600 --team 24
```

The script prints board memory information, stream counters, loss counts,
feature timing, `SAVE` results, and per-class dataset counts. It writes:

- `docs/demo_summary/video_demo_features.csv`
- `docs/demo_summary/video_demo_summary.json`

## 4. Verify flash after a physical power cycle

After capture completes, unplug the board, reconnect it, and run the separate
verification command:

```powershell
python scripts/verify_flash_after_reboot.py --port COM6 --baud 921600 --team 24 --open-dataset
```

The verifier runs `dump("flash")`, compares the dumped bytes and CRC32 with the
expected recording, checks the dataset's total and per-class frame counts, and
updates the JSON summary. `--open-dataset` opens the verified CSV in its
associated application. Omit that option to keep the run entirely in the
terminal.

## Handy commands

Show script options or check audio preview generation:

```powershell
python scripts/stream_and_save.py --help
python scripts/verify_flash_after_reboot.py --help
python team_audio.py 24
```

The capture and verification profiles, measured results, and instructor video
requirements are documented in [the commitment memo](commitment_memo.md).
