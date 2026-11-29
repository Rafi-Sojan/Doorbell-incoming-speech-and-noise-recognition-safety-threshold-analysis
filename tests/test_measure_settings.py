"""Capture Mission 5 board features for the alternate input settings.

Run this measurement script with the ESP32-S3 connected on COM6:
    python tests/test_measure_settings.py --port COM6
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import numpy as np

from board_link import Board
from team_audio import CLASSES, clip_list, get_clip
from test_audio_analysis import pack


DATA_DIR = ROOT / "docs" / "mission5" / "data"
FS_16K = 16_000
FS_8K = 8_000
NFFT = 512
MELS = 40
SAMPLES_PER_PACKET = 320
PORT_NAMES = {
    "COM6": "CH343 USB-to-UART bridge",
    "COM7": "ESP32-S3 native USB CDC",
}

# Each record separates the actual board input from the laptop comparison signal.
SETTINGS: dict[str, dict[str, Any]] = {
    "int8_s1_16k_filtered": {
        "fs": FS_16K, "fmt": "i8", "scale": 1.0,
        "input_antialias": True, "reference_antialias": True,
    },
    "int8_s0.5_16k_filtered": {
        "fs": FS_16K, "fmt": "i8", "scale": 0.5,
        "input_antialias": True, "reference_antialias": True,
    },
    "int16_s1_8k_unfiltered": {
        "fs": FS_8K, "fmt": "i16", "scale": 1.0,
        "input_antialias": False, "reference_antialias": True,
    },
}

FEATURE_FIELDS = [f"mel_{band:02d}" for band in range(MELS)]
BOARD_FIELDS = [
    "capture_id", "port", "port_interface", "setting", "format", "scale",
    "sample_rate_hz", "input_antialias", "clip_id", "label", "frame_index",
    "first_sample", *FEATURE_FIELDS,
]
AUDIT_FIELDS = [
    "capture_id", "port", "port_interface", "setting", "attempt", "clip_id",
    "label", "format", "scale", "sample_rate_hz", "input_antialias",
    "expected_packets", "packets_sent", "board_frames_ok", "board_data_frames_received",
    "board_seq_gaps", "board_bad_crc", "return_bad_crc", "expected_samples",
    "board_samples", "expected_features", "received_features", "lost_features",
    "board_reason", "loss_free", "capture_error",
]


def append_csv_row(path: Path, fieldnames: list[str], row: dict[str, object]) -> None:
    """Append and flush one row so a long capture retains completed clips."""
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        if needs_header:
            writer.writeheader()
        writer.writerow(row)
        destination.flush()


def expected_frames(sample_count: int, win: int, hop: int) -> int:
    """Count complete windows using the assignment's no-padding frame rule."""
    return 0 if sample_count < win else 1 + (sample_count - win) // hop


