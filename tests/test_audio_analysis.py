"""audio-analysis workbench and its tests.

The tests follow the quantisation
formula and little-endian wire dtypes in README.md. Run with:
    python -m unittest discover -s tests -p "test_audio_analysis.py"
"""

from __future__ import annotations

import csv
import argparse
import time
import unittest
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# Make the repository root importable when this file is run as a script.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from team_audio import get_clip, clip_list

def quantise(samples: np.ndarray, bits: int = 8, scale: float = 1.0) -> np.ndarray:
    """Return signed integer samples quantised using the README formula."""
    # Mission 2 requires signed int8 and int16 representations only.
    if bits not in (8, 16):
        raise ValueError("bits should be 8 or 16")
    # S must be positive because it sets the input amplitude represented by full scale.
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("scale should be a positive finite number")

    x = np.asarray(samples, dtype=np.float64)
    if not np.all(np.isfinite(x)):
        raise ValueError("sample should be finite")

    # Signed integers have one extra negative code: e.g. int8 is -128 through +127.
    max_l = 2 ** (bits - 1) - 1
    min_l = -(2 ** (bits - 1))
    # Scale the signal to the positive full-scale code, round, then saturate to the dtype range.
    q = np.rint(x / scale * max_l)
    q = np.clip(q, min_l, max_l)

    dtype = np.int8 if bits == 8 else np.int16
    return q.astype(dtype)


def pack(samples: np.ndarray, bits: int = 8, scale: float = 1.0) -> bytes:
    """Quantise samples and encode them as int8 or little-endian int16 bytes."""
    q = quantise(samples, bits = bits, scale = scale)

    if bits == 8:
        # int8 is one byte per sample; its byte order is unambiguous.
        return q.astype(np.int8, copy = False).tobytes()

    # The board protocol expects 16-bit samples in little-endian order.
    return q.astype("<i2", copy = False).tobytes()


def unpack(payload: bytes, bits: int = 8, scale: float = 1.0) -> np.ndarray:
    """Decode packed samples and return their reconstructed float values."""
    if bits not in (8, 16):
        raise ValueError("bits must be 8 or 16")
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("scale must be a positive finite number")

    bytes_per_sample = bits // 8
    # Reject truncated payloads instead of silently decoding a partial sample.
    if len(payload) % bytes_per_sample != 0:
        raise ValueError("payload length must be divisible by the sample size")

    # Match pack(): int8 bytes or little-endian int16 words.
    dtype = np.int8 if bits == 8 else "<i2"
    q = np.frombuffer(payload, dtype = dtype).astype(np.float64)
    max_l = 2 ** (bits - 1) - 1

    # Undo quantisation to the nearest representable floating-point sample.
    return q * scale / max_l


def measure_sqnr(samples: np.ndarray, bits: int, scale: float) -> dict[str, float | int]:
    """Measure quantisation SQNR and count samples clipped at the chosen scale."""
    original = np.asarray(samples, dtype=np.float64)
    if original.size == 0:
        raise ValueError("samples must not be empty")

    # Reconstruct exactly the signal a decoder would receive from the packed bytes.
    reconstructed = unpack(pack(original, bits=bits, scale=scale), bits=bits, scale=scale)
    signal_power = float(np.mean(original ** 2))
    error_power = float(np.mean((original - reconstructed) ** 2))
    if signal_power <= 0:
        raise ValueError("SQNR requires non-zero signal power")

    # Count only values that exceeded the integer range before quantise() clipped them.
    max_level = 2 ** (bits - 1) - 1
    min_code = -(2 ** (bits - 1))
    unbounded_codes = np.rint(original / scale * max_level)
    clipped_samples = int(np.count_nonzero(
        (unbounded_codes < min_code) | (unbounded_codes > max_level)
    ))
    total_samples = int(original.size)
    sqnr_db = (
        float("inf") if error_power == 0
        else float(10 * np.log10(signal_power / error_power))
    )

    return {
        "signal_power": signal_power,
        "error_power": error_power,
        "sqnr_db": sqnr_db,
        "clipped_samples": clipped_samples,
        "total_samples": total_samples,
        "clipped_percent": 100 * clipped_samples / total_samples,
    }


def run_sqnr_analysis(team: int = 24) -> Path:
    """Measure int16/int8 SQNR on one word and one silence clip; save a CSV."""
    clips = clip_list(team)
    selected_clips = [
        (next(clip_id for clip_id, label in clips if label == "on"), "on"),
        (next(clip_id for clip_id, label in clips if label == "_silence"), "_silence"),
    ]
    settings = [(16, 1.0), (8, 1.0), (8, 0.5)]
    rows: list[dict[str, str | float | int]] = []

    for clip_id, label in selected_clips:
        # Use the same filtered 16 kHz source samples for every quantisation setting.
        samples = get_clip(team, clip_id, fs=16000, antialias=True)
        for bits, scale in settings:
            result = measure_sqnr(samples, bits=bits, scale=scale)
            rows.append({
                "team": team,
                "clip_id": clip_id,
                "label": label,
                "sample_rate_hz": 16000,
                "antialias": True,
                "bits": bits,
                "format": f"int{bits}",
                "scale": scale,
                **result,
            })

    output = ROOT / "docs" / "mission2" / "data" / "sqnr_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "team", "clip_id", "label", "sample_rate_hz", "antialias", "bits",
        "format", "scale", "signal_power", "error_power", "sqnr_db",
        "clipped_samples", "total_samples", "clipped_percent",
    ]
    with output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved SQNR results: {output}")
    return output


