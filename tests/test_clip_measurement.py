"""Measure packet accounting and build a clip-labelled board feature dataset."""

from __future__ import annotations

import argparse
import csv
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from board_link import Board
from team_audio import CLASSES, clip_list, get_clip
from test_audio_analysis import pack
from test_stream_accounting import (
    active_skipped_packets,
    clip_frame_records,
    expected_feature_count,
    expected_packet_count,
    frame_crosses_known_gap,
    received_sample_to_source_sample,
)


MISSION_DATA_DIR = ROOT / "docs" / "mission4" / "data"
FS = 16_000
WINDOW = 480
HOP = 320
NFFT = 512
MELS = 40
SAMPLES_PER_PACKET = 320
FORMAT = "i16"
PORT_NAMES = {
    "COM6": "CH343 USB-to-UART bridge",
    "COM7": "ESP32-S3 native USB CDC",
}
SPEED_CANDIDATES = tuple(float(speed) for speed in range(1, 13)) + (16.0, 20.0, 24.0, 32.0)
SKIP_PACKET_NUMBERS = (10, 11, 200)


def save_csv_row(writer: csv.DictWriter, file_handle: Any, row: dict[str, object]) -> None:
    """Write and flush each completed trial so interrupted runs retain evidence."""
    writer.writerow(row)
    file_handle.flush()


def stream_clip(board: Board, samples: np.ndarray, speed: float = 1.0, skip: tuple[int, ...] = ()) -> dict[str, Any]:
    """Quantize one clip to int16 and stream it with the Mission 4 feature settings."""
    # Use the same int16 scale as Mission 3, then keep each one-second clip isolated.
    payload = pack(samples, bits=16, scale=1.0)
    return board.stream(
        payload,
        fs=FS,
        fmt=FORMAT,
        scale=1.0,
        win=WINDOW,
        hop=HOP,
        nfft=NFFT,
        mels=MELS,
        mfcc=0,
        feat=True,
        store="none",
        speed=speed,
        samples_per_packet=SAMPLES_PER_PACKET,
        skip=skip,
    )


def board_data_frame_count(result: dict[str, Any]) -> int:
    """Remove the accepted END frame from the board's valid-frame total."""
    summary = result.get("board") or {}
    valid_frames = int(summary.get("frames_ok", 0) or 0)
    end_accepted = summary.get("why") == "end"
    return max(0, valid_frames - int(end_accepted))


def trial_is_loss_free(
    result: dict[str, Any], sample_count: int, samples_per_packet: int = SAMPLES_PER_PACKET
) -> bool:
    """Require exact packet, sample, feature, CRC, sequence, and end-marker accounting."""
    summary = result.get("board") or {}
    expected_packets = expected_packet_count(sample_count, samples_per_packet)
    expected_features = expected_feature_count(sample_count, WINDOW, HOP)
    features_received = len(result.get("features", []))
    return all(
        (
            result.get("packets_sent") == expected_packets,
            board_data_frame_count(result) == expected_packets,
            int(summary.get("seq_gaps", 0) or 0) == 0,
            int(summary.get("bad_crc", 0) or 0) == 0,
            int(result.get("bad_crc_back", 0) or 0) == 0,
            int(summary.get("samples", 0) or 0) == sample_count,
            result.get("expected_features") == expected_features,
            features_received == expected_features,
            int(result.get("lost_features", 0) or 0) == 0,
            summary.get("why") == "end",
        )
    )


