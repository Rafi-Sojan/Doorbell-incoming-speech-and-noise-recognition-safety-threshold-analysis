"""Capture one continuous board stream and save its audio to LittleFS.

Run before the physical power cycle, from the repository root:
    python scripts/stream_and_save.py --port COM6 --baud 921600 --clear-flash

The script streams the 144 filtered 8 kHz int8 clips as one real-time input,
stores the raw stream in PSRAM, computes board features, saves the raw bytes to
LittleFS, and writes the feature dataset and run summary. After it exits, power-
cycle the board and run scripts/verify_flash_after_reboot.py separately.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = ROOT / "tests"
DEMO_SUMMARY_DIR = ROOT / "docs" / "demo_summary"
DATASET_PATH = DEMO_SUMMARY_DIR / "video_demo_features.csv"
AUDIT_PATH = DEMO_SUMMARY_DIR / "video_demo_summary.json"

# Use the documented storage-friendly format and preserve the README feature cadence.
SAMPLE_RATE = 8_000
SCALE = 0.75
WINDOW = 240
HOP = 160
NFFT = 512
MEL_BANDS = 40
SAMPLES_PER_PACKET = 320
SPEED = 1.0
CLIP_SECONDS = 1
SAMPLES_PER_CLIP = SAMPLE_RATE * CLIP_SECONDS
WINDOWS_PER_CLIP = 1 + (SAMPLES_PER_CLIP - WINDOW) // HOP

# Make repository modules importable when this file is launched directly.
for import_path in (ROOT, TESTS_DIR):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from board_link import Board  # noqa: E402
from test_audio_analysis import pack  # noqa: E402
from team_audio import CLASSES, clip_list, get_clip  # noqa: E402


def print_info(info: dict[str, Any], label: str) -> None:
    """Print INFO fields in a readable form for the continuous video."""
    print(f"\n{label}")
    for name, value in info.items():
        shown = f"{value:,}" if isinstance(value, int) else str(value)
        print(f"  {name:16s} {shown}")


def make_stream_payload(team: int) -> tuple[bytes, list[tuple[int, str]]]:
    """Filter, resample, quantize, and concatenate the team's 144 clips."""
    clips = clip_list(team)
    # Filtering is applied inside get_clip before each clip is reduced to 8 kHz.
    clip_payloads = [
        pack(get_clip(team, clip_id, fs=SAMPLE_RATE, antialias=True), bits=8, scale=SCALE)
        for clip_id, _label in clips
    ]
    payload = b"".join(clip_payloads)
    expected_bytes = len(clips) * SAMPLES_PER_CLIP
    if len(payload) != expected_bytes:
        raise RuntimeError(f"packed payload is {len(payload)} bytes; expected {expected_bytes}")
    return payload, clips