def run_format_selection_analysis(team: int = 24) -> Path:
    """Compare int8 scales and int16 at 8 kHz across all clips for flash sizing."""
    clips = clip_list(team)
    candidates = [(8, 1.0), (8, 0.75), (16, 1.0)]
    rows: list[dict[str, str | float | int]] = []
    dataset_seconds = len(clips)

    for clip_id, label in clips:
        # Resample with the anti-alias filter before evaluating 8 kHz formats.
        samples = get_clip(team, clip_id, fs=8000, antialias=True)
        peak_abs = float(np.max(np.abs(samples)))
        for bits, scale in candidates:
            result = measure_sqnr(samples, bits=bits, scale=scale)
            rows.append({
                "team": team,
                "clip_id": clip_id,
                "label": label,
                "sample_rate_hz": 8000,
                "antialias": True,
                "format": f"int{bits}",
                "bits": bits,
                "scale": scale,
                "peak_abs": peak_abs,
                "bytes_per_clip": len(samples) * (bits // 8),
                "dataset_bytes_144": dataset_seconds * len(samples) * (bits // 8),
                **result,
            })

    output = ROOT / "docs" / "mission2" / "data" / "format_selection_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "team", "clip_id", "label", "sample_rate_hz", "antialias", "format",
        "bits", "scale", "peak_abs", "bytes_per_clip", "dataset_bytes_144",
        "signal_power", "error_power", "sqnr_db", "clipped_samples",
        "total_samples", "clipped_percent",
    ]
    with output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved all-clip format results: {output}")
    return output


def measure_storage_capacity(port: str = "COM7", baud: int = 921600) -> Path:
    """Probe SRAM/PSRAM allocation limits and save the board results as CSV.

    Each probe requests a storage allocation but streams only one int16 sample,
    so the test measures available storage without transferring a large payload.
    """
    import zlib

    from board_link import Board

    rows: list[dict[str, str | int | float | bool]] = []

    def connect_with_info():
        """Open a clean serial session and wait through a possible USB reset."""
        for attempt in range(2):
            board = Board(port, baud=baud)
            try:
                time.sleep(1.0)
                board.ser.reset_input_buffer()
                return board, board.info()
            except TimeoutError:
                # Close the session before retrying; reissuing INFO on the same
                # port can leave a delayed reply queued ahead of STREAM's reply.
                board.close()
                if attempt == 1:
                    raise
                time.sleep(0.3)

    # Read a clean baseline. Reopening this native USB CDC port resets the board,
    # which isolates each allocation attempt from error-path heap leaks.
    baseline_board, info = connect_with_info()
    try:
        heap_free = int(info.get("heap_free", 0))
        heap_largest = int(info.get("heap_largest", 0))
        psram_size = int(info.get("psram_size", 0))
        psram_largest = int(info.get("psram_largest", 0))
    finally:
        baseline_board.close()

    probe_payload = b"\x00\x00"  # One int16 sample; max_bytes controls allocation capacity.

    def probe(
        storage: str,
        requested_capacity: int,
        payload: bytes = probe_payload,
        full_transfer: bool = False,
        send_speed: float | None = None,
        packet_samples: int | None = None,
    ) -> bool:
        """Try one allocation size, verify the stored bytes, and append its result row."""
        # A fresh serial connection resets the board between attempts. This is
        # necessary because the starter sketch leaks feature buffers on errors.
        board, attempt_info = connect_with_info()
        try:
            attempt_heap_free = int(attempt_info.get("heap_free", 0))
            attempt_heap_largest = int(attempt_info.get("heap_largest", 0))
            attempt_psram_size = int(attempt_info.get("psram_size", 0))
            attempt_psram_largest = int(attempt_info.get("psram_largest", 0))
            status = "allocation_failed"
            stored_bytes = 0
            store_full = 0
            seq_gaps = 0
            bad_crc = 0
            crc_match: bool | str = ""
            detail = ""
            try:
                result = board.stream(
                    payload,
                    fs=16000,
                    fmt="i16",
                    feat=False,
                    store=storage,
                    max_bytes=requested_capacity,
                    # Pace the full-buffer verification at real time with the
                    # README's default packet size; tiny allocation probes can burst.
                    speed=(send_speed if send_speed is not None else (1.0 if full_transfer else 0)),
                    samples_per_packet=(packet_samples if packet_samples is not None else (320 if full_transfer else 1024)),
                )
                summary = result["board"] or {}
                stored_bytes = int(summary.get("stored", 0))
                store_full = int(summary.get("store_full", 0))
                seq_gaps = int(summary.get("seq_gaps", 0))
                bad_crc = int(summary.get("bad_crc", 0))
                board_crc = board.crc(storage)
                crc_match = (
                    int(board_crc.get("n", -1)) == len(payload)
                    and int(board_crc.get("crc", -1)) == zlib.crc32(payload)
                )
                data_integrity_ok = (
                    stored_bytes == len(payload)
                    and store_full == 0
                    and seq_gaps == 0
                    and bad_crc == 0
                    and crc_match
                )
                status = (
                    "verified_full_capacity"
                    if full_transfer and data_integrity_ok
                    else "allocated" if data_integrity_ok
                    else "integrity_failed"
                )
                detail = str(summary.get("why", "stream complete"))
            except RuntimeError as error:
                detail = str(error)
                if "ERR no psram" in detail:
                    status = "unavailable"
                elif f"ERR alloc {storage}" in detail:
                    status = "allocation_failed"
                else:
                    raise
            finally:
                # Also release a successful store before closing the connection.
                board.free()

            rows.append({
                "port": port,
                "interface": "ESP32-S3 native USB CDC",
                "storage": storage,
                "format": "i16",
                "sample_rate_hz": 16000,
                "requested_capacity_bytes": requested_capacity,
                "probe_payload_bytes": len(payload),
                "stored_bytes": stored_bytes,
                "send_speed": send_speed if send_speed is not None else (1.0 if full_transfer else 0),
                "samples_per_packet": packet_samples if packet_samples is not None else (320 if full_transfer else 1024),
                "capacity_seconds_i16": round(requested_capacity / 32000, 6),
                "capacity_seconds_i8": round(requested_capacity / 16000, 6),
                "status": status,
                "store_full": store_full,
                "seq_gaps": seq_gaps,
                "bad_crc": bad_crc,
                "crc_match": crc_match,
                "heap_free_before": attempt_heap_free,
                "heap_largest_before": attempt_heap_largest,
                "psram_size_before": attempt_psram_size,
                "psram_largest_before": attempt_psram_largest,
                "detail": detail,
            })
            return status in {"allocated", "verified_full_capacity"}
        finally:
            board.close()

    def search_capacity(storage: str, upper_bound: int) -> int:
        """Binary-search the largest byte allocation with one successful boundary sample."""
        if upper_bound <= 0:
            probe(storage, 2)  # Capture the board's explicit no-memory diagnostic.
            return 0

        upper_bound -= upper_bound % 2  # Keep the allocation aligned to int16 samples.
        if probe(storage, upper_bound):
            return upper_bound

        if not probe(storage, 2):
            return 0
        low, high = 2, upper_bound
        while high - low > 1:
            middle = ((low + high) // 2) // 2 * 2
            if middle <= low:
                break
            if probe(storage, middle):
                low = middle
            else:
                high = middle
        return low

    sram_capacity = search_capacity("sram", heap_largest)
    psram_capacity = search_capacity("psram", psram_largest)
    sram_verified = False
    if sram_capacity:
        # Fill the discovered limit with deterministic data and verify board CRC.
        full_payload = bytes((index * 37 + 11) & 0xFF for index in range(sram_capacity))
        sram_verified = probe(
            "sram", sram_capacity, payload=full_payload, full_transfer=True
        )
    psram_verified = False
    if psram_capacity:
        # Verify every byte at a paced 2x rate, not just the allocator's result.
        full_psram_payload = bytes((index * 53 + 7) & 0xFF for index in range(psram_capacity))
        psram_verified = probe(
            "psram",
            psram_capacity,
            payload=full_psram_payload,
            full_transfer=True,
            send_speed=2.0,
            packet_samples=320,
        )

    output = ROOT / "docs" / "mission2" / "data" / "storage_results.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
            "port", "interface", "storage", "format", "sample_rate_hz",
            "requested_capacity_bytes", "probe_payload_bytes", "stored_bytes", "send_speed",
            "samples_per_packet", "capacity_seconds_i16",
            "capacity_seconds_i8", "status", "store_full", "seq_gaps", "bad_crc",
            "crc_match", "heap_free_before", "heap_largest_before", "psram_size_before",
            "psram_largest_before", "detail",
    ]
    with output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Largest SRAM allocation: {sram_capacity:,} bytes")
    print(f"Equivalent 16 kHz int16 recording: {sram_capacity / 32000:.3f} s")
    print(f"Equivalent 16 kHz int8 recording: {sram_capacity / 16000:.3f} s")
    print(f"Full-capacity SRAM transfer and CRC: {'passed' if sram_verified else 'failed'}")
    print(f"Largest PSRAM allocation: {psram_capacity:,} bytes")
    print(f"Full-capacity PSRAM transfer and CRC: {'passed' if psram_verified else 'failed'}")
    print(f"Saved storage probes: {output}")
    return output


def save_all_clips_to_flash(
    team: int = 24,
    port: str = "COM7",
    baud: int = 921600,
    scale: float = 0.75,
) -> Path:
    """Append the 144 filtered 8 kHz int8 clips to flash and verify the dump."""
    import zlib

    from board_link import Board

    fs = 8000
    clips = clip_list(team)
    bytes_per_clip = len(pack(
        get_clip(team, clips[0][0], fs=fs, antialias=True), bits=8, scale=scale
    ))
    expected_bytes = sum(
        len(pack(get_clip(team, clip_id, fs=fs, antialias=True), bits=8, scale=scale))
        for clip_id, _label in clips
    )
    clip_output = ROOT / "docs" / "mission2" / "data" / "flash_clip_results.csv"
    summary_output = ROOT / "docs" / "mission2" / "data" / "flash_results.csv"
    clip_output.parent.mkdir(parents=True, exist_ok=True)
    clip_fields = [
        "team", "clip_id", "label", "sample_rate_hz", "antialias", "format",
        "scale", "bytes", "stored_bytes", "store_full", "seq_gaps", "bad_crc",
        "clip_crc32", "flash_bytes_after_save", "save_response_recovered",
    ]
    rows: list[dict[str, str | int | float | bool]] = []
    dataset_crc = 0
    total_written = 0
    board = Board(port, baud=baud)

    def reopen_board():
        """Reconnect after a CDC timeout and wait for the firmware reset."""
        for attempt in range(2):
            candidate = Board(port, baud=baud)
            try:
                time.sleep(1.0)
                candidate.ser.reset_input_buffer()
                return candidate, candidate.info()
            except TimeoutError:
                candidate.close()
                if attempt == 1:
                    raise
                time.sleep(0.3)

    try:
        try:
            info = board.info()
        except TimeoutError:
            board.close()
            board, info = reopen_board()
        fs_total = int(info.get("fs_total", 0))
        fs_used_before = int(info.get("fs_used", 0))
        # Keep at least 64 KiB unused for LittleFS metadata and allocation slack.
        if expected_bytes + 65536 > fs_total - fs_used_before:
            raise RuntimeError(
                f"dataset needs {expected_bytes} bytes plus reserve, but LittleFS has "
                f"{fs_total - fs_used_before} bytes free"
            )
        if int(info.get("heap_largest", 0)) < bytes_per_clip + 65536:
            raise RuntimeError("SRAM has no safe room for one clip plus stream setup")

        try:
            existing = board.crc("flash")
        except TimeoutError:
            # A late USB reset can leave one command unanswered; reconnect and retry read-only.
            board.close()
            board, _reconnected_info = reopen_board()
            existing = board.crc("flash")
        existing_bytes = int(existing.get("n", 0))
        if existing_bytes:
            # Resume only when the saved file is an exact prefix of this dataset.
            if existing_bytes % bytes_per_clip:
                raise RuntimeError("saved flash file ends partway through a clip; it was preserved")
            saved_count = existing_bytes // bytes_per_clip
            if saved_count > len(clips):
                raise RuntimeError("saved flash file is longer than this dataset; it was preserved")
            try:
                existing_dump = board.dump("flash")
            except TimeoutError:
                board.close()
                board, _reconnected_info = reopen_board()
                existing_dump = board.dump("flash")
            prefix_payloads = [
                pack(get_clip(team, clip_id, fs=fs, antialias=True), bits=8, scale=scale)
                for clip_id, _label in clips[:saved_count]
            ]
            expected_prefix = b"".join(prefix_payloads)
            if existing_dump != expected_prefix:
                raise RuntimeError("saved flash data is not the expected dataset prefix; it was preserved")
            total_written = existing_bytes
            dataset_crc = zlib.crc32(existing_dump)
            for (clip_id, label), payload in zip(clips[:saved_count], prefix_payloads):
                clip_crc = zlib.crc32(payload)
                rows.append({
                    "team": team, "clip_id": clip_id, "label": label,
                    "sample_rate_hz": fs, "antialias": True, "format": "int8",
                    "scale": scale, "bytes": len(payload), "stored_bytes": len(payload),
                    "store_full": 0, "seq_gaps": 0, "bad_crc": 0,
                    "clip_crc32": f"{clip_crc:08x}",
                    "flash_bytes_after_save": (len(rows) + 1) * bytes_per_clip,
                    "save_response_recovered": False,
                })
            print(f"Verified {saved_count} existing clips; resuming at clip {saved_count + 1}")
        else:
            saved_count = 0
            board.clear_flash()

        for index in range(saved_count + 1, len(clips) + 1):
            clip_id, label = clips[index - 1]
            # Each clip fits in SRAM, so PSRAM is not needed for this dataset transfer.
            samples = get_clip(team, clip_id, fs=fs, antialias=True)
            payload = pack(samples, bits=8, scale=scale)
            summary = {}
            for stream_attempt in range(2):
                streamed = board.stream(
                    payload,
                    fs=fs,
                    fmt="i8",
                    scale=scale,
                    feat=False,
                    store="sram",
                    max_bytes=len(payload),
                    speed=1.0,
                    samples_per_packet=320,
                )
                summary = streamed["board"] or {}
                stored_bytes = int(summary.get("stored", 0))
                store_full = int(summary.get("store_full", 0))
                seq_gaps = int(summary.get("seq_gaps", 0))
                bad_crc = int(summary.get("bad_crc", 0))
                if stored_bytes == len(payload) and not store_full and not seq_gaps and not bad_crc:
                    break
                # No valid frames means nothing was appended; reset CDC and retry once.
                if stream_attempt == 0 and not int(summary.get("frames_ok", 0)) and not stored_bytes:
                    board.close()
                    board, _reconnected_info = reopen_board()
                    continue
                raise RuntimeError(
                    f"clip {clip_id} stream integrity failed: {summary}"
                )

            clip_crc = zlib.crc32(payload)
            next_total = total_written + len(payload)
            next_dataset_crc = zlib.crc32(payload, dataset_crc)
            recovered_save_response = False
            try:
                saved = board.save(timeout=15)
            except TimeoutError:
                # Determine whether the flash append completed before the USB reply was lost.
                board.close()
                board, _reconnected_info = reopen_board()
                current_flash = board.crc("flash")
                current_n = int(current_flash.get("n", -1))
                current_crc = int(current_flash.get("crc", -1))
                if current_n == next_total and current_crc == next_dataset_crc:
                    saved = {"n": len(payload), "total": next_total, "crc": clip_crc}
                    recovered_save_response = True
                elif current_n == total_written and current_crc == dataset_crc:
                    # A reset lost the volatile SRAM copy before append; replay this clip once.
                    replay = board.stream(
                        payload,
                        fs=fs,
                        fmt="i8",
                        scale=scale,
                        feat=False,
                        store="sram",
                        max_bytes=len(payload),
                        speed=1.0,
                        samples_per_packet=320,
                    )
                    replay_summary = replay["board"] or {}
                    if (
                        int(replay_summary.get("stored", 0)) != len(payload)
                        or int(replay_summary.get("store_full", 0))
                        or int(replay_summary.get("seq_gaps", 0))
                        or int(replay_summary.get("bad_crc", 0))
                    ):
                        raise RuntimeError(f"clip {clip_id} replay failed: {replay_summary}")
                    try:
                        saved = board.save(timeout=15)
                    except TimeoutError:
                        board.close()
                        board, _reconnected_info = reopen_board()
                        current_flash = board.crc("flash")
                        if (
                            int(current_flash.get("n", -1)) == next_total
                            and int(current_flash.get("crc", -1)) == next_dataset_crc
                        ):
                            saved = {"n": len(payload), "total": next_total, "crc": clip_crc}
                            recovered_save_response = True
                        else:
                            raise RuntimeError(
                                f"clip {clip_id} SAVE did not append exactly one valid clip"
                            )
                else:
                    raise RuntimeError(
                        f"clip {clip_id} SAVE left unexpected flash state: {current_flash}"
                    )

            if (
                int(saved.get("n", -1)) != len(payload)
                or int(saved.get("total", -1)) != next_total
                or int(saved.get("crc", -1)) != clip_crc
            ):
                raise RuntimeError(f"clip {clip_id} flash append verification failed: {saved}")
            total_written = next_total
            dataset_crc = next_dataset_crc

            rows.append({
                "team": team,
                "clip_id": clip_id,
                "label": label,
                "sample_rate_hz": fs,
                "antialias": True,
                "format": "int8",
                "scale": scale,
                "bytes": len(payload),
                "stored_bytes": stored_bytes,
                "store_full": store_full,
                "seq_gaps": seq_gaps,
                "bad_crc": bad_crc,
                "clip_crc32": f"{clip_crc:08x}",
                "flash_bytes_after_save": total_written,
                "save_response_recovered": recovered_save_response,
            })
            # Save checkpoints in case a cable or board session is interrupted.
            if index % 12 == 0 or index == len(clips):
                with clip_output.open("w", newline="", encoding="utf-8") as csv_file:
                    writer = csv.DictWriter(csv_file, fieldnames=clip_fields)
                    writer.writeheader()
                    writer.writerows(rows)
                print(f"Saved {index}/{len(clips)} clips ({total_written:,} bytes)", flush=True)

        before_reset_info = board.info()
        before_reset_crc = board.crc("flash")
        before_reset_dump = board.dump("flash")
        before_reset_match = (
            len(before_reset_dump) == expected_bytes
            and zlib.crc32(before_reset_dump) == dataset_crc
            and int(before_reset_crc.get("n", -1)) == expected_bytes
            and int(before_reset_crc.get("crc", -1)) == dataset_crc
        )
        board.close()
        board = None

        # Reopen the native USB CDC port, which resets the running firmware.
        reconnected = None
        after_reset_info = None
        for attempt in range(2):
            reconnected = Board(port, baud=baud)
            try:
                time.sleep(1.0)
                reconnected.ser.reset_input_buffer()
                after_reset_info = reconnected.info()
                break
            except TimeoutError:
                reconnected.close()
                reconnected = None
                if attempt == 1:
                    raise
                time.sleep(0.3)
        try:
            after_reset_crc = reconnected.crc("flash")
            after_reset_dump = reconnected.dump("flash")
            after_reset_match = (
                len(after_reset_dump) == expected_bytes
                and zlib.crc32(after_reset_dump) == dataset_crc
                and int(after_reset_crc.get("n", -1)) == expected_bytes
                and int(after_reset_crc.get("crc", -1)) == dataset_crc
            )
            summary_row = {
                "team": team,
                "clips": len(clips),
                "sample_rate_hz": fs,
                "antialias": True,
                "format": "int8",
                "scale": scale,
                "bytes_per_clip": bytes_per_clip,
                "expected_bytes": expected_bytes,
                "expected_crc32": f"{dataset_crc:08x}",
                "flash_crc32_before_reset": f"{int(before_reset_crc.get('crc', -1)):08x}",
                "flash_dump_matches_before_reset": before_reset_match,
                "fs_total": fs_total,
                "fs_used_before": fs_used_before,
                "fs_used_after": int(before_reset_info.get("fs_used", 0)),
                "flash_crc32_after_reconnect": f"{int(after_reset_crc.get('crc', -1)):08x}",
                "flash_dump_matches_after_reconnect": after_reset_match,
                "stored_bytes_after_reconnect": int(after_reset_info.get("stored", -1)),
                "psram_size_after_reconnect": int(after_reset_info.get("psram_size", -1)),
            }
            with summary_output.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=list(summary_row))
                writer.writeheader()
                writer.writerow(summary_row)
        finally:
            if reconnected is not None:
                reconnected.close()

        if not before_reset_match or not after_reset_match:
            raise RuntimeError("flash dump CRC mismatch; see the flash result CSV")
        print(f"144 clips persisted and matched CRC {dataset_crc:08x}")
        print(f"Saved flash records: {clip_output} and {summary_output}")
        return summary_output
    finally:
        if board is not None:
            board.close()