def make_clip_audit_row(
    port: str,
    clip_id: int,
    label: str,
    sample_count: int,
    speed: float,
    result: dict[str, Any],
) -> dict[str, object]:
    """Flatten one stream response into the packet and feature counts requested by the README."""
    summary = result.get("board") or {}
    expected_packets = expected_packet_count(sample_count, SAMPLES_PER_PACKET)
    received_packets = board_data_frame_count(result)
    expected_features = expected_feature_count(sample_count, WINDOW, HOP)
    received_features = len(result.get("features", []))
    return {
        "port": port,
        "port_interface": PORT_NAMES.get(port.upper(), "interface not identified"),
        "clip_id": clip_id,
        "label": label,
        "speed_setting": speed,
        "sample_rate_hz": FS,
        "format": FORMAT,
        "samples_per_packet": SAMPLES_PER_PACKET,
        "expected_packets": expected_packets,
        "packets_sent": result.get("packets_sent", ""),
        "board_frames_ok": summary.get("frames_ok", ""),
        "board_data_frames_received": received_packets,
        "missing_packets_from_expected_source": max(0, expected_packets - received_packets),
        "missing_packets_after_transmit": max(0, int(result.get("packets_sent", 0)) - received_packets),
        "board_seq_gaps": summary.get("seq_gaps", ""),
        "board_bad_crc": summary.get("bad_crc", ""),
        "return_bad_crc": result.get("bad_crc_back", ""),
        "expected_samples": sample_count,
        "board_samples": summary.get("samples", ""),
        "expected_features": expected_features,
        "received_features": received_features,
        "lost_features": result.get("lost_features", ""),
        "board_reason": summary.get("why", ""),
        "board_elapsed_ms": summary.get("ms", ""),
        "host_send_seconds": result.get("send_seconds", ""),
        "loss_free": trial_is_loss_free(result, sample_count),
    }


def make_speed_sweep_row(
    port: str, speed: float, sample_count: int, result: dict[str, Any]
) -> dict[str, object]:
    """Summarize one paced or unpaced speed probe with the same strict loss test."""
    summary = result.get("board") or {}
    expected_packets = expected_packet_count(sample_count, SAMPLES_PER_PACKET)
    received_packets = board_data_frame_count(result)
    send_seconds = float(result.get("send_seconds", 0.0) or 0.0)
    return {
        "port": port,
        "port_interface": PORT_NAMES.get(port.upper(), "interface not identified"),
        "requested_speed": speed,
        "unpaced": speed == 0,
        "expected_packets": expected_packets,
        "packets_sent": result.get("packets_sent", ""),
        "board_data_frames_received": received_packets,
        "missing_packets_from_expected_source": max(0, expected_packets - received_packets),
        "missing_packets_after_transmit": max(0, int(result.get("packets_sent", 0)) - received_packets),
        "board_seq_gaps": summary.get("seq_gaps", ""),
        "board_bad_crc": summary.get("bad_crc", ""),
        "return_bad_crc": result.get("bad_crc_back", ""),
        "expected_samples": sample_count,
        "board_samples": summary.get("samples", ""),
        "expected_features": result.get("expected_features", ""),
        "received_features": len(result.get("features", [])),
        "lost_features": result.get("lost_features", ""),
        "board_reason": summary.get("why", ""),
        "board_elapsed_ms": summary.get("ms", ""),
        "host_send_seconds": send_seconds,
        "effective_audio_speed": sample_count / FS / send_seconds if send_seconds > 0 else "",
        "loss_free": trial_is_loss_free(result, sample_count),
    }


def clip_audit_fields() -> list[str]:
    """Return the stable CSV schema for one row per clip and port."""
    return [
        "port", "port_interface", "clip_id", "label", "speed_setting",
        "sample_rate_hz", "format", "samples_per_packet", "expected_packets",
        "packets_sent", "board_frames_ok", "board_data_frames_received",
        "missing_packets_from_expected_source", "missing_packets_after_transmit",
        "board_seq_gaps", "board_bad_crc", "return_bad_crc", "expected_samples",
        "board_samples", "expected_features", "received_features", "lost_features",
        "board_reason", "board_elapsed_ms", "host_send_seconds", "loss_free",
    ]


def dataset_fields() -> list[str]:
    """Return the per-feature CSV schema with one column for each log-mel band."""
    return [
        "port", "clip_id", "label", "frame_index", "first_sample", "clip_loss_free",
        *[f"mel_{index:02d}" for index in range(MELS)],
        "capture_attempt",
    ]


