"""Collect reproducible ESP32-S3 feature, transport, and speed measurements."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from board_link import Board
from team_audio import CLASSES, clip_list, get_clip
from test_audio_analysis import pack, unpack
from test_feature_extraction import features


MISSION_DATA_DIR = ROOT / "docs" / "mission3" / "data"
PORT_NAMES = {
    "COM6": "CH343 USB-to-UART bridge",
    "COM7": "ESP32-S3 native USB CDC",
}


def write_rows(
    path: Path,
    rows: list[dict[str, object]],
    unique_by: tuple[str, ...] = (),
) -> None:
    """Append rows with a stable header so partial runs keep their evidence."""
    if not rows:
        return
    # Create the output tree on the first run so the script works from a clean checkout.
    path.parent.mkdir(parents=True, exist_ok=True)
    prior_rows: list[dict[str, str]] = []
    prior_fields: list[str] = []
    if path.exists() and path.stat().st_size:
        with path.open(newline="", encoding="utf-8") as source:
            reader = csv.DictReader(source)
            prior_fields = list(reader.fieldnames or [])
            prior_rows = list(reader)
    if unique_by:
        # Keep the latest row for each exact port/mode/speed condition.
        replacement_keys = {
            tuple(str(row.get(field, "")) for field in unique_by) for row in rows
        }
        prior_rows = [
            row for row in prior_rows
            if tuple(row.get(field, "") for field in unique_by) not in replacement_keys
        ]
    # Carry older evidence forward if a later script revision adds a column.
    fieldnames = list(dict.fromkeys(prior_fields + list(rows[0])))
    if unique_by:
        # Rewriting is needed to actually replace matching earlier conditions.
        with path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(prior_rows)
            writer.writerows(rows)
        return
    with path.open("a", newline="", encoding="utf-8") as output:
        if prior_fields and prior_fields != fieldnames:
            output.seek(0)
            output.truncate()
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        if not prior_fields or prior_fields != fieldnames:
            writer.writeheader()
            writer.writerows(prior_rows)
        writer.writerows(rows)


def sample_payload(seconds: int = 10) -> tuple[bytes, np.ndarray]:
    """Build one deterministic, class-balanced signal and its decoded i16 data."""
    # Use one filtered example from every README class to exercise varied audio.
    # Keep the first clip in each class while retaining the README class order.
    chosen = []
    seen: set[str] = set()
    for clip_id, label in clip_list(24):
        if label not in seen:
            chosen.append(clip_id)
            seen.add(label)
    if set(seen) != set(CLASSES):
        raise RuntimeError("team_audio did not provide an example for every class")

    # Load clips at the measurement rate and concatenate a balanced cycle of classes.
    pieces = [get_clip(24, clip_id, fs=16_000, antialias=True) for clip_id in chosen]
    class_cycle = np.concatenate(pieces)
    desired_samples = seconds * 16_000
    # Repeat the cycle as needed, then trim to exactly the requested duration.
    repeated = np.tile(class_cycle, math.ceil(desired_samples / class_cycle.size))
    source = repeated[:desired_samples]
    payload = pack(source, bits=16, scale=1.0)
    reconstructed = unpack(payload, bits=16, scale=1.0).astype(np.float32)
    return payload, reconstructed


def feature_metrics(result: dict[str, object], reference: np.ndarray, hop: int) -> dict[str, object]:
    """Summarize returned values, board compute time, and paced-stream lag."""
    compute = np.asarray(result["compute_us"], dtype=np.float64)
    lag_ms = np.asarray(result["lag_s"], dtype=np.float64) * 1_000.0
    first_sample = np.asarray(result["first_sample"], dtype=np.int64)
    board_values = np.asarray(result["features"], dtype=np.float64)
    if board_values.size and reference.size:
        # Firmware reports a feature's first sample index; map it to the reference frame.
        frame_index = first_sample // hop
        valid = frame_index < len(reference)
        difference = np.abs(board_values[valid] - reference[frame_index[valid]])
        max_error = float(np.max(difference)) if difference.size else float("nan")
        mean_error = float(np.mean(difference)) if difference.size else float("nan")
    else:
        max_error = float("nan")
        mean_error = float("nan")

    summary = result.get("board") or {}
    board_frames_ok = int(summary.get("frames_ok", 0) or 0)
    # The firmware summary counter includes the protocol END frame after audio packets.
    board_data_frames = max(0, board_frames_ok - 1)  # subtract the accepted END frame
    dimension = board_values.shape[1] if board_values.ndim == 2 else 0
    # F packets contain 8 bytes of sample/time fields, 4 bytes per feature,
    # and 13 bytes of outer protocol header and CRC; summary is excluded.
    feature_wire_bytes = len(board_values) * (21 + 4 * dimension)
    return {
        "received_features": len(board_values),
        "expected_features": result["expected_features"],
        "lost_features": result["lost_features"],
        "bad_crc_back": result["bad_crc_back"],
        "board_frames_ok": summary.get("frames_ok", ""),
        "board_data_frames_received": board_data_frames,
        "missing_data_packets_estimate": max(0, int(result["packets_sent"]) - board_data_frames),
        "board_seq_gaps": summary.get("seq_gaps", ""),
        "board_bad_crc": summary.get("bad_crc", ""),
        "board_avg_us": summary.get("avg_us", ""),
        "board_max_us": summary.get("max_us", ""),
        "board_elapsed_ms": summary.get("ms", ""),
        "board_samples": summary.get("samples", ""),
        "board_features": summary.get("features", ""),
        "compute_mean_us": float(np.mean(compute)) if compute.size else float("nan"),
        "compute_median_us": float(np.median(compute)) if compute.size else float("nan"),
        "compute_max_us": int(np.max(compute)) if compute.size else "",
        "lag_mean_ms": float(np.mean(lag_ms)) if lag_ms.size else float("nan"),
        "lag_max_ms": float(np.max(lag_ms)) if lag_ms.size else float("nan"),
        "feature_wire_bytes_estimate": feature_wire_bytes,
        "feature_return_bytes_per_second_estimate": (
            feature_wire_bytes / float(result["audio_seconds"])
        ),
        "numpy_board_mean_abs_error": mean_error,
        "numpy_board_max_abs_error": max_error,
    }


def run_stream(
    port: str,
    interface: str,
    payload: bytes,
    reconstructed: np.ndarray,
    seconds: int,
    speed: float,
    feat: bool,
    win: int,
    hop: int,
    mels: int,
    mfcc: int,
) -> dict[str, object]:
    """Run one stream and return a CSV-ready row with measured counters."""
    # The NumPy reference uses the same int16-reconstructed samples as firmware.
    reference = features(
        reconstructed, fs=16_000, win=win, hop=hop,
        nfft=512, mels=mels, mfcc=mfcc,
    )
    # Open one connection per trial and always close it, even if streaming raises an error.
    board = Board(port, baud=921_600, timeout=5.0)
    try:
        result = board.stream(
            payload,
            fs=16_000,
            fmt="i16",
            scale=1.0,
            win=win,
            hop=hop,
            nfft=512,
            mels=mels,
            mfcc=mfcc,
            feat=feat,
            store="none",
            speed=speed,
            samples_per_packet=320,
        )
    finally:
        board.close()

    row: dict[str, object] = {
        "port": port,
        "port_interface": interface,
        "setting": f"win{win}_hop{hop}_{mfcc}mfcc" if mfcc else f"win{win}_hop{hop}_{mels}mel",
        "features_enabled": feat,
        "speed_setting": speed,
        "audio_seconds": result["audio_seconds"],
        "send_seconds": result["send_seconds"],
        "packets_sent": result["packets_sent"],
        "bytes_sent": result["bytes_sent"],
    }
    if feat:
        # Feature mode adds per-frame processing, lag, and returned-byte metrics.
        row.update(feature_metrics(result, reference, hop=hop))
    else:
        # Preserve the CSV columns for transport-only runs where no features are returned.
        summary = result.get("board") or {}
        board_frames_ok = int(summary.get("frames_ok", 0) or 0)
        board_data_frames = max(0, board_frames_ok - 1)  # subtract the accepted END frame
        row.update({
            "received_features": 0,
            "expected_features": 0,
            "lost_features": 0,
            "bad_crc_back": result["bad_crc_back"],
            "board_frames_ok": summary.get("frames_ok", ""),
            "board_data_frames_received": board_data_frames,
            "missing_data_packets_estimate": max(0, int(result["packets_sent"]) - board_data_frames),
            "board_seq_gaps": summary.get("seq_gaps", ""),
            "board_bad_crc": summary.get("bad_crc", ""),
            "board_avg_us": summary.get("avg_us", ""),
            "board_max_us": summary.get("max_us", ""),
            "board_elapsed_ms": summary.get("ms", ""),
            "board_samples": summary.get("samples", ""),
            "board_features": summary.get("features", ""),
            "compute_mean_us": "",
            "compute_median_us": "",
            "compute_max_us": "",
            "lag_mean_ms": "",
            "lag_max_ms": "",
            "feature_wire_bytes_estimate": 0,
            "feature_return_bytes_per_second_estimate": 0,
            "numpy_board_mean_abs_error": "",
            "numpy_board_max_abs_error": "",
        })
    return row


def main() -> None:
    """Parse measurement options and run the selected offline or board experiment."""
    # Command-line switches select a normal run, a coarse speed sweep, or boundary refinement.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ports", nargs="+", default=["COM7", "COM6"])
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--speed-sweep", action="store_true")
    parser.add_argument("--sweep-only", action="store_true")
    parser.add_argument("--refine-sweep", action="store_true")
    args = parser.parse_args()
    if args.seconds < 2:
        parser.error("--seconds must be at least 2")

    seconds = 2 if (args.refine_sweep or args.sweep_only) else args.seconds
    # Reuse the same deterministic payload and decoded reference on each selected port.
    payload, reconstructed = sample_payload(seconds)
    rows: list[dict[str, object]] = []
    for port in args.ports:
        interface = PORT_NAMES.get(port.upper(), "interface not identified")
        if args.refine_sweep:
            # Narrow the observed COM7 loss boundaries with additional settings.
            # COM6 is also accepted so its link-limited range can be checked.
            probe_samples = 2 * 16_000
            probe_payload = payload[: probe_samples * 2]
            probe_audio = reconstructed[:probe_samples]
            # Probe separate transport-only and feature-enabled ranges around observed limits.
            speeds = (
                (False, (9.0, 10.0, 11.0, 12.0, 0.0)),
                (True, (5.0, 6.0, 7.0, 8.0, 0.0)),
            )
            for features_enabled, candidates in speeds:
                for speed in candidates:
                    row = run_stream(
                        port, interface, probe_payload, probe_audio, 2, speed,
                        features_enabled, 480, 320, 40, 0,
                    )
                    rows.append(row)
                    write_rows(
                        MISSION_DATA_DIR / "speed_sweep.csv", [row],
                        unique_by=("port", "features_enabled", "speed_setting"),
                    )
                    print(row, flush=True)
            continue

        if args.sweep_only:
            # Re-run the coarse speed set without repeating the 10-second tests.
            probe_samples = 2 * 16_000
            probe_payload = payload[: probe_samples * 2]
            probe_audio = reconstructed[:probe_samples]
            # Sweep both modes using the standard coarse speed series.
            for features_enabled in (False, True):
                for speed in (1.0, 2.0, 4.0, 8.0, 0.0):
                    row = run_stream(
                        port, interface, probe_payload, probe_audio, 2, speed,
                        features_enabled, 480, 320, 40, 0,
                    )
                    rows.append(row)
                    write_rows(
                        MISSION_DATA_DIR / "speed_sweep.csv", [row],
                        unique_by=("port", "features_enabled", "speed_setting"),
                    )
                    print(row, flush=True)
            continue

        # Record the README default and the requested 25 ms / 10 ms MFCC variant.
        for win, hop, mels, mfcc in ((480, 320, 40, 0), (400, 160, 40, 13)):
            row = run_stream(
                port, interface, payload, reconstructed, args.seconds, 1.0, True,
                win, hop, mels, mfcc,
            )
            rows.append(row)
            write_rows(MISSION_DATA_DIR / "board_feature_stream.csv", [row])
            print(row, flush=True)

        if args.speed_sweep:
            # A two-second prefix keeps each zero-loss threshold probe short.
            probe_samples = 2 * 16_000
            probe_payload = payload[: probe_samples * 2]
            probe_audio = reconstructed[:probe_samples]
            # Repeat both modes after the full-duration feature measurements.
            for features_enabled in (False, True):
                for speed in (1.0, 2.0, 4.0, 8.0, 0.0):
                    row = run_stream(
                        port, interface, probe_payload, probe_audio, 2, speed,
                        features_enabled, 480, 320, 40, 0,
                    )
                    rows.append(row)
                    write_rows(
                        MISSION_DATA_DIR / "speed_sweep.csv", [row],
                        unique_by=("port", "features_enabled", "speed_setting"),
                    )
                    print(row, flush=True)


if __name__ == "__main__":
    main()