def check_psram_reset_behavior(port: str = "COM7", baud: int = 921600) -> Path:
    """Record whether a PSRAM stream remains available after a board reset."""
    import zlib

    from board_link import Board

    payload = bytes((index * 17 + 3) & 0xFF for index in range(64))
    board = Board(port, baud=baud)
    try:
        before_info = board.info()
        if int(before_info.get("psram_size", 0)) <= 0:
            raise RuntimeError("PSRAM is not detected; set OPI PSRAM and upload the sketch first")
        result = board.stream(
            payload,
            fs=16000,
            fmt="i8",
            feat=False,
            store="psram",
            max_bytes=len(payload),
            speed=0,
            samples_per_packet=64,
        )
        summary = result["board"] or {}
        before_crc = board.crc("psram")
        if (
            int(summary.get("stored", 0)) != len(payload)
            or int(summary.get("store_full", 0)) != 0
            or int(before_crc.get("n", -1)) != len(payload)
            or int(before_crc.get("crc", -1)) != zlib.crc32(payload)
        ):
            raise RuntimeError(f"PSRAM setup probe failed before reset: {summary}, {before_crc}")
    finally:
        board.close()

    # Reopening the CDC port resets the sketch's PSRAM storage pointer/state.
    reconnected = None
    after_info = None
    for attempt in range(2):
        reconnected = Board(port, baud=baud)
        try:
            time.sleep(1.0)
            reconnected.ser.reset_input_buffer()
            after_info = reconnected.info()
            break
        except TimeoutError:
            reconnected.close()
            reconnected = None
            if attempt == 1:
                raise
            time.sleep(0.3)

    try:
        after_crc = reconnected.crc("psram")
        after_dump = reconnected.dump("psram")
        row = {
            "port": port,
            "psram_size_bytes": int(before_info.get("psram_size", 0)),
            "probe_bytes_before_reset": len(payload),
            "crc32_before_reset": f"{int(before_crc.get('crc', -1)):08x}",
            "after_reset_stored_bytes": int(after_info.get("stored", -1)),
            "after_reset_crc_bytes": int(after_crc.get("n", -1)),
            "after_reset_dump_bytes": len(after_dump),
            "logical_record_survived_reset": (
                len(after_dump) == len(payload) and after_dump == payload
            ),
            "interpretation": "The stream record is no longer addressable after the sketch restarts.",
        }
        output = ROOT / "docs" / "mission2" / "data" / "psram_reset_results.csv"
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        print(f"PSRAM record after reset: {'survived' if row['logical_record_survived_reset'] else 'not available'}")
        print(f"Saved reset check: {output}")
        return output
    finally:
        if reconnected is not None:
            reconnected.close()