def assess_stream(result: dict[str, Any], expected_packets: int, expected_samples: int) -> dict[str, Any]:
    """Summarize packet, sample, CRC, feature, and timing evidence from the board."""
    board_summary = result.get("board") or {}
    # The board's frames_ok includes the final END frame when why=end.
    accepted_data_packets = int(board_summary.get("frames_ok", 0)) - int(
        board_summary.get("why") == "end"
    )
    features_received = int(result["features"].shape[0])
    expected_features = int(result["expected_features"])
    compute_values = np.asarray(result["compute_us"], dtype=np.int64)
    report = {
        "why": board_summary.get("why", "missing"),
        "host_packets_sent": int(result["packets_sent"]),
        "expected_data_packets": expected_packets,
        "board_data_packets_accepted": accepted_data_packets,
        "missing_data_packets": max(0, expected_packets - accepted_data_packets),
        "board_frames_ok_including_end": int(board_summary.get("frames_ok", 0)),
        "samples_received": int(board_summary.get("samples", 0)),
        "expected_samples": expected_samples,
        "stored_bytes_in_psram": int(board_summary.get("stored", 0)),
        "expected_stored_bytes": expected_samples,
        "store_full_events": int(board_summary.get("store_full", 0)),
        "bad_crc_on_board": int(board_summary.get("bad_crc", 0)),
        "bad_crc_on_host_return": int(result["bad_crc_back"]),
        "sequence_gaps": int(board_summary.get("seq_gaps", 0)),
        "uart_errors": int(board_summary.get("uart_errors", 0)),
        "features_sent_by_board": int(board_summary.get("features", 0)),
        "features_received_by_host": features_received,
        "expected_features_for_continuous_stream": expected_features,
        "lost_features": int(result["lost_features"]),
        "board_average_compute_us": int(board_summary.get("avg_us", 0)),
        "host_calculated_average_compute_us": float(np.mean(compute_values)) if compute_values.size else None,
        "maximum_compute_us": int(np.max(compute_values)) if compute_values.size else None,
        "stream_elapsed_ms": int(board_summary.get("ms", 0)),
        "integrity_pass": False,
    }
    # Require exact counts so compact first_sample offsets remain safe for labeling.
    report["integrity_pass"] = all(
        [
            report["why"] == "end",
            report["host_packets_sent"] == expected_packets,
            report["board_data_packets_accepted"] == expected_packets,
            report["samples_received"] == expected_samples,
            report["stored_bytes_in_psram"] == expected_samples,
            report["store_full_events"] == 0,
            report["bad_crc_on_board"] == 0,
            report["bad_crc_on_host_return"] == 0,
            report["sequence_gaps"] == 0,
            report["uart_errors"] == 0,
            report["features_sent_by_board"] == expected_features,
            report["features_received_by_host"] == expected_features,
            report["lost_features"] == 0,
        ]
    )
    return report


def make_dataset_rows(
    features: np.ndarray,
    first_samples: np.ndarray,
    clips: list[tuple[int, str]],
) -> tuple[list[dict[str, Any]], int]:
    """Label valid frames by source sample position and omit clip-crossing windows."""
    rows: list[dict[str, Any]] = []
    straddling = 0
    for frame, first_value in zip(features, first_samples):
        # first_sample is a global sample offset because this is one continuous stream.
        first_sample = int(first_value)
        clip_index = first_sample // SAMPLES_PER_CLIP
        if clip_index >= len(clips):
            raise RuntimeError(f"board returned out-of-range first_sample={first_sample}")
        clip_id, label = clips[clip_index]
        clip_start = clip_index * SAMPLES_PER_CLIP
        clip_end = clip_start + SAMPLES_PER_CLIP
        if first_sample + WINDOW > clip_end:
            # These windows contain samples from two labels, so they are excluded.
            straddling += 1
            continue
        clip_offset = first_sample - clip_start
        if clip_offset % HOP:
            raise RuntimeError(f"feature start {first_sample} is not aligned to the {HOP}-sample hop")
        row: dict[str, Any] = {
            "port": "",
            "clip_id": clip_id,
            "label": label,
            "frame_index": clip_offset // HOP,
            "first_sample": first_sample,
            "clip_loss_free": True,
            "cross_clip": False,
        }
        row.update({f"mel_{band:02d}": f"{value:.9g}" for band, value in enumerate(frame)})
        rows.append(row)
    return rows, straddling