def add_dataset_attempt_column(path: Path) -> None:
    """Migrate an existing frame CSV so original and recovery attempts are explicit."""
    if not path.is_file() or not path.stat().st_size:
        return
    with path.open("r", newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        old_fields = list(reader.fieldnames or [])
        old_rows = list(reader)
    if "capture_attempt" in old_fields:
        return

    # Rewrite through a temporary file, retaining all existing feature values as attempt one.
    new_fields = old_fields + ["capture_attempt"]
    with tempfile.NamedTemporaryFile(
        "w", newline="", encoding="utf-8", dir=path.parent, delete=False
    ) as temporary:
        temp_path = Path(temporary.name)
        writer = csv.DictWriter(temporary, fieldnames=new_fields)
        writer.writeheader()
        for row in old_rows:
            row["capture_attempt"] = "1"
            writer.writerow(row)
    temp_path.replace(path)


def run_baseline(team: int, ports: list[str], dataset_port: str) -> None:
    """Stream all clips at real time and write the audit and selected-port dataset."""
    clips = clip_list(team)
    if len(clips) != 144 or {label for _, label in clips} != set(CLASSES):
        raise RuntimeError("team_audio must provide all 144 clips and six expected labels")
    if dataset_port.upper() not in {port.upper() for port in ports}:
        raise ValueError("--dataset-port must also be included in --ports")

    MISSION_DATA_DIR.mkdir(parents=True, exist_ok=True)
    audit_path = MISSION_DATA_DIR / "clip_audit.csv"
    dataset_path = MISSION_DATA_DIR / "labeled_features.csv"
    # Start fresh files for a new complete capture; every completed clip is flushed to disk.
    with audit_path.open("w", newline="", encoding="utf-8") as audit_file, dataset_path.open(
        "w", newline="", encoding="utf-8"
    ) as dataset_file:
        audit_writer = csv.DictWriter(audit_file, fieldnames=clip_audit_fields())
        dataset_writer = csv.DictWriter(dataset_file, fieldnames=dataset_fields())
        audit_writer.writeheader()
        dataset_writer.writeheader()
        audit_file.flush()
        dataset_file.flush()

        for port in ports:
            print(f"Starting 144-clip speed=1 capture on {port} ({PORT_NAMES.get(port.upper(), 'unknown interface')})", flush=True)
            for clip_id, label in clips:
                # A fresh serial session prevents text/binary bytes from a prior summary leaking into READY.
                board = Board(port, baud=921_600, timeout=5.0)
                try:
                    # Separate STREAM commands reset sample and frame counters at every clip boundary.
                    samples = get_clip(team, clip_id, fs=FS, antialias=True)
                    result = stream_clip(board, samples, speed=1.0)
                    sample_count = int(samples.size)
                    audit_row = make_clip_audit_row(port, clip_id, label, sample_count, 1.0, result)
                    save_csv_row(audit_writer, audit_file, audit_row)
                    print(
                        f"{port} clip {clip_id:03d} {label}: "
                        f"packets {audit_row['board_data_frames_received']}/{audit_row['expected_packets']}, "
                        f"samples {audit_row['board_samples']}/{sample_count}, "
                        f"features {audit_row['received_features']}/{audit_row['expected_features']}",
                        flush=True,
                    )

                    if port.upper() == dataset_port.upper():
                        # Keep the current clip's label and id on every returned frame, even if its offsets compress.
                        frames = result["features"]
                        first_samples = result["first_sample"]
                        records = clip_frame_records(frames, first_samples, clip_id, label)
                        for record in records:
                            row: dict[str, object] = {
                                "port": port,
                                "clip_id": record["clip_id"],
                                "label": record["label"],
                                "frame_index": record["frame_index"],
                                "first_sample": record["first_sample"],
                                "clip_loss_free": audit_row["loss_free"],
                                "capture_attempt": 1,
                            }
                            row.update({
                                f"mel_{index:02d}": f"{value:.9g}"
                                for index, value in enumerate(record["features"])
                            })
                            dataset_writer.writerow(row)
                        dataset_file.flush()
                finally:
                    board.close()

    print(f"Clip audit: {audit_path}", flush=True)
    print(f"Labeled dataset: {dataset_path}", flush=True)


def retry_failed_clips(team: int, port: str, dataset_port: str) -> None:
    """Re-stream only failed clips, preserving the original audit and recording attempt two."""
    audit_path = MISSION_DATA_DIR / "clip_audit.csv"
    if not audit_path.is_file():
        raise FileNotFoundError("Run the baseline phase before retrying failed clips")
    with audit_path.open("r", newline="", encoding="utf-8") as source:
        failed_rows = [
            row for row in csv.DictReader(source)
            if row["port"].upper() == port.upper() and row["loss_free"].lower() != "true"
        ]
    if not failed_rows:
        print(f"No failed baseline clips to retry on {port}.", flush=True)
        return

    clips_by_id = dict(clip_list(team))
    retry_path = MISSION_DATA_DIR / "clip_retry_audit.csv"
    retry_fields = clip_audit_fields() + ["attempt"]
    dataset_path = MISSION_DATA_DIR / "labeled_features.csv"
    if port.upper() == dataset_port.upper():
        add_dataset_attempt_column(dataset_path)
        with dataset_path.open("r", newline="", encoding="utf-8") as source:
            dataset_rows = list(csv.DictReader(source))
        existing_dataset_clips = {
            int(row["clip_id"]) for row in dataset_rows if row["port"].upper() == port.upper()
        }
    else:
        existing_dataset_clips = set()

    # Retry results go to a separate audit so the initial failed observation remains visible.
    with retry_path.open("w", newline="", encoding="utf-8") as retry_file:
        retry_writer = csv.DictWriter(retry_file, fieldnames=retry_fields)
        retry_writer.writeheader()
        dataset_file = (
            dataset_path.open("a", newline="", encoding="utf-8")
            if port.upper() == dataset_port.upper() else None
        )
        try:
            dataset_writer = (
                csv.DictWriter(dataset_file, fieldnames=dataset_fields()) if dataset_file else None
            )
            for failed in failed_rows:
                clip_id = int(failed["clip_id"])
                label = clips_by_id[clip_id]
                samples = get_clip(team, clip_id, fs=FS, antialias=True)
                # A new serial session isolates the recovery attempt from the failed stream.
                board = Board(port, baud=921_600, timeout=5.0)
                try:
                    result = stream_clip(board, samples, speed=1.0)
                finally:
                    board.close()

                row = make_clip_audit_row(port, clip_id, label, int(samples.size), 1.0, result)
                row["attempt"] = 2
                save_csv_row(retry_writer, retry_file, row)
                print(f"Retry result: {row}", flush=True)

                if dataset_writer and row["loss_free"] and clip_id not in existing_dataset_clips:
                    # Add recovered frames to the canonical dataset while retaining attempt provenance.
                    records = clip_frame_records(result["features"], result["first_sample"], clip_id, label)
                    for record in records:
                        dataset_row: dict[str, object] = {
                            "port": port,
                            "clip_id": record["clip_id"],
                            "label": record["label"],
                            "frame_index": record["frame_index"],
                            "first_sample": record["first_sample"],
                            "clip_loss_free": True,
                            "capture_attempt": 2,
                        }
                        dataset_row.update({
                            f"mel_{index:02d}": f"{value:.9g}"
                            for index, value in enumerate(record["features"])
                        })
                        dataset_writer.writerow(dataset_row)
                    dataset_file.flush()
        finally:
            if dataset_file:
                dataset_file.close()

    print(f"Retry audit: {retry_path}", flush=True)
    if dataset_writer:
        print(f"Recovered dataset frames: {dataset_path}", flush=True)


def run_skip_demo(team: int, port: str, skipped: tuple[int, ...]) -> None:
    """Deliberately omit packets 10, 11, and 200, then retain both counter and offset evidence."""
    # Choose one clip per class so a bad global offset would visibly change later labels.
    clips_by_label: dict[str, tuple[int, str]] = {}
    for clip_id, label in clip_list(team):
        clips_by_label.setdefault(label, (clip_id, label))
    clips = [clips_by_label[label] for label in CLASSES[:5]]
    pieces = [get_clip(team, clip_id, fs=FS, antialias=True) for clip_id, _ in clips]
    samples = np.concatenate(pieces)
    payload_skip = active_skipped_packets(samples.size, SAMPLES_PER_PACKET, skipped)
    total_packets = expected_packet_count(samples.size, SAMPLES_PER_PACKET)
    if payload_skip != tuple(sorted(set(skipped))):
        raise RuntimeError(f"skip demonstration payload does not contain all requested packets: {payload_skip}")

    board = Board(port, baud=921_600, timeout=5.0)
    try:
        result = stream_clip(board, samples, speed=1.0, skip=payload_skip)
    finally:
        board.close()

    MISSION_DATA_DIR.mkdir(parents=True, exist_ok=True)
    starts = [int(value) for value in result["first_sample"]]
    first_gap_boundary = skipped[0] * SAMPLES_PER_PACKET
    later_gap_boundary = skipped[-1] * SAMPLES_PER_PACKET - len(skipped[:-1]) * SAMPLES_PER_PACKET
    # Record one complete pre-gap frame and the first fully post-gap frame in board coordinates.
    complete_before_first = [start for start in starts if start + WINDOW <= first_gap_boundary]
    first_full_after_first = [start for start in starts if start >= first_gap_boundary]
    first_full_after_later = [start for start in starts if start >= later_gap_boundary]
    first_crossing = next(
        (start for start in starts if frame_crosses_known_gap(start, WINDOW, SAMPLES_PER_PACKET, skipped)),
        None,
    )
    # Compare labels derived from the compact board offset with labels restored from known skips.
    frame_details: list[dict[str, object]] = []
    naive_label_mismatches = 0
    eligible_label_comparisons = 0

    def clip_at_source_sample(sample: int) -> tuple[int, str]:
        """Map an original sample offset to its clip index and class label."""
        clip_index = min(sample // 16_000, len(clips) - 1)
        return clips[clip_index]

    for index, first_sample in enumerate(starts):
        source_first = received_sample_to_source_sample(
            first_sample, total_packets, SAMPLES_PER_PACKET, payload_skip
        )
        source_last = received_sample_to_source_sample(
            first_sample + WINDOW - 1, total_packets, SAMPLES_PER_PACKET, payload_skip
        )
        source_clip_id, source_label = clip_at_source_sample(source_first)
        source_last_clip_id, _ = clip_at_source_sample(source_last)
        naive_clip_id, naive_label = clip_at_source_sample(first_sample)
        crosses_packet = frame_crosses_known_gap(
            first_sample, WINDOW, SAMPLES_PER_PACKET, payload_skip
        )
        crosses_clip = source_clip_id != source_last_clip_id
        labels_match = naive_label == source_label
        if not crosses_packet and not crosses_clip:
            eligible_label_comparisons += 1
            if not labels_match:
                naive_label_mismatches += 1
        frame_details.append({
            "feature_number": index,
            "reported_first_sample": first_sample,
            "mapped_source_first_sample": source_first,
            "source_clip_id": source_clip_id,
            "source_label": source_label,
            "naive_clip_id_from_reported_offset": naive_clip_id,
            "naive_label_from_reported_offset": naive_label,
            "naive_label_matches_source_start": labels_match,
            "straddles_missing_packet": crosses_packet,
            "straddles_clip_boundary": crosses_clip,
        })
    summary = result.get("board") or {}
    received_packets = board_data_frame_count(result)
    expected_packets = total_packets
    expected_features = expected_feature_count(samples.size, WINDOW, HOP)
    skip_fields = [
        "port", "port_interface", "source_clips", "audio_seconds", "samples_per_packet",
        "expected_packets", "intentional_skipped_packet_numbers", "intentional_skipped_packets",
        "packets_sent_by_host", "board_frames_ok", "board_data_frames_received",
        "missing_packets_from_source", "missing_packets_after_transmit", "board_seq_gaps",
        "board_bad_crc", "return_bad_crc", "expected_samples", "board_samples", "lost_samples",
        "expected_features", "received_features", "lost_features", "board_reason",
        "naive_label_mismatches_after_skips", "eligible_label_comparisons",
        "last_complete_first_sample_before_gap10", "first_frame_crossing_a_gap_first_sample",
        "first_full_frame_after_gap10_first_sample", "mapped_source_sample_after_gap10",
        "shift_after_gap10_samples", "first_full_frame_after_gap200_first_sample",
        "mapped_source_sample_after_gap200", "shift_after_gap200_samples",
    ]
    audit_row = {
        "port": port,
        "port_interface": PORT_NAMES.get(port.upper(), "interface not identified"),
        "source_clips": ";".join(str(clip_id) for clip_id, _ in clips),
        "audio_seconds": samples.size / FS,
        "samples_per_packet": SAMPLES_PER_PACKET,
        "expected_packets": expected_packets,
        "intentional_skipped_packet_numbers": ";".join(map(str, payload_skip)),
        "intentional_skipped_packets": len(payload_skip),
        "packets_sent_by_host": result["packets_sent"],
        "board_frames_ok": summary.get("frames_ok", ""),
        "board_data_frames_received": received_packets,
        "missing_packets_from_source": max(0, expected_packets - received_packets),
        "missing_packets_after_transmit": max(0, int(result["packets_sent"]) - received_packets),
        "board_seq_gaps": summary.get("seq_gaps", ""),
        "board_bad_crc": summary.get("bad_crc", ""),
        "return_bad_crc": result.get("bad_crc_back", ""),
        "expected_samples": samples.size,
        "board_samples": summary.get("samples", ""),
        "lost_samples": samples.size - int(summary.get("samples", 0) or 0),
        "expected_features": expected_features,
        "received_features": len(result["features"]),
        "lost_features": result.get("lost_features", ""),
        "board_reason": summary.get("why", ""),
        "naive_label_mismatches_after_skips": naive_label_mismatches,
        "eligible_label_comparisons": eligible_label_comparisons,
        "last_complete_first_sample_before_gap10": max(complete_before_first) if complete_before_first else "",
        "first_frame_crossing_a_gap_first_sample": first_crossing if first_crossing is not None else "",
        "first_full_frame_after_gap10_first_sample": min(first_full_after_first) if first_full_after_first else "",
        "mapped_source_sample_after_gap10": (
            received_sample_to_source_sample(min(first_full_after_first), total_packets, SAMPLES_PER_PACKET, payload_skip)
            if first_full_after_first else ""
        ),
        "shift_after_gap10_samples": (
            received_sample_to_source_sample(min(first_full_after_first), total_packets, SAMPLES_PER_PACKET, payload_skip)
            - min(first_full_after_first) if first_full_after_first else ""
        ),
        "first_full_frame_after_gap200_first_sample": min(first_full_after_later) if first_full_after_later else "",
        "mapped_source_sample_after_gap200": (
            received_sample_to_source_sample(min(first_full_after_later), total_packets, SAMPLES_PER_PACKET, payload_skip)
            if first_full_after_later else ""
        ),
        "shift_after_gap200_samples": (
            received_sample_to_source_sample(min(first_full_after_later), total_packets, SAMPLES_PER_PACKET, payload_skip)
            - min(first_full_after_later) if first_full_after_later else ""
        ),
    }
    audit_path = MISSION_DATA_DIR / "skip_accounting.csv"
    with audit_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=skip_fields)
        writer.writeheader()
        writer.writerow(audit_row)

    # Preserve frame-level source mapping, packet-gap overlap, and the naive label comparison.
    frame_path = MISSION_DATA_DIR / "skip_feature_frames.csv"
    with frame_path.open("w", newline="", encoding="utf-8") as output:
        fieldnames = list(frame_details[0])
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(frame_details)

    print(f"Skip accounting: {audit_path}", flush=True)
    print(f"Feature offset trace: {frame_path}", flush=True)
    print(audit_row, flush=True)


def run_speed_sweep(team: int, ports: list[str], speeds: tuple[float, ...]) -> None:
    """Find tested feature-enabled speed settings with complete packet and frame delivery."""
    # Reusing two same-class clips makes a fixed two-second probe for every port and speed.
    clips = clip_list(team)[:2]
    samples = np.concatenate([
        get_clip(team, clip_id, fs=FS, antialias=True) for clip_id, _ in clips
    ])
    MISSION_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = MISSION_DATA_DIR / "speed_sweep.csv"
    fieldnames = [
        "port", "port_interface", "requested_speed", "unpaced", "expected_packets",
        "packets_sent", "board_data_frames_received", "missing_packets_from_expected_source",
        "missing_packets_after_transmit", "board_seq_gaps", "board_bad_crc", "return_bad_crc",
        "expected_samples", "board_samples", "expected_features", "received_features",
        "lost_features", "board_reason", "board_elapsed_ms", "host_send_seconds",
        "effective_audio_speed", "loss_free",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        output.flush()
        for port in ports:
            # Test increasing paced rates until the first loss, then test speed=0 separately.
            paced_speeds = sorted({float(speed) for speed in speeds if float(speed) > 0})
            for speed in paced_speeds:
                # Reset the serial input buffer between probes so every trial starts in text mode.
                board = Board(port, baud=921_600, timeout=5.0)
                try:
                    result = stream_clip(board, samples, speed=speed)
                    row = make_speed_sweep_row(port, speed, int(samples.size), result)
                    save_csv_row(writer, output, row)
                    print(row, flush=True)
                finally:
                    board.close()
                if speed > 0 and not row["loss_free"]:
                    # The first lossy setting brackets the boundary after the prior tested rate.
                    break

            # Always measure the interface's unpaced maximum, even if a paced rate lost data.
            board = Board(port, baud=921_600, timeout=5.0)
            try:
                result = stream_clip(board, samples, speed=0.0)
                row = make_speed_sweep_row(port, 0.0, int(samples.size), result)
                save_csv_row(writer, output, row)
                print(row, flush=True)
            finally:
                board.close()

    print(f"Speed sweep: {output_path}", flush=True)


def main() -> None:
    """Run the selected Mission 4 capture stage against the connected board."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("baseline", "retry", "skip", "sweep", "all"), default="baseline")
    parser.add_argument("--team", type=int, default=24)
    parser.add_argument("--ports", nargs="+", default=["COM7", "COM6"])
    parser.add_argument("--dataset-port", default="COM7")
    parser.add_argument("--skip-port", default="COM7")
    parser.add_argument("--retry-port", default="COM7")
    parser.add_argument("--speeds", nargs="+", type=float, default=list(SPEED_CANDIDATES))
    args = parser.parse_args()

    if args.phase in ("baseline", "all"):
        run_baseline(args.team, args.ports, args.dataset_port)
    if args.phase == "retry":
        retry_failed_clips(args.team, args.retry_port, args.dataset_port)
    if args.phase in ("skip", "all"):
        run_skip_demo(args.team, args.skip_port, SKIP_PACKET_NUMBERS)
    if args.phase in ("sweep", "all"):
        run_speed_sweep(args.team, args.ports, tuple(args.speeds))


if __name__ == "__main__":
    main()