def plot_silence_spectra(team: int = 24) -> Path:
    """Plot the generated regulator whine and its predicted 8 kHz alias."""
    # Use one deterministic silence clip so differences come from sampling/filtering.
    silence_id = next(
        clip_id for clip_id, label in clip_list(team)
        if label == "_silence"
    )

    # Compare native 48 kHz, unfiltered decimation, and filtered decimation to 8 kHz.
    cases = [
        ("48 kHz, no antialias filter", 48000, False),
        ("8 kHz, no antialias filter", 8000, False),
        ("8 kHz, antialias filter", 8000, True),
    ]

    spectra = []
    for title, fs, antialias in cases:
        x = get_clip(team, silence_id, fs=fs, antialias=antialias)
        # Remove any DC offset before applying the same Hann window to each case.
        x = x - np.mean(x)

        window = np.hanning(len(x))
        magnitude = np.abs(np.fft.rfft(x * window)) / np.sum(window)

        # Convert the FFT to a one sided amplitude spectrum.
        if len(x) % 2 == 0:
            magnitude[1:-1] *= 2
        else:
            magnitude[1:] *= 2

        # rfftfreq returns the frequency associated with each real-FFT bin.
        frequency = np.fft.rfftfreq(len(x), d=1 / fs)
        # Plot amplitude in dB, with a floor to avoid log10(0).
        magnitude_db = 20 * np.log10(np.maximum(magnitude, 1e-12))
        spectra.append((title, fs, antialias, frequency, magnitude_db))

    # The generated regulator whine lies between 5.6 and 7.4 kHz at the source rate.
    frequency_48k = spectra[0][3]
    db_48k = spectra[0][4]
    whine_band = (frequency_48k >= 5600) & (frequency_48k <= 7400)
    true_peak_hz = frequency_48k[whine_band][
        np.argmax(db_48k[whine_band])
    ]

    # At 8 kHz, frequencies fold around multiples of 8 kHz into the 0-4 kHz band.
    alias_hz = abs(true_peak_hz - round(true_peak_hz / 8000) * 8000)
    # Locate the corresponding peak in the unfiltered 8 kHz spectrum for comparison.
    frequency_8k_raw = spectra[1][3]
    db_8k_raw = spectra[1][4]
    alias_band = (frequency_8k_raw >= 500) & (frequency_8k_raw <= 2500)
    observed_alias_hz = frequency_8k_raw[alias_band][
        np.argmax(db_8k_raw[alias_band])
    ]

    # Keep the full 48 kHz view and its narrow whine detail in separate panels.
    plot_cases = [
        ("48 kHz, no antialias filter", spectra[0], (0, 24000), true_peak_hz),
        ("48 kHz, whine-band detail", spectra[0], (5600, 7400), true_peak_hz),
        ("8 kHz, no antialias filter", spectra[1], (0, 4000), alias_hz),
        ("8 kHz, antialias filter", spectra[2], (0, 4000), None),
    ]
    fig, axes = plt.subplots(4, 1, figsize=(10, 12), sharey=True)
    for ax, (title, spectrum, x_limits, marked_peak_hz) in zip(axes, plot_cases):
        _, _, _, frequency, magnitude_db = spectrum
        ax.plot(frequency, magnitude_db, linewidth=0.8)
        ax.set_xlim(*x_limits)
        ax.set_title(title)
        ax.set_xlabel("Frequency (Hz)")
        ax.set_ylabel("Magnitude (dB)")
        ax.grid(True, alpha=0.3)

        if marked_peak_hz is not None:
            ax.axvline(marked_peak_hz, color="red", linestyle="--")

    fig.suptitle(
        f"Silence clip {silence_id}: whine {true_peak_hz:.0f} Hz, "
        f"8 kHz alias {alias_hz:.0f} Hz"
    )
    fig.tight_layout(rect=(0, 0, 1, 0.97))

    # Store the reproducible figure in the Mission 2 plots folder.
    output = ROOT / "docs" / "mission2" / "plots" / "silence_spectra.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    print(f"Whine peak: {true_peak_hz:.0f} Hz")
    print(f"Predicted 8 kHz alias: {alias_hz:.0f} Hz")
    print(f"Observed unfiltered 8 kHz peak: {observed_alias_hz:.0f} Hz")
    print(f"Prediction-to-measurement gap: {observed_alias_hz - alias_hz:.0f} Hz")
    print(f"Saved: {output}")
    return output