def measure_setting(
    board: Board,
    port: str,
    team: int,
    setting_name: str,
    setting: dict[str, Any],
    capture_id: str,
) -> None:
    """Stream all clips for one configuration and persist features and audit counts."""
    fs = int(setting["fs"])
    win = round(fs * 0.030)
    hop = round(fs * 0.020)
    fmt = str(setting["fmt"])
    scale = float(setting["scale"])
    antialias = bool(setting["input_antialias"])
    bits = 8 if fmt == "i8" else 16
    output_path = DATA_DIR / "board_features.csv"
    audit_path = DATA_DIR / "capture_audit.csv"

    for completed, (clip_id, label) in enumerate(clip_list(team), start=1):
        # Materialize the exact input condition before quantizing it for the board.
        samples = get_clip(team, clip_id, fs=fs, antialias=antialias)
        payload = pack(samples, bits=bits, scale=scale)
        expected_packet_count = math.ceil(len(samples) / SAMPLES_PER_PACKET)
        expected_feature_count = expected_frames(len(samples), win, hop)
        result: dict[str, Any] = {}
        capture_error = ""

        try:
            # Keep each clip in a separate stream so counters and labels restart at its boundary.
            result = board.stream(
                payload,
                fs=fs,
                fmt=fmt,
                scale=scale,
                win=win,
                hop=hop,
                nfft=NFFT,
                mels=MELS,
                mfcc=0,
                feat=True,
                store="none",
                speed=1.0,
                samples_per_packet=SAMPLES_PER_PACKET,
            )
        except Exception as error:  # Keep a failed attempt visible in the audit CSV.
            capture_error = f"{type(error).__name__}: {error}"

        summary = result.get("board") or {}
        features = np.asarray(result.get("features", np.empty((0, MELS))))
        first_samples = np.asarray(result.get("first_sample", []), dtype=np.int64)
        received_frames = int(features.shape[0]) if features.ndim == 2 else 0
        reason = str(summary.get("why", "capture_error" if capture_error else ""))
        data_frames = int(summary.get("frames_ok", 0) or 0)
        if reason == "end":
            data_frames = max(0, data_frames - 1)  # The valid-frame counter includes END.
        loss_free = bool(
            not capture_error
            and result.get("packets_sent") == expected_packet_count
            and data_frames == expected_packet_count
            and int(summary.get("seq_gaps", 0) or 0) == 0
            and int(summary.get("bad_crc", 0) or 0) == 0
            and int(result.get("bad_crc_back", 0) or 0) == 0
            and int(summary.get("samples", 0) or 0) == len(samples)
            and received_frames == expected_feature_count
            and int(result.get("lost_features", 0) or 0) == 0
            and reason == "end"
        )

        # Persist all returned frames, including partial captures flagged by the audit row.
        if features.ndim == 2:
            for row_index, vector in enumerate(features):
                first_sample = int(first_samples[row_index])
                frame_index = first_sample // hop
                board_row: dict[str, object] = {
                    "capture_id": capture_id,
                    "port": port,
                    "port_interface": PORT_NAMES.get(port.upper(), "interface not identified"),
                    "setting": setting_name,
                    "format": fmt,
                    "scale": scale,
                    "sample_rate_hz": fs,
                    "input_antialias": antialias,
                    "clip_id": clip_id,
                    "label": label,
                    "frame_index": frame_index,
                    "first_sample": first_sample,
                }
                board_row.update({field: float(vector[index]) for index, field in enumerate(FEATURE_FIELDS)})
                append_csv_row(output_path, BOARD_FIELDS, board_row)

        # Store failed attempts as well as successes; counters are kept as separate evidence.
        append_csv_row(
            audit_path,
            AUDIT_FIELDS,
            {
                "capture_id": capture_id,
                "port": port,
                "port_interface": PORT_NAMES.get(port.upper(), "interface not identified"),
                "setting": setting_name,
                "attempt": 1,
                "clip_id": clip_id,
                "label": label,
                "format": fmt,
                "scale": scale,
                "sample_rate_hz": fs,
                "input_antialias": antialias,
                "expected_packets": expected_packet_count,
                "packets_sent": result.get("packets_sent", ""),
                "board_frames_ok": summary.get("frames_ok", ""),
                "board_data_frames_received": data_frames,
                "board_seq_gaps": summary.get("seq_gaps", ""),
                "board_bad_crc": summary.get("bad_crc", ""),
                "return_bad_crc": result.get("bad_crc_back", ""),
                "expected_samples": len(samples),
                "board_samples": summary.get("samples", ""),
                "expected_features": expected_feature_count,
                "received_features": received_frames,
                "lost_features": result.get("lost_features", ""),
                "board_reason": reason,
                "loss_free": loss_free,
                "capture_error": capture_error,
            },
        )
        print(
            f"{setting_name}: {completed}/{len(CLASSES) * 24} clip {clip_id} "
            f"({label}), features={received_frames}/{expected_feature_count}, "
            f"loss_free={loss_free}",
            flush=True,
        )


def main() -> None:
    """Capture each selected setting at real time over one serial interface."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6", help="board port (default: COM6)")
    parser.add_argument("--baud", type=int, default=921_600)
    parser.add_argument("--team", type=int, default=24)
    parser.add_argument("--settings", nargs="+", choices=SETTINGS, default=list(SETTINGS))
    args = parser.parse_args()
    if args.team < 1 or args.team > 99:
        parser.error("--team must be between 1 and 99")

    capture_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    board = Board(args.port, baud=args.baud, timeout=5.0)
    try:
        # INFO confirms the selected port and board are responding before the long run begins.
        print(f"Connected on {args.port}: {board.info()}", flush=True)
        for setting_name in args.settings:
            print(f"Starting {setting_name}; capture_id={capture_id}", flush=True)
            measure_setting(
                board,
                args.port,
                args.team,
                setting_name,
                SETTINGS[setting_name],
                capture_id,
            )
    finally:
        board.close()


if __name__ == "__main__":
    main()
