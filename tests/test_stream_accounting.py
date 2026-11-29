"""Pure count and sample-offset helpers for Mission 4 packet-loss accounting."""

from __future__ import annotations

import math
from typing import Iterable, Sequence


def expected_packet_count(sample_count: int, samples_per_packet: int) -> int:
    """Count sample packets, excluding the separate end-of-stream packet."""
    if sample_count < 0 or samples_per_packet < 1:
        raise ValueError("sample_count must be nonnegative and packet size must be positive")
    return math.ceil(sample_count / samples_per_packet)


def expected_feature_count(sample_count: int, win: int, hop: int) -> int:
    """Count complete feature frames using the README whole-window rule."""
    if sample_count < 0 or win < 2 or hop < 1:
        raise ValueError("sample count, window, and hop must be valid")
    if sample_count < win:
        return 0
    return 1 + (sample_count - win) // hop


def active_skipped_packets(
    sample_count: int, samples_per_packet: int, skipped: Iterable[int]
) -> tuple[int, ...]:
    """Return unique requested skips that refer to real sample packets."""
    total = expected_packet_count(sample_count, samples_per_packet)
    return tuple(sorted({int(seq) for seq in skipped if 0 <= int(seq) < total}))


def received_sample_to_source_sample(
    received_sample: int,
    total_packets: int,
    samples_per_packet: int,
    skipped_packets: Sequence[int],
) -> int:
    """Map a board-counted sample offset to its original offset for known packet skips."""
    if received_sample < 0 or total_packets < 0 or samples_per_packet < 1:
        raise ValueError("sample offset and packet settings must be valid")

    skipped = set(skipped_packets)
    accepted_packet_numbers = [
        seq for seq in range(total_packets) if seq not in skipped
    ]
    packet_index, sample_in_packet = divmod(received_sample, samples_per_packet)
    if packet_index >= len(accepted_packet_numbers):
        raise ValueError("received_sample points beyond the samples accepted by the board")
    # Board offsets compact away missing packets; the original sequence restores that gap.
    return accepted_packet_numbers[packet_index] * samples_per_packet + sample_in_packet


def frame_crosses_known_gap(
    first_sample: int,
    win: int,
    samples_per_packet: int,
    skipped_packets: Sequence[int],
) -> bool:
    """Report whether a frame window spans a removed packet boundary."""
    # Convert each missing source-packet boundary to the board's compact sample coordinate.
    gap_positions = {
        seq * samples_per_packet
        - sum(1 for earlier in skipped_packets if earlier < seq) * samples_per_packet
        for seq in skipped_packets
    }
    return any(first_sample < position < first_sample + win for position in gap_positions)


def clip_frame_records(
    feature_rows: Sequence[Sequence[float]],
    first_samples: Sequence[int],
    clip_id: int,
    label: str,
) -> list[dict[str, object]]:
    """Attach clip identity to each row without deriving it from a sample offset."""
    if len(feature_rows) != len(first_samples):
        raise ValueError("each feature row must have one first_sample value")
    # Clip identity comes from the active clip stream, so packet loss cannot shift later labels.
    return [
        {
            "clip_id": clip_id,
            "label": label,
            "frame_index": frame_index,
            "first_sample": int(first_sample),
            "features": tuple(float(value) for value in values),
        }
        for frame_index, (values, first_sample) in enumerate(zip(feature_rows, first_samples))
    ]
