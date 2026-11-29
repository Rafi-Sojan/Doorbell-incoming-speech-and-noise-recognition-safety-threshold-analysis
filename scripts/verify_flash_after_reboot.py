"""Verify the flash save after the board has been physically power-cycled.

Run after scripts/stream_and_save.py has saved the stream and the board has
been unplugged and reconnected:
    python scripts/verify_flash_after_reboot.py --port COM6 --baud 921600 --team 24 --open-dataset

The script regenerates the expected packed audio from team_audio.py, calls
dump("flash"), verifies exact bytes and CRC32, and displays the dataset counts.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import zlib
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Reuse the capture script's exact format, data paths, and deterministic packer.
from board_link import Board  # noqa: E402
from stream_and_save import (  # noqa: E402
    AUDIT_PATH,
    CLASSES,
    DATASET_PATH,
    make_stream_payload,
    print_info,
    print_loss_summary,
    save_audit,
)


def load_dataset_counts(path: Path) -> tuple[dict[str, int], int]:
    """Read the saved frame CSV and count rows for each known class."""
    counts: Counter[str] = Counter()
    rows = 0
    with path.open("r", newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            label = row.get("label", "")
            if label not in CLASSES:
                raise RuntimeError(f"dataset contains an unknown class label: {label!r}")
            counts[label] += 1
            rows += 1
    return dict(counts), rows


def open_dataset(path: Path) -> None:
    """Open the verified CSV in the system's associated spreadsheet application."""
    if os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]
    else:
        print(f"Open this dataset in a spreadsheet application: {path}")


def parse_args() -> argparse.Namespace:
    """Parse the serial connection and optional final dataset display."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6", help="board serial port after reconnecting")
    parser.add_argument("--baud", type=int, default=921600, help="UART baud rate (used by COM6)")
    parser.add_argument("--team", type=int, default=24, help="team number used by team_audio.py")
    parser.add_argument(
        "--open-dataset",
        action="store_true",
        help="open the verified CSV in the system's default application",
    )
    return parser.parse_args()


def verify_demo(args: argparse.Namespace) -> None:
    """Dump flash, compare it with the original input, and show class counts."""
    if not AUDIT_PATH.is_file():
        raise FileNotFoundError(
            f"capture summary not found: {AUDIT_PATH}; run scripts/stream_and_save.py first"
        )
    audit: dict[str, Any] = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    if int(audit.get("team", -1)) != args.team:
        raise RuntimeError(
            f"capture summary is for team {audit.get('team')}; verifier was given team {args.team}"
        )
    stream = audit.get("stream", {})
    if not stream.get("integrity_pass"):
        raise RuntimeError("capture summary does not report a loss-free stream; refusing to certify it")

    # Recreate the exact deterministic bytes so the test survives a fresh Python process.
    expected_payload, _clips = make_stream_payload(args.team)
    expected_bytes = len(expected_payload)
    expected_crc = zlib.crc32(expected_payload)
    if expected_bytes != int(audit.get("flash_expected_bytes", -1)):
        raise RuntimeError("regenerated payload length differs from the capture summary")
    if f"{expected_crc:08x}" != str(audit.get("flash_expected_crc32", "")):
        raise RuntimeError("regenerated payload CRC differs from the capture summary")

    board = Board(args.port, baud=args.baud, timeout=5.0)
    try:
        # INFO confirms that the board has rebooted and still reports its storage configuration.
        info = board.info()
        print_info(info, "Board INFO after physical power cycle")
        print("\nReading the saved LittleFS file with dump('flash')...", flush=True)
        dumped = board.dump("flash")
        board_crc = board.crc("flash")
    finally:
        board.close()

    host_crc = zlib.crc32(dumped)
    dump_matches = dumped == expected_payload
    crc_matches = (
        len(dumped) == expected_bytes
        and int(board_crc.get("n", -1)) == expected_bytes
        and int(board_crc.get("crc", -1)) == expected_crc
        and host_crc == expected_crc
    )
    print("\nPost-cycle flash verification")
    print(f"  dump bytes             {len(dumped):,} / {expected_bytes:,}")
    print(f"  CRC from board         {int(board_crc.get('crc', 0)):08x}")
    print(f"  CRC from host dump     {host_crc:08x}")
    print(f"  CRC matches sent bytes {crc_matches}")
    print(f"  Dump equals payload    {dump_matches}")

    if not DATASET_PATH.is_file():
        raise FileNotFoundError(f"captured dataset not found: {DATASET_PATH}")
    class_counts, dataset_rows = load_dataset_counts(DATASET_PATH)
    expected_counts = {label: 1_176 for label in CLASSES}
    dataset_matches = class_counts == expected_counts and dataset_rows == 7_056

    print_loss_summary(stream)
    print(f"\nDataset: {DATASET_PATH}")
    print(f"  Valid rows             {dataset_rows:,} / 7,056")
    print(f"  Cross-clip frames out  {audit.get('cross_clip_frames_excluded')}")
    print("  Frames per class")
    for label in CLASSES:
        print(f"    {label:10s} {class_counts.get(label, 0):,} / 1,176")
    print(f"  Dataset counts match   {dataset_matches}")

    audit["board_info_after_power_cycle"] = info
    audit["power_cycle_dump_bytes"] = len(dumped)
    audit["power_cycle_board_crc32"] = f"{int(board_crc.get('crc', 0)):08x}"
    audit["power_cycle_host_crc32"] = f"{host_crc:08x}"
    audit["power_cycle_crc_matches"] = crc_matches
    audit["power_cycle_dump_matches_payload"] = dump_matches
    audit["dataset_frames_per_class_verified"] = class_counts
    audit["dataset_rows_verified"] = dataset_rows
    audit["dataset_counts_match"] = dataset_matches
    audit["power_cycle_verification"] = "passed" if crc_matches and dump_matches and dataset_matches else "failed"
    save_audit(AUDIT_PATH, audit)
    print(f"\nUpdated run summary: {AUDIT_PATH}")

    if args.open_dataset:
        print("Opening the verified dataset for the final video view.")
        open_dataset(DATASET_PATH)
    if not (crc_matches and dump_matches and dataset_matches):
        raise RuntimeError("flash or dataset verification failed; see the run summary")


if __name__ == "__main__":
    verify_demo(parse_args())