class QuantisationTests(unittest.TestCase):
    """Check signed-range clipping for both supported sample widths."""

    def test_quantise_int8_clips_to_signed_range(self) -> None:
        """Verify 8-bit quantisation saturates instead of wrapping."""
        # Values outside full scale should saturate rather than wrap around.
        samples = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])

        # The negative limit includes -128; positive values saturate at +127.
        actual = quantise(samples, bits=8, scale=1.0)

        np.testing.assert_array_equal(actual, [-128, -127, 0, 127, 127])

    def test_quantise_int16_clips_to_signed_range(self) -> None:
        """Verify 16-bit quantisation saturates at its asymmetric endpoints."""
        # Check the matching signed range for 16-bit output.
        samples = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])

        actual = quantise(samples, bits=16, scale=1.0)

        np.testing.assert_array_equal(actual, [-32768, -32767, 0, 32767, 32767])


class PackingTests(unittest.TestCase):
    """Check byte layout and round-trip reconstruction for packed samples."""

    def test_int8_pack_produces_expected_bytes(self) -> None:
        """Verify the packed 8-bit payload preserves signed byte values."""
        # Explicit bytes make the int8 saturation and encoding easy to verify.
        samples = np.array([-2.0, -1.0, 0.0, 1.0])

        payload = pack(samples, bits=8, scale=1.0)

        self.assertEqual(payload, bytes([0x80, 0x81, 0x00, 0x7F]))

    def test_int16_pack_is_little_endian(self) -> None:
        """Verify 16-bit samples are emitted low byte first."""
        # Negative int16 values reveal the expected low-byte-first representation.
        samples = np.array([-2.0, -1.0, 0.0, 1.0, 2.0])

        payload = pack(samples, bits=16, scale=1.0)

        self.assertEqual(
            payload,
            bytes([
                0x00, 0x80,  # -32768 as little-endian int16
                0x01, 0x80,  # -32767
                0x00, 0x00,  # 0
                0xFF, 0x7F,  # +32767
                0xFF, 0x7F,  # positive saturation
            ]),
        )

    def test_unpack_reconstructs_quantised_samples(self) -> None:
        """Verify decoding recovers the quantised values for both sample widths."""
        # Packing then unpacking should recover the quantised approximation, not the exact input.
        samples = np.array([-0.9, -0.25, 0.0, 0.25, 0.9])

        for bits in (8, 16):
            with self.subTest(bits=bits):
                payload = pack(samples, bits=bits, scale=1.0)
                actual = unpack(payload, bits=bits, scale=1.0)
                levels = 2 ** (bits - 1) - 1
                expected = quantise(samples, bits=bits, scale=1.0) / levels

                np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-7)