def write_dataset(path: Path, rows: list[dict[str, Any]], port: str) -> dict[str, int]:
    """Write the clean per-frame dataset and return its class counts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for row in rows:
        row["port"] = port
    fieldnames = ["port", "clip_id", "label", "frame_index", "first_sample", "clip_loss_free", "cross_clip"]
    fieldnames.extend(f"mel_{band:02d}" for band in range(MEL_BANDS))
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return dict(Counter(str(row["label"]) for row in rows))


def print_loss_summary(summary: dict[str, Any]) -> None:
    """Print the required board summary and loss counters in one block."""
    print("\nBoard stream summary and loss counts")
    for key in (
        "board_frames_ok_including_end",
        "board_data_packets_accepted",
        "expected_data_packets",
        "missing_data_packets",
        "samples_received",
        "expected_samples",
        "bad_crc_on_board",
        "bad_crc_on_host_return",
        "sequence_gaps",
        "uart_errors",
        "features_sent_by_board",
        "features_received_by_host",
        "expected_features_for_continuous_stream",
        "lost_features",
        "board_average_compute_us",
        "maximum_compute_us",
        "stream_elapsed_ms",
    ):
        print(f"  {key:42s} {summary.get(key)}")


def save_audit(path: Path, data: dict[str, Any]) -> None:
    """Write a readable JSON record of the run and verification results."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def capture_demo(args: argparse.Namespace) -> None:
    """Show board INFO, stream all clips, report counters, and save flash."""
    from time import perf_counter

    payload, clips = make_stream_payload(args.team)
    expected_samples = len(payload)
    expected_packets = (expected_samples + SAMPLES_PER_PACKET - 1) // SAMPLES_PER_PACKET
    expected_features = 1 + (expected_samples - WINDOW) // HOP
    expected_bytes_per_clip = SAMPLES_PER_CLIP
    expected_flash_bytes = len(clips) * expected_bytes_per_clip
    expected_crc = zlib.crc32(payload)

    board = Board(args.port, baud=args.baud, timeout=5.0)
    try:
        # Show PSRAM and LittleFS capacity before starting the capture, as requested.
        initial_info = board.info()
        print_info(initial_info, "Board INFO before capture")
        if int(initial_info.get("psram_size", 0)) <= 0:
            raise RuntimeError("INFO reports no PSRAM; enable OPI PSRAM before recording")
        if int(initial_info.get("fs_total", 0)) < expected_flash_bytes + 65_536:
            raise RuntimeError("LittleFS is too small for the dataset plus the safety reserve")

        current_flash = board.crc("flash")
        if int(current_flash.get("n", 0)) > 0:
            if not args.clear_flash:
                raise RuntimeError(
                    "flash already contains data; rerun with --clear-flash only if it is safe to erase"
                )
            print("Clearing the existing /rec.bin because --clear-flash was explicitly supplied.")
            board.clear_flash()
            current_flash = board.crc("flash")
        if int(current_flash.get("n", 0)) != 0:
            raise RuntimeError(f"flash was not empty after preparation: {current_flash}")
        prepared_info = board.info()
        free_flash = int(prepared_info.get("fs_total", 0)) - int(prepared_info.get("fs_used", 0))
        if free_flash < expected_flash_bytes + 65_536:
            raise RuntimeError(
                f"LittleFS has {free_flash:,} free bytes; needs {expected_flash_bytes + 65_536:,}"
            )

        print("\nVideo demonstration configuration")
        print(f"  Port/interface       {args.port} (COM6 CH343 UART when using the recommended port)")
        print(f"  Input                144 filtered 8 kHz clips, int8, S={SCALE}")
        print(f"  Speed                {SPEED}x real time")
        print(f"  Packet size          {SAMPLES_PER_PACKET} samples")
        print(f"  Features             win={WINDOW}, hop={HOP}, nfft={NFFT}, mels={MEL_BANDS}")
        print(f"  Storage              PSRAM staging, then one SAVE to LittleFS")
        print(f"  Audio duration       {expected_samples / SAMPLE_RATE:.0f} seconds")
        print(f"  Expected input       {expected_packets:,} packets, {expected_flash_bytes:,} bytes")
        print(f"  Expected feature frames for continuous stream: {expected_features:,}")
        print(f"  Expected flash CRC32  {expected_crc:08x}")

        print("\nStreaming all clips in one continuous board stream; this takes at least 144 seconds.", flush=True)
        started = perf_counter()
        result = board.stream(
            payload,
            fs=SAMPLE_RATE,
            fmt="i8",
            scale=SCALE,
            win=WINDOW,
            hop=HOP,
            nfft=NFFT,
            mels=MEL_BANDS,
            mfcc=0,
            feat=True,
            store="psram",
            max_bytes=expected_flash_bytes,
            speed=SPEED,
            samples_per_packet=SAMPLES_PER_PACKET,
        )
        host_stream_seconds = perf_counter() - started
        summary = assess_stream(result, expected_packets, expected_samples)
        summary["host_elapsed_seconds"] = host_stream_seconds
        summary["cross_clip_feature_frames"] = None
        summary["valid_dataset_feature_frames"] = None
        summary["flash_expected_bytes"] = expected_flash_bytes
        summary["flash_expected_crc32"] = f"{expected_crc:08x}"
        print_loss_summary(summary)
        if not summary["integrity_pass"]:
            save_audit(AUDIT_PATH, {"stream": summary, "flash_verified": False})
            raise RuntimeError(
                f"stream integrity failed; no labels or flash save were accepted. Audit: {AUDIT_PATH}"
            )

        # Persist the complete packed input immediately after the board summary.
        print("\nSending SAVE to append the complete PSRAM recording to LittleFS...", flush=True)
        saved = board.save(timeout=90.0)
        print(
            f"SAVE result: appended={saved.get('n')} total={saved.get('total')} "
            f"append_crc32={int(saved.get('crc', 0)):08x}"
        )
        if int(saved.get("n", -1)) != expected_flash_bytes or int(saved.get("total", -1)) != expected_flash_bytes:
            raise RuntimeError(f"SAVE reported an unexpected byte count: {saved}")

        # Drop the 143 windows that overlap two adjacent clips; keep 49 clean frames per clip.
        rows, cross_clip_count = make_dataset_rows(result["features"], result["first_sample"], clips)
        class_counts = write_dataset(DATASET_PATH, rows, args.port)
        summary["cross_clip_feature_frames"] = cross_clip_count
        summary["valid_dataset_feature_frames"] = len(rows)
        summary["frames_per_class"] = class_counts
        expected_class_counts = {label: len(clips) // len(CLASSES) * WINDOWS_PER_CLIP for label in CLASSES}
        if class_counts != expected_class_counts or cross_clip_count != len(clips) - 1:
            save_audit(AUDIT_PATH, {"stream": summary, "flash_verified": False})
            raise RuntimeError(
                f"dataset frame counts differ from expectation; got {class_counts}, "
                f"expected {expected_class_counts}; crossing frames={cross_clip_count}"
            )

    finally:
        # Release the serial handle so the operator can physically power-cycle the board.
        board.close()

    audit = {
        "port": args.port,
        "interface": "CH343 USB-to-UART" if args.port.upper() == "COM6" else "configured serial port",
        "team": args.team,
        "settings": {
            "sample_rate_hz": SAMPLE_RATE,
            "antialias": True,
            "format": "int8",
            "scale": SCALE,
            "speed_multiplier": SPEED,
            "samples_per_packet": SAMPLES_PER_PACKET,
            "window_samples": WINDOW,
            "hop_samples": HOP,
            "nfft": NFFT,
            "mel_bands": MEL_BANDS,
            "storage_staging": "psram",
        },
        "board_info_before": initial_info,
        "board_info_before_stream": prepared_info,
        "stream": summary,
        "save": saved,
        "power_cycle_verification": "pending",
        "dataset_path": str(DATASET_PATH.relative_to(ROOT)),
        "dataset_frames_per_class": class_counts,
        "dataset_rows": len(rows),
        "cross_clip_frames_excluded": cross_clip_count,
        "flash_expected_bytes": expected_flash_bytes,
        "flash_expected_crc32": f"{expected_crc:08x}",
    }
    save_audit(AUDIT_PATH, audit)
    print(f"\nRun summary written: {AUDIT_PATH}")
    print(f"Dataset written: {DATASET_PATH}")
    print(f"Valid feature rows: {len(rows):,}; excluded clip-crossing frames: {cross_clip_count}")
    print("Frames per class:")
    for label in CLASSES:
        print(f"  {label:10s} {class_counts.get(label, 0):,}")
    print("\nCapture is complete. Power-cycle the board, then run:")
    print(f"  python scripts/verify_flash_after_reboot.py --port {args.port} --baud {args.baud} --team {args.team} --open-dataset")


def parse_args() -> argparse.Namespace:
    """Parse the capture port and explicit flash-erasure safeguard."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6", help="board serial port (recommended: COM6)")
    parser.add_argument("--baud", type=int, default=921600, help="UART baud rate (used by COM6)")
    parser.add_argument("--team", type=int, default=24, help="team number used by team_audio.py")
    parser.add_argument(
        "--clear-flash",
        action="store_true",
        help="explicitly erase an existing /rec.bin before this new recording",
    )
    return parser.parse_args()


if __name__ == "__main__":
    capture_demo(parse_args())