class SQNRTests(unittest.TestCase):
    """Check the expected quality ordering and clipping accounting in SQNR."""

    def test_int16_has_lower_error_than_int8_for_same_scale(self) -> None:
        """Confirm the wider integer format has less quantisation error."""
        samples = np.array([-0.82, -0.31, -0.07, 0.0, 0.17, 0.44, 0.91])

        int8_result = measure_sqnr(samples, bits=8, scale=1.0)
        int16_result = measure_sqnr(samples, bits=16, scale=1.0)

        self.assertLess(int16_result["error_power"], int8_result["error_power"])

    def test_smaller_int8_scale_reports_clipped_samples(self) -> None:
        """Confirm values beyond the selected scale are counted as clipped."""
        samples = np.array([-1.0, -0.25, 0.0, 0.25, 1.0])

        result = measure_sqnr(samples, bits=8, scale=0.5)

        self.assertEqual(result["clipped_samples"], 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mission 2 offline and storage analysis")
    parser.add_argument("--storage", action="store_true", help="probe SRAM and PSRAM capacity")
    parser.add_argument("--format-analysis", action="store_true", help="compare storage formats on all clips")
    parser.add_argument("--save-all", action="store_true", help="stream and verify all 144 clips in flash")
    parser.add_argument("--psram-reset", action="store_true", help="check PSRAM record availability after reset")
    parser.add_argument("--team", type=int, default=24)
    parser.add_argument("--port", default="COM7", help="board serial port (default: COM7)")
    parser.add_argument("--baud", type=int, default=921600)
    args = parser.parse_args()

    if args.storage:
        measure_storage_capacity(port=args.port, baud=args.baud)
    elif args.format_analysis:
        run_format_selection_analysis(team=args.team)
    elif args.save_all:
        save_all_clips_to_flash(team=args.team, port=args.port, baud=args.baud)
    elif args.psram_reset:
        check_psram_reset_behavior(port=args.port, baud=args.baud)
    else:
        # Direct execution creates offline results, then runs the unit tests.
        plot_silence_spectra(team=args.team)
        run_sqnr_analysis(team=args.team)
        run_format_selection_analysis(team=args.team)
        unittest.main(argv=[sys.argv[0]])
