"""Compare Mission 5 laptop and board features, plot differences, and train a classifier.

Run the board capture first, then run this offline analysis:
    python tests/test_compare_features.py

This creates PNGs and comparison CSVs in docs/mission5 and stores the
nearest-centroid checkpoint and complete metrics at the root of artifacts.
Use --plots-only to rebuild all figures from the saved CSV and JSON files.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from team_audio import CLASSES, clip_list, get_clip
from test_audio_analysis import measure_sqnr, pack, quantise, unpack
from test_feature_extraction import features
from test_measure_settings import FEATURE_FIELDS, SETTINGS


MISSION4_DATA = ROOT / "docs" / "mission4" / "data"
MISSION5_DATA = ROOT / "docs" / "mission5" / "data"
MISSION5_PLOTS = ROOT / "docs" / "mission5" / "plots"
ARTIFACTS = ROOT / "artifacts"
BASELINE_SETTING = "int16_s1_16k_filtered"
DEFAULT_PORT = "COM6"
TEAM = 24
MELS = 40
TRAINING_SEED = 20_261_129
TRAIN_CLIPS_PER_CLASS = 16
SETTING_ORDER = [
    BASELINE_SETTING,
    "int8_s1_16k_filtered",
    "int8_s0.5_16k_filtered",
    "int16_s1_8k_unfiltered",
]
SETTING_LABELS = {
    BASELINE_SETTING: "16 kHz int16\nfiltered",
    "int8_s1_16k_filtered": "16 kHz int8\nS = 1",
    "int8_s0.5_16k_filtered": "16 kHz int8\nS = 0.5",
    "int16_s1_8k_unfiltered": "8 kHz int16\nunfiltered",
}
SETTING_COLORS = {
    BASELINE_SETTING: "#25768c",
    "int8_s1_16k_filtered": "#d18a2f",
    "int8_s0.5_16k_filtered": "#8e67a5",
    "int16_s1_8k_unfiltered": "#a64b4b",
}
COMPARISON_LABELS = {
    "board_vs_laptop": "Board minus laptop",
    "board_vs_same_quantized_numpy": "Board minus same-quantized NumPy",
    "same_quantized_numpy_vs_laptop": "Same-quantized NumPy minus laptop",
}

# The default board feature set was already captured and audited in Mission 4.
ALL_SETTINGS: dict[str, dict[str, Any]] = {
    BASELINE_SETTING: {
        "fs": 16_000,
        "fmt": "i16",
        "scale": 1.0,
        "input_antialias": True,
        "reference_antialias": True,
        "board_source": "docs/mission4/data/labeled_features.csv",
        "port": "COM7",
    },
    **SETTINGS,
}


@lru_cache(maxsize=None)
def cached_clip(team: int, clip_id: int, fs: int, antialias: bool) -> np.ndarray:
    """Reuse deterministic source clips across settings that share a sampling path."""
    return get_clip(team, clip_id, fs=fs, antialias=antialias)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    """Write a complete analysis table with a stable, explicit column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_latest_board_rows(setting_name: str, port: str) -> dict[int, dict[int, np.ndarray]]:
    """Load one complete, newest board capture indexed by clip and frame number."""
    if setting_name == BASELINE_SETTING:
        path = MISSION4_DATA / "labeled_features.csv"
    else:
        path = MISSION5_DATA / "board_features.csv"
    if not path.is_file():
        raise FileNotFoundError(f"Missing board feature data: {path}")

    with path.open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source))
    matching = [
        row for row in rows
        if row.get("setting", BASELINE_SETTING) == setting_name
        and row.get("port", "").upper() == port.upper()
        and row.get("clip_loss_free", row.get("loss_free", "true")).lower() == "true"
    ]
    if not matching:
        raise ValueError(f"No loss-free rows for {setting_name} on {port} in {path}")

    # A new run gets a later timestamp; prefer its rows when a capture was repeated.
    if setting_name != BASELINE_SETTING:
        capture_ids = [row.get("capture_id", "") for row in matching]
        latest_capture = max(capture_ids)
        matching = [row for row in matching if row.get("capture_id", "") == latest_capture]

        # Require a clean audit row for every clip, not just a complete-looking feature table.
        audit_path = MISSION5_DATA / "capture_audit.csv"
        with audit_path.open(newline="", encoding="utf-8-sig") as audit_file:
            audit_rows = [
                row for row in csv.DictReader(audit_file)
                if row.get("capture_id") == latest_capture
                and row.get("setting") == setting_name
                and row.get("port", "").upper() == port.upper()
            ]
        if len(audit_rows) != len(clip_list(TEAM)) or any(
            row.get("loss_free", "").lower() != "true" for row in audit_rows
        ):
            raise ValueError(
                f"Capture audit for {setting_name}/{port} has {len(audit_rows)} rows "
                "or contains a non-loss-free clip"
            )

    # Mission 4 retained the first timeout and the separate recovery attempt.
    latest_rows: dict[tuple[int, int], dict[str, str]] = {}
    for row in matching:
        key = (int(row["clip_id"]), int(row["frame_index"]))
        prior = latest_rows.get(key)
        row_attempt = int(row.get("capture_attempt", row.get("attempt", 1)) or 1)
        prior_attempt = int((prior or {}).get("capture_attempt", (prior or {}).get("attempt", 1)) or 1)
        if prior is None or row_attempt >= prior_attempt:
            latest_rows[key] = row

    # Fail on a missing clip or frame rather than silently biasing the summaries.
    expected_keys = {(clip_id, frame_index) for clip_id, _ in clip_list(TEAM) for frame_index in range(49)}
    if set(latest_rows) != expected_keys:
        missing = sorted(expected_keys - set(latest_rows))[:8]
        extra = sorted(set(latest_rows) - expected_keys)[:8]
        raise ValueError(
            f"Incomplete {setting_name} capture: {len(latest_rows)}/{len(expected_keys)} "
            f"frames; missing examples={missing}, extra examples={extra}"
        )

    grouped: dict[int, dict[int, np.ndarray]] = defaultdict(dict)
    hop = round(int(ALL_SETTINGS[setting_name]["fs"]) * 0.020)
    for (clip_id, frame_index), row in latest_rows.items():
        first_sample = int(row["first_sample"])
        if first_sample != frame_index * hop:
            raise ValueError(
                f"clip {clip_id} frame {frame_index} starts at {first_sample}; "
                f"expected {frame_index * hop} samples"
            )
        grouped[clip_id][frame_index] = np.asarray(
            [float(row[field]) for field in FEATURE_FIELDS], dtype=np.float64
        )
    return grouped


def make_laptop_and_quantized_features(
    team: int,
    clip_id: int,
    setting: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build filtered laptop, same-quantized NumPy, and raw board-input signals."""
    fs = int(setting["fs"])
    win = round(fs * 0.030)
    hop = round(fs * 0.020)
    # The reference may intentionally differ from the board input for unfiltered 8 kHz.
    laptop_signal = cached_clip(
        team,
        clip_id,
        fs=fs,
        antialias=bool(setting["reference_antialias"]),
    )
    board_input = cached_clip(
        team,
        clip_id,
        fs=fs,
        antialias=bool(setting["input_antialias"]),
    )
    laptop_features = features(
        laptop_signal, fs=fs, win=win, hop=hop, nfft=512, mels=MELS
    )

    # Decode the exact bytes format and scale that the ESP32 receives.
    bits = 8 if setting["fmt"] == "i8" else 16
    scale = float(setting["scale"])
    payload = pack(board_input, bits=bits, scale=scale)
    decoded = unpack(payload, bits=bits, scale=scale).astype(np.float32)
    quantized_features = features(
        decoded, fs=fs, win=win, hop=hop, nfft=512, mels=MELS
    )
    return laptop_features, quantized_features, board_input


def frame_matrix(
    clip_id: int,
    board_frames: dict[int, dict[int, np.ndarray]],
    expected_frame_count: int,
) -> np.ndarray:
    """Return the board's ordered feature matrix and check its per-clip frame count."""
    clip_frames = board_frames.get(clip_id, {})
    ordered_indices = sorted(clip_frames)
    if ordered_indices != list(range(expected_frame_count)):
        raise ValueError(
            f"clip {clip_id} has frame indices {ordered_indices[:5]}... "
            f"({len(ordered_indices)}/{expected_frame_count}); recapture loss-free data"
        )
    return np.stack([clip_frames[index] for index in ordered_indices])


def summarize_differences(
    comparison_arrays: dict[tuple[str, str], list[np.ndarray]],
) -> list[dict[str, object]]:
    """Aggregate signed mean, mean absolute, and worst differences by class and band."""
    summary: list[dict[str, object]] = []
    for (setting_name, comparison_name), class_arrays in comparison_arrays.items():
        for class_index, label in enumerate(CLASSES):
            if class_arrays[class_index]:
                matrix = np.concatenate(class_arrays[class_index], axis=0)
            else:
                raise ValueError(f"No comparison frames for {setting_name}/{label}")
            for band_index in range(MELS):
                values = matrix[:, band_index]
                summary.append({
                    "setting": setting_name,
                    "comparison": comparison_name,
                    "label": label,
                    "mel_band": band_index,
                    "frame_count": int(values.size),
                    "mean_signed_difference_db": float(np.mean(values)),
                    "mean_absolute_difference_db": float(np.mean(np.abs(values))),
                    "worst_absolute_difference_db": float(np.max(np.abs(values))),
                })
    return summary


def per_clip_statistics(frame_values: dict[int, np.ndarray]) -> dict[int, np.ndarray]:
    """Concatenate each clip's per-band mean and population standard deviation."""
    return {
        clip_id: np.concatenate(
            (np.mean(matrix, axis=0), np.std(matrix, axis=0, ddof=0))
        )
        for clip_id, matrix in frame_values.items()
    }


def make_split(team: int, seed: int = TRAINING_SEED) -> tuple[list[int], list[int]]:
    """Create a deterministic, class-stratified split without splitting clips."""
    random = np.random.default_rng(seed)
    training_ids: list[int] = []
    test_ids: list[int] = []
    for class_index in range(len(CLASSES)):
        class_ids = np.asarray(
            [clip_id for clip_id, label in clip_list(team) if label == CLASSES[class_index]],
            dtype=np.int64,
        )
        shuffled = random.permutation(class_ids)
        training_ids.extend(int(value) for value in shuffled[:TRAIN_CLIPS_PER_CLASS])
        test_ids.extend(int(value) for value in shuffled[TRAIN_CLIPS_PER_CLASS:])
    return sorted(training_ids), sorted(test_ids)


def fit_nearest_centroid(
    training_vectors: np.ndarray,
    training_labels: list[str],
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Standardize training vectors and compute one nearest-centroid prototype per class."""
    feature_mean = np.mean(training_vectors, axis=0)
    feature_scale = np.std(training_vectors, axis=0, ddof=0)
    # A constant training dimension should contribute no division-by-zero instability.
    feature_scale[feature_scale == 0.0] = 1.0
    normalized = (training_vectors - feature_mean) / feature_scale
    labels = list(CLASSES)
    centroids = np.stack([
        np.mean(
            normalized[np.asarray(training_labels) == label],
            axis=0,
        )
        for label in labels
    ])
    return feature_mean, feature_scale, centroids


def predict_nearest_centroid(
    vectors: np.ndarray,
    feature_mean: np.ndarray,
    feature_scale: np.ndarray,
    centroids: np.ndarray,
) -> list[str]:
    """Assign each standardized vector to the closest Euclidean class centroid."""
    normalized = (vectors - feature_mean) / feature_scale
    squared_distances = np.sum((normalized[:, None, :] - centroids[None, :, :]) ** 2, axis=2)
    return [CLASSES[index] for index in np.argmin(squared_distances, axis=1)]


def classification_metrics(
    expected: list[str],
    predicted: list[str],
) -> dict[str, Any]:
    """Return accuracy, per-class recall, and a labeled confusion matrix."""
    confusion = {truth: {guess: 0 for guess in CLASSES} for truth in CLASSES}
    for truth, guess in zip(expected, predicted):
        confusion[truth][guess] += 1
    per_class = {
        label: confusion[label][label] / sum(confusion[label].values())
        for label in CLASSES
    }
    return {
        "accuracy": sum(truth == guess for truth, guess in zip(expected, predicted)) / len(expected),
        "per_class_accuracy": per_class,
        "confusion_matrix": confusion,
        "test_clip_count": len(expected),
    }


def save_heatmap(
    setting_name: str,
    signed_means: np.ndarray,
    output: Path,
    port: str,
) -> None:
    """Save a PNG heat map of mean signed board-minus-laptop differences."""
    max_abs = max(float(np.max(np.abs(signed_means))), 0.001)
    fig, ax = plt.subplots(figsize=(12.0, 4.8), constrained_layout=True)
    image = ax.imshow(
        signed_means,
        aspect="auto",
        interpolation="nearest",
        cmap="coolwarm",
        norm=TwoSlopeNorm(vmin=-max_abs, vcenter=0.0, vmax=max_abs),
    )
    ax.set_yticks(range(len(CLASSES)), CLASSES)
    ax.set_xticks(range(0, MELS, 2), [str(index) for index in range(0, MELS, 2)])
    ax.set_xlabel("Mel band index")
    ax.set_ylabel("Audio class")
    port_names = {
        "COM6": "CH343 USB-to-UART bridge",
        "COM7": "ESP32-S3 native USB CDC",
    }
    ax.set_title(
        f"Board minus laptop mean log-mel difference: {setting_name}\n"
        f"Board interface: {port} - {port_names.get(port.upper(), 'interface not identified')}"
    )
    fig.colorbar(image, ax=ax, label="Mean signed difference (dB)")
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)


def save_accuracy_plot(metrics_by_setting: dict[str, dict[str, Any]]) -> Path:
    """Plot held-out laptop and board accuracy for every measured setting."""
    names = list(metrics_by_setting)
    display_names = {
        BASELINE_SETTING: "16 kHz int16\nfiltered",
        "int8_s1_16k_filtered": "16 kHz int8\nS = 1",
        "int8_s0.5_16k_filtered": "16 kHz int8\nS = 0.5",
        "int16_s1_8k_unfiltered": "8 kHz int16\nunfiltered",
    }
    positions = np.arange(len(names), dtype=np.float64)
    width = 0.36
    laptop = [metrics_by_setting[name]["laptop_test"]["accuracy"] for name in names]
    board = [metrics_by_setting[name]["board_test"]["accuracy"] for name in names]
    fig, ax = plt.subplots(figsize=(11.5, 5.2), constrained_layout=True)
    ax.bar(positions - width / 2, laptop, width, label="Laptop features", color="#5b8fa8")
    ax.bar(positions + width / 2, board, width, label="Board features", color="#d18a2f")
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("Held-out clip accuracy")
    ax.set_xticks(positions, [display_names[name] for name in names])
    ax.grid(True, axis="y", alpha=0.22)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    ax.set_title("Nearest-centroid classification on held-out clips\nBoard: COM7 baseline, COM6 alternate settings")
    output = MISSION5_PLOTS / "classifier_accuracy.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)
    return output


def save_error_components_plot(
    overall: dict[str, dict[str, float]],
) -> Path:
    """Compare aggregate domain shift, quantization/input, and firmware residuals."""
    names = list(overall)
    display_names = [
        "16 kHz int16 filtered", "16 kHz int8 S=1",
        "16 kHz int8 S=0.5", "8 kHz int16 unfiltered",
    ]
    positions = np.arange(len(names), dtype=np.float64)
    fig, axes = plt.subplots(1, 3, figsize=(14.0, 5.2), constrained_layout=True)

    # Separate axes keep the small firmware residual visible beside the larger input effects.
    panels = [
        ("domain_mean_abs_db", "Board vs laptop\nmean absolute", "#25768c"),
        ("input_effect_mean_abs_db", "Quantization / sampling\nmean absolute", "#d18a2f"),
        ("implementation_worst_abs_db", "Board vs same-quantized NumPy\nworst absolute", "#8e67a5"),
    ]
    for ax, (field, title, color) in zip(axes, panels):
        values = [overall[name][field] for name in names]
        bars = ax.bar(positions, values, color=color, width=0.68)
        ax.set_xticks(positions, display_names, rotation=18, ha="right")
        ax.set_title(title)
        ax.set_ylabel("Difference (dB)")
        ax.grid(True, axis="y", alpha=0.22)
        ax.set_axisbelow(True)
        top = max(values, default=0.0)
        ax.set_ylim(0.0, max(top * 1.25, 0.0003))
        for bar, value in zip(bars, values):
            ax.annotate(
                f"{value:.4f}",
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                fontsize=7,
                rotation=45 if top < 0.01 else 0,
            )
    fig.suptitle(
        "Separating signal-domain and firmware feature differences\n"
        "Board: COM7 baseline, COM6 alternate settings"
    )
    output = MISSION5_PLOTS / "difference_components.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)
    return output


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a UTF-8 CSV into dictionaries and fail clearly when a source is absent."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing Mission 5 analysis input: {path}")
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def csv_bool(value: str) -> bool:
    """Parse the Python-style booleans written in the analysis CSV files."""
    return value.strip().lower() in {"true", "1", "yes"}


def plot_setting_label(setting_name: str, metrics: dict[str, Any]) -> str:
    """Format a short setting label with the serial port used for that capture."""
    setting_label = SETTING_LABELS[setting_name].replace("\n", " ")
    port = metrics["settings"][setting_name]["port"]
    return f"{setting_label} ({port})"


def save_board_feature_relationships() -> list[Path]:
    """Plot class profiles, clip-level distributions, temporal spread, and band correlation."""
    # Use the exact newest loss-free board rows chosen by the comparison pipeline.
    metrics = json.loads((ARTIFACTS / "metrics.json").read_text(encoding="utf-8"))
    frame_rows_by_setting = {
        setting_name: load_latest_board_rows(
            setting_name, str(metrics["settings"][setting_name]["port"])
        )
        for setting_name in SETTING_ORDER
    }
    clip_labels = dict(clip_list(TEAM))
    clip_means: dict[str, dict[int, np.ndarray]] = {}
    clip_temporal_spread: dict[str, dict[int, np.ndarray]] = {}
    for setting_name, frame_rows in frame_rows_by_setting.items():
        clip_means[setting_name] = {}
        clip_temporal_spread[setting_name] = {}
        for clip_id, frames in frame_rows.items():
            matrix = np.stack([frames[index] for index in sorted(frames)])
            clip_means[setting_name][clip_id] = np.mean(matrix, axis=0)
            clip_temporal_spread[setting_name][clip_id] = np.std(matrix, axis=0, ddof=0)

    # Show how average log-mel profiles vary by class and board input condition.
    profile_matrices = []
    for setting_name in SETTING_ORDER:
        profile_matrices.append(np.stack([
            np.mean([
                clip_means[setting_name][clip_id]
                for clip_id, label in clip_labels.items()
                if label == class_name
            ], axis=0)
            for class_name in CLASSES
        ]))
    profile_min = min(float(np.min(matrix)) for matrix in profile_matrices)
    profile_max = max(float(np.max(matrix)) for matrix in profile_matrices)
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.5), constrained_layout=True)
    image = None
    for ax, setting_name, matrix in zip(axes.flat, SETTING_ORDER, profile_matrices):
        image = ax.imshow(
            matrix, aspect="auto", interpolation="nearest", cmap="viridis",
            vmin=profile_min, vmax=profile_max,
        )
        ax.set_yticks(range(len(CLASSES)), CLASSES)
        ax.set_xticks(range(0, MELS, 4), [str(index) for index in range(0, MELS, 4)])
        ax.set_xlabel("Mel band index")
        ax.set_title(plot_setting_label(setting_name, metrics))
    axes[0, 0].set_ylabel("Class")
    axes[1, 0].set_ylabel("Class")
    fig.colorbar(image, ax=axes, label="Mean board log-mel feature (dB)")
    fig.suptitle("Board feature profile by audio class and input setting")
    output = MISSION5_PLOTS / "board_feature_profiles.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    # Compare a clip-level average over mel bands without treating frames as independent clips.
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.0), constrained_layout=True)
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        distributions = [
            [
                float(np.mean(clip_means[setting_name][clip_id]))
                for clip_id, label in clip_labels.items()
                if label == class_name
            ]
            for class_name in CLASSES
        ]
        boxes = ax.boxplot(
            distributions, patch_artist=True, showfliers=False, whis=(10, 90),
        )
        ax.set_xticks(range(1, len(CLASSES) + 1), CLASSES)
        for box, color in zip(boxes["boxes"], ["#5b8fa8"] * len(CLASSES)):
            box.set_facecolor(color)
            box.set_alpha(0.72)
        ax.set_title(plot_setting_label(setting_name, metrics))
        ax.set_ylabel("Per-clip mean across 40 mel bands (dB)")
        ax.tick_params(axis="x", rotation=25)
        ax.grid(True, axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    fig.suptitle("Clip-level feature distributions by class and board setting")
    output = MISSION5_PLOTS / "per_clip_feature_distribution.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    # Track average feature level through each clip; each clip contributes once to the spread.
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.5), constrained_layout=True)
    class_colors = plt.get_cmap("tab10")(np.linspace(0.0, 1.0, len(CLASSES)))
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        setting_frames = frame_rows_by_setting[setting_name]
        time_seconds = np.arange(49, dtype=np.float64) * 0.020
        for class_index, class_name in enumerate(CLASSES):
            trajectories = []
            for clip_id, label in clip_labels.items():
                if label != class_name:
                    continue
                ordered_frames = np.stack([
                    setting_frames[clip_id][frame_index] for frame_index in range(49)
                ])
                trajectories.append(np.mean(ordered_frames, axis=1))
            class_trajectories = np.stack(trajectories)
            mean_trajectory = np.mean(class_trajectories, axis=0)
            standard_error = np.std(class_trajectories, axis=0, ddof=1) / np.sqrt(len(trajectories))
            ax.plot(
                time_seconds, mean_trajectory, color=class_colors[class_index],
                linewidth=1.5, label=class_name,
            )
            ax.fill_between(
                time_seconds, mean_trajectory - standard_error,
                mean_trajectory + standard_error, color=class_colors[class_index], alpha=0.12,
            )
        ax.set_xlabel("Time within one-second clip (s)")
        ax.set_ylabel("Mean log-mel value across bands (dB)")
        ax.set_title(plot_setting_label(setting_name, metrics))
        ax.grid(True, alpha=0.2)
        ax.set_axisbelow(True)
    axes[0, 0].legend(frameon=False, fontsize=8, ncol=2)
    fig.suptitle("Feature trajectory through the clip by class (shading: ±1 SEM)")
    output = MISSION5_PLOTS / "feature_trajectory_by_class.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    # Average each clip's frame-to-frame spread so classes and settings are comparable.
    spread_matrices = []
    for setting_name in SETTING_ORDER:
        spread_matrices.append(np.stack([
            np.mean([
                clip_temporal_spread[setting_name][clip_id]
                for clip_id, label in clip_labels.items()
                if label == class_name
            ], axis=0)
            for class_name in CLASSES
        ]))
    spread_max = max(float(np.max(matrix)) for matrix in spread_matrices)
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.5), constrained_layout=True)
    image = None
    for ax, setting_name, matrix in zip(axes.flat, SETTING_ORDER, spread_matrices):
        image = ax.imshow(
            matrix, aspect="auto", interpolation="nearest", cmap="magma",
            vmin=0.0, vmax=spread_max,
        )
        ax.set_yticks(range(len(CLASSES)), CLASSES)
        ax.set_xticks(range(0, MELS, 4), [str(index) for index in range(0, MELS, 4)])
        ax.set_xlabel("Mel band index")
        ax.set_title(plot_setting_label(setting_name, metrics))
    axes[0, 0].set_ylabel("Class")
    axes[1, 0].set_ylabel("Class")
    fig.colorbar(image, ax=axes, label="Mean within-clip frame standard deviation (dB)")
    fig.suptitle("Temporal feature variation by class and board setting")
    output = MISSION5_PLOTS / "within_clip_feature_variability.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    # Correlations are computed over 144 clip means, not 7,056 correlated frames.
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 12.0), constrained_layout=True)
    image = None
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        vectors = np.stack([
            clip_means[setting_name][clip_id]
            for clip_id, _label in clip_list(TEAM)
        ])
        correlation = np.corrcoef(vectors, rowvar=False)
        correlation = np.nan_to_num(correlation, nan=0.0)
        np.fill_diagonal(correlation, 1.0)
        image = ax.imshow(
            correlation, aspect="equal", interpolation="nearest", cmap="coolwarm",
            vmin=-1.0, vmax=1.0,
        )
        ax.set_xticks(range(0, MELS, 5), [str(index) for index in range(0, MELS, 5)])
        ax.set_yticks(range(0, MELS, 5), [str(index) for index in range(0, MELS, 5)])
        ax.set_xlabel("Mel band index")
        ax.set_ylabel("Mel band index")
        ax.set_title(plot_setting_label(setting_name, metrics))
    fig.colorbar(image, ax=axes, label="Pearson correlation across per-clip means")
    fig.suptitle("Relationships among mel-band features across clips")
    output = MISSION5_PLOTS / "feature_band_correlations.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)

    # Correlate the full 80-dimensional classifier input: 40 clip means and 40 spreads.
    feature_positions = np.arange(0, 80, 10)
    feature_tick_labels = [
        f"mean {band}" if position < MELS else f"std {band}"
        for position in feature_positions
        for band in [position if position < MELS else position - MELS]
    ]
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 12.0), constrained_layout=True)
    image = None
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        vectors = np.stack([
            np.concatenate((clip_means[setting_name][clip_id], clip_temporal_spread[setting_name][clip_id]))
            for clip_id, _label in clip_list(TEAM)
        ])
        correlation = np.corrcoef(vectors, rowvar=False)
        correlation = np.nan_to_num(correlation, nan=0.0)
        np.fill_diagonal(correlation, 1.0)
        image = ax.imshow(
            correlation, aspect="equal", interpolation="nearest", cmap="coolwarm",
            vmin=-1.0, vmax=1.0,
        )
        ax.set_xticks(feature_positions, feature_tick_labels, rotation=35, ha="right")
        ax.set_yticks(feature_positions, feature_tick_labels)
        ax.set_xlabel("Per-clip model feature")
        ax.set_ylabel("Per-clip model feature")
        ax.set_title(plot_setting_label(setting_name, metrics))
    fig.colorbar(image, ax=axes, label="Pearson correlation across 144 clips")
    fig.suptitle("Correlations among the 80 board classifier inputs")
    output = MISSION5_PLOTS / "classifier_feature_correlations.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)
    return [
        MISSION5_PLOTS / "board_feature_profiles.png",
        MISSION5_PLOTS / "per_clip_feature_distribution.png",
        MISSION5_PLOTS / "feature_trajectory_by_class.png",
        MISSION5_PLOTS / "within_clip_feature_variability.png",
        MISSION5_PLOTS / "feature_band_correlations.png",
        MISSION5_PLOTS / "classifier_feature_correlations.png",
    ]


def save_all_signed_difference_plots(
    difference_rows: list[dict[str, str]], metrics: dict[str, Any]
) -> list[Path]:
    """Plot class- and band-level signed gaps for every comparison and setting."""
    outputs: list[Path] = []
    lookup = {
        (row["setting"], row["comparison"], row["label"], int(row["mel_band"])): float(
            row["mean_signed_difference_db"]
        )
        for row in difference_rows
    }

    # Keep the two non-domain components visible on scales suited to their magnitudes.
    comparisons = (
        "board_vs_same_quantized_numpy",
        "same_quantized_numpy_vs_laptop",
    )
    for comparison in comparisons:
        matrices = {
            setting_name: np.asarray([
                [lookup[(setting_name, comparison, label, band)] for band in range(MELS)]
                for label in CLASSES
            ])
            for setting_name in SETTING_ORDER
        }
        max_abs = max(float(np.max(np.abs(matrix))) for matrix in matrices.values())
        max_abs = max(max_abs, 1e-6)
        fig, axes = plt.subplots(2, 2, figsize=(14.0, 8.2), constrained_layout=True)
        image = None
        for ax, setting_name in zip(axes.flat, SETTING_ORDER):
            image = ax.imshow(
                matrices[setting_name], aspect="auto", interpolation="nearest",
                cmap="coolwarm",
                norm=TwoSlopeNorm(vmin=-max_abs, vcenter=0.0, vmax=max_abs),
            )
            ax.set_yticks(range(len(CLASSES)), CLASSES)
            ax.set_xticks(range(0, MELS, 4), [str(index) for index in range(0, MELS, 4)])
            ax.set_xlabel("Mel band index")
            port = str(metrics["settings"][setting_name]["port"])
            ax.set_title(f"{SETTING_LABELS[setting_name].replace(chr(10), ' ')} - {port}")
        axes[0, 0].set_ylabel("Class")
        axes[1, 0].set_ylabel("Class")
        fig.colorbar(image, ax=axes, label="Mean signed difference (dB)")
        fig.suptitle(f"{COMPARISON_LABELS[comparison]} by class and mel band")
        filename = f"signed_difference_{comparison}.png"
        output = MISSION5_PLOTS / filename
        fig.savefig(output, dpi=180, facecolor="white")
        plt.close(fig)
        outputs.append(output)
    return outputs


def save_feature_error_relationships(
    difference_rows: list[dict[str, str]], metrics: dict[str, Any]
) -> list[Path]:
    """Compare absolute feature errors by mel band and class for all three gaps."""
    lookup: dict[tuple[str, str, str, int], dict[str, float]] = {}
    for row in difference_rows:
        key = (row["setting"], row["comparison"], row["label"], int(row["mel_band"]))
        lookup[key] = {
            "mean": float(row["mean_absolute_difference_db"]),
            "worst": float(row["worst_absolute_difference_db"]),
        }

    # One row per comparison makes the mean and worst error patterns easy to contrast.
    fig, axes = plt.subplots(3, 2, figsize=(15.0, 13.0), constrained_layout=True)
    for comparison_index, comparison in enumerate(COMPARISON_LABELS):
        for column_index, error_kind in enumerate(("mean", "worst")):
            ax = axes[comparison_index, column_index]
            for setting_name in SETTING_ORDER:
                values = [
                    np.mean([
                        lookup[(setting_name, comparison, label, band)][error_kind]
                        for label in CLASSES
                    ]) if error_kind == "mean" else max(
                        lookup[(setting_name, comparison, label, band)][error_kind]
                        for label in CLASSES
                    )
                    for band in range(MELS)
                ]
                # The implementation residual is far smaller, so log scale keeps each line visible.
                safe_values = np.maximum(np.asarray(values, dtype=np.float64), 1e-9)
                ax.plot(
                    range(MELS), safe_values, marker=".", markersize=3,
                    linewidth=1.2, color=SETTING_COLORS[setting_name],
                    label=plot_setting_label(setting_name, metrics),
                )
            ax.set_yscale("log")
            ax.set_xlabel("Mel band index")
            ax.set_ylabel("Absolute difference (dB, log scale)")
            ax.set_title(
                f"{COMPARISON_LABELS[comparison]} - "
                f"{'mean over classes' if error_kind == 'mean' else 'maximum over classes'}"
            )
            ax.grid(True, which="both", alpha=0.2)
            ax.set_axisbelow(True)
            if comparison_index == 0 and column_index == 0:
                ax.legend(frameon=False, fontsize=7)
    fig.suptitle("Absolute feature error across mel bands, classes, and board settings")
    output_by_band = MISSION5_PLOTS / "feature_error_by_band.png"
    fig.savefig(output_by_band, dpi=180, facecolor="white")
    plt.close(fig)

    # Per-class heat maps reveal which labels contribute most to each setting's error.
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.4), constrained_layout=True)
    for ax, comparison in zip(axes, COMPARISON_LABELS):
        matrix = np.asarray([
            [
                np.mean([
                    lookup[(setting_name, comparison, label, band)]["mean"]
                    for band in range(MELS)
                ])
                for setting_name in SETTING_ORDER
            ]
            for label in CLASSES
        ])
        vmax = max(float(np.max(matrix)), 1e-9)
        image = ax.imshow(matrix, aspect="auto", interpolation="nearest", cmap="magma", vmin=0.0, vmax=vmax)
        ax.set_yticks(range(len(CLASSES)), CLASSES)
        ax.set_xticks(range(len(SETTING_ORDER)), [
            plot_setting_label(name, metrics) for name in SETTING_ORDER
        ], rotation=32, ha="right")
        ax.set_title(COMPARISON_LABELS[comparison])
        for row_index in range(len(CLASSES)):
            for column_index in range(len(SETTING_ORDER)):
                ax.text(
                    column_index, row_index, f"{matrix[row_index, column_index]:.2g}",
                    ha="center", va="center", fontsize=7,
                    color="white" if matrix[row_index, column_index] < vmax * 0.48 else "black",
                )
    axes[0].set_ylabel("Audio class")
    fig.colorbar(image, ax=axes, label="Mean absolute difference across bands (dB)")
    fig.suptitle("Mean absolute feature error by class and board setting")
    output_by_class = MISSION5_PLOTS / "feature_error_by_class.png"
    fig.savefig(output_by_class, dpi=180, facecolor="white")
    plt.close(fig)
    return [output_by_band, output_by_class]


def confusion_matrix(
    rows: list[dict[str, str]], truth_field: str, prediction_field: str,
) -> np.ndarray:
    """Count predictions into a consistently class-ordered confusion matrix."""
    indices = {label: index for index, label in enumerate(CLASSES)}
    matrix = np.zeros((len(CLASSES), len(CLASSES)), dtype=np.int64)
    for row in rows:
        matrix[indices[row[truth_field]]][indices[row[prediction_field]]] += 1
    return matrix


def save_classifier_relationships(
    prediction_rows: list[dict[str, str]], metrics: dict[str, Any]
) -> list[Path]:
    """Plot confusion, per-class recall, paired prediction agreement, and correctness overlap."""
    settings_rows = {
        setting_name: [row for row in prediction_rows if row["setting"] == setting_name]
        for setting_name in SETTING_ORDER
    }

    # Truth-by-prediction matrices compare the same held-out clips in both domains.
    fig, axes = plt.subplots(4, 2, figsize=(13.5, 18.0), constrained_layout=True)
    for row_index, setting_name in enumerate(SETTING_ORDER):
        selected = settings_rows[setting_name]
        for column_index, (domain, field) in enumerate((
            ("Laptop", "laptop_prediction"), ("Board", "board_prediction")
        )):
            ax = axes[row_index, column_index]
            matrix = confusion_matrix(selected, "label", field)
            image = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=max(8, int(np.max(matrix))))
            ax.set_xticks(range(len(CLASSES)), CLASSES, rotation=30, ha="right")
            ax.set_yticks(range(len(CLASSES)), CLASSES)
            ax.set_xlabel("Predicted class")
            ax.set_ylabel("True class")
            accuracy = metrics["settings"][setting_name][f"{domain.lower()}_test"]["accuracy"]
            ax.set_title(
                f"{SETTING_LABELS[setting_name].replace(chr(10), ' ')} - {domain} "
                f"({accuracy:.1%}, {metrics['settings'][setting_name]['port']})"
            )
            for truth_index in range(len(CLASSES)):
                for prediction_index in range(len(CLASSES)):
                    value = matrix[truth_index, prediction_index]
                    ax.text(
                        prediction_index, truth_index, str(value),
                        ha="center", va="center", fontsize=7,
                        color="white" if value >= 5 else "#1b1b1b",
                    )
    fig.suptitle("Held-out confusion matrices by feature source and input setting")
    confusion_path = MISSION5_PLOTS / "classifier_confusion_matrices.png"
    fig.savefig(confusion_path, dpi=180, facecolor="white")
    plt.close(fig)

    # Per-class correctness is recall because every class has the same number of held-out clips.
    fig, axes = plt.subplots(2, 2, figsize=(14.0, 8.7), constrained_layout=True)
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        selected = settings_rows[setting_name]
        laptop_rates = [
            np.mean([
                csv_bool(row["laptop_correct"])
                for row in selected if row["label"] == label
            ])
            for label in CLASSES
        ]
        board_rates = [
            np.mean([
                csv_bool(row["board_correct"])
                for row in selected if row["label"] == label
            ])
            for label in CLASSES
        ]
        positions = np.arange(len(CLASSES))
        width = 0.38
        ax.bar(positions - width / 2, laptop_rates, width, label="Laptop", color="#5b8fa8")
        ax.bar(positions + width / 2, board_rates, width, label="Board", color="#d18a2f")
        ax.set_xticks(positions, CLASSES, rotation=25, ha="right")
        ax.set_ylim(0.0, 1.05)
        ax.set_ylabel("Per-class accuracy")
        ax.set_title(plot_setting_label(setting_name, metrics))
        ax.grid(True, axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    axes[0, 0].legend(frameon=False)
    fig.suptitle("Held-out accuracy by class: laptop and board features")
    per_class_path = MISSION5_PLOTS / "classifier_per_class_accuracy.png"
    fig.savefig(per_class_path, dpi=180, facecolor="white")
    plt.close(fig)

    # Cross-tabulate board predictions against laptop predictions for paired clips.
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 12.0), constrained_layout=True)
    for ax, setting_name in zip(axes.flat, SETTING_ORDER):
        selected = settings_rows[setting_name]
        pair_rows = [
            {"label": row["laptop_prediction"], "board": row["board_prediction"]}
            for row in selected
        ]
        matrix = confusion_matrix(pair_rows, "label", "board")
        agreement = float(np.trace(matrix)) / max(int(np.sum(matrix)), 1)
        image = ax.imshow(matrix, cmap="Purples", vmin=0, vmax=max(8, int(np.max(matrix))))
        ax.set_xticks(range(len(CLASSES)), CLASSES, rotation=30, ha="right")
        ax.set_yticks(range(len(CLASSES)), CLASSES)
        ax.set_xlabel("Board prediction")
        ax.set_ylabel("Laptop prediction")
        ax.set_title(
            f"{SETTING_LABELS[setting_name].replace(chr(10), ' ')} - "
            f"agreement {agreement:.1%} ({metrics['settings'][setting_name]['port']})"
        )
        for row_index in range(len(CLASSES)):
            for column_index in range(len(CLASSES)):
                value = matrix[row_index, column_index]
                ax.text(
                    column_index, row_index, str(value),
                    ha="center", va="center", fontsize=7,
                    color="white" if value >= 5 else "#1b1b1b",
                )
    fig.colorbar(image, ax=axes, label="Held-out clip count")
    fig.suptitle("Agreement between laptop and board predictions on paired clips")
    agreement_path = MISSION5_PLOTS / "laptop_board_prediction_agreement.png"
    fig.savefig(agreement_path, dpi=180, facecolor="white")
    plt.close(fig)

    # Separate clips both sources classify correctly from one-sided and shared errors.
    outcome_names = ("Both correct", "Laptop only", "Board only", "Both wrong")
    outcome_colors = ("#4a9b69", "#d4a33a", "#4c85b8", "#bb5b5b")
    outcome_counts = []
    for setting_name in SETTING_ORDER:
        counts = np.zeros(4, dtype=np.int64)
        for row in settings_rows[setting_name]:
            laptop_ok = csv_bool(row["laptop_correct"])
            board_ok = csv_bool(row["board_correct"])
            outcome_index = 0 if laptop_ok and board_ok else 1 if laptop_ok else 2 if board_ok else 3
            counts[outcome_index] += 1
        outcome_counts.append(counts)
    fig, ax = plt.subplots(figsize=(11.5, 6.0), constrained_layout=False)
    fig.subplots_adjust(left=0.27, right=0.98, top=0.88, bottom=0.22)
    left = np.zeros(len(SETTING_ORDER), dtype=np.int64)
    for outcome_index, (name, color) in enumerate(zip(outcome_names, outcome_colors)):
        values = np.asarray([counts[outcome_index] for counts in outcome_counts])
        ax.barh(range(len(SETTING_ORDER)), values, left=left, label=name, color=color)
        for setting_index, value in enumerate(values):
            if value >= 3:
                ax.text(left[setting_index] + value / 2, setting_index, str(value),
                        ha="center", va="center", color="white", fontsize=8)
        left += values
    ax.set_yticks(range(len(SETTING_ORDER)), [
        plot_setting_label(name, metrics) for name in SETTING_ORDER
    ])
    ax.set_xlim(0, 48)
    ax.set_xlabel("Held-out clip count (48 per setting)")
    ax.set_title("Paired laptop and board classification outcomes")
    ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    ax.grid(True, axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    outcomes_path = MISSION5_PLOTS / "paired_classification_outcomes.png"
    fig.savefig(outcomes_path, dpi=180, facecolor="white")
    plt.close(fig)
    return [confusion_path, per_class_path, agreement_path, outcomes_path]


def save_capture_integrity_plot(
    audit_rows: list[dict[str, str]], metrics: dict[str, Any]
) -> Path:
    """Summarize clean capture attempts and transport/feature loss counters by setting."""
    names = [name for name in SETTING_ORDER if any(row["setting"] == name for row in audit_rows)]
    clean_counts = []
    failed_counts = []
    issue_counts = {name: [] for name in names}
    issue_fields = (
        "board_seq_gaps", "board_bad_crc", "return_bad_crc", "lost_features",
    )
    for setting_name in names:
        selected = [row for row in audit_rows if row["setting"] == setting_name]
        clean_counts.append(sum(csv_bool(row["loss_free"]) for row in selected))
        failed_counts.append(sum(not csv_bool(row["loss_free"]) for row in selected))
        missing_packets = sum(max(0, int(row["expected_packets"]) - int(row["packets_sent"])) for row in selected)
        missing_features = sum(max(0, int(row["expected_features"]) - int(row["received_features"])) for row in selected)
        issue_counts[setting_name] = [
            missing_packets,
            missing_features,
            *[sum(int(row[field] or 0) for row in selected) for field in issue_fields],
        ]

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), constrained_layout=True)
    positions = np.arange(len(names))
    axes[0].bar(positions, clean_counts, color="#4a9b69", label="Loss-free attempts")
    axes[0].bar(positions, failed_counts, bottom=clean_counts, color="#bb5b5b", label="Failed attempts")
    axes[0].set_xticks(positions, [
        plot_setting_label(name, metrics) for name in names
    ], rotation=24, ha="right")
    axes[0].set_ylabel("Capture audit rows")
    axes[0].set_title("Capture completion (green clean, red failed)")
    axes[0].grid(True, axis="y", alpha=0.2)
    axes[0].set_axisbelow(True)
    for index, (clean, failed) in enumerate(zip(clean_counts, failed_counts)):
        total = clean + failed
        axes[0].annotate(
            f"{clean}/{total}",
            (index, max(total - 12, 2)),
            ha="center", va="center", fontsize=8, color="white", fontweight="bold",
        )

    total_issues = [sum(issue_counts[name]) for name in names]
    axes[1].bar(positions, total_issues, color=[SETTING_COLORS[name] for name in names])
    axes[1].set_xticks(positions, [plot_setting_label(name, metrics) for name in names], rotation=24, ha="right")
    axes[1].set_ylim(0.0, max(max(total_issues, default=0) * 1.2, 1.0))
    axes[1].set_ylabel("Total loss and CRC events")
    axes[1].set_title("Combined packet, frame, sequence, and CRC issues")
    for index, count in enumerate(total_issues):
        axes[1].annotate(str(count), (index, 0.04), ha="center", va="bottom", fontsize=9)
    axes[1].grid(True, axis="y", alpha=0.2)
    axes[1].set_axisbelow(True)
    fig.suptitle("Mission 5 alternate-setting capture integrity (COM6 - CH343 bridge)")
    output = MISSION5_PLOTS / "capture_integrity.png"
    fig.savefig(output, dpi=180, facecolor="white")
    plt.close(fig)
    return output


def save_input_quality_plot(
    quality_rows: list[dict[str, str]], metrics: dict[str, Any]
) -> list[Path]:
    """Compare input SQNR, clipping, and raw byte rate alongside board accuracy."""
    quality_by_setting = {row["setting"]: row for row in quality_rows}
    names = [name for name in SETTING_ORDER if name in quality_by_setting]
    positions = np.arange(len(names))
    labels = [plot_setting_label(name, metrics) for name in names]

    # The three panels show data-quality trade-offs without combining unlike units.
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), constrained_layout=True)
    payload = [int(quality_by_setting[name]["raw_payload_bytes_per_second"]) for name in names]
    sqnr = [float(quality_by_setting[name]["input_sqnr_db"]) for name in names]
    clipped = [float(quality_by_setting[name]["clipped_percent"]) for name in names]
    clipped_counts = [int(quality_by_setting[name]["clipped_samples"]) for name in names]
    bar_colors = [SETTING_COLORS[name] for name in names]
    panels = [
        ("Raw input payload", payload, "Payload (bytes/second)", "Payload rate by setting"),
        ("Input quantization SQNR", sqnr, "SQNR (dB)", "Quantization signal-to-noise ratio"),
        ("Clipped input samples", clipped, "Clipped samples (%)", "Clipping after format and scale"),
    ]
    for panel_index, (title, values, ylabel, subtitle) in enumerate(panels):
        ax = axes[panel_index]
        bars = ax.bar(positions, values, color=bar_colors)
        ax.set_xticks(positions, labels, rotation=25, ha="right")
        ax.set_ylabel(ylabel)
        ax.set_title(subtitle)
        ax.grid(True, axis="y", alpha=0.2)
        ax.set_axisbelow(True)
        for index, (bar, value) in enumerate(zip(bars, values)):
            label = f"{value:.4f}%\n{clipped_counts[index]:,} samples" if panel_index == 2 else f"{value:,.0f}" if panel_index == 0 else f"{value:.2f}"
            ax.annotate(
                label, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7,
            )
        if panel_index == 2:
            ax.set_ylim(0, max(max(clipped, default=0.0) * 1.5, 0.02))
    fig.suptitle("Input precision and transport cost by board setting")
    quality_plot = MISSION5_PLOTS / "input_quality_tradeoffs.png"
    fig.savefig(quality_plot, dpi=180, facecolor="white")
    plt.close(fig)

    # Compare the measured payload rate directly with held-out board accuracy.
    fig, ax = plt.subplots(figsize=(9.0, 5.7), constrained_layout=True)
    for setting_name in names:
        payload_rate = int(quality_by_setting[setting_name]["raw_payload_bytes_per_second"])
        accuracy = float(metrics["settings"][setting_name]["board_test"]["accuracy"])
        ax.scatter(
            payload_rate, accuracy, s=90, color=SETTING_COLORS[setting_name],
            marker="o" if quality_by_setting[setting_name]["format"] == "i16" else "s",
            edgecolor="white", linewidth=0.8, zorder=3,
        )
        ax.annotate(
            plot_setting_label(setting_name, metrics),
            (payload_rate, accuracy), xytext=(8, 5), textcoords="offset points",
            fontsize=8,
        )
    ax.set_xlabel("Raw input payload (bytes/second)")
    ax.set_ylabel("Held-out board accuracy")
    ax.set_ylim(0.0, 1.0)
    ax.set_title("Board classification accuracy versus input payload")
    ax.grid(True, alpha=0.22)
    ax.set_axisbelow(True)
    accuracy_path = MISSION5_PLOTS / "board_accuracy_vs_payload.png"
    fig.savefig(accuracy_path, dpi=180, facecolor="white")
    plt.close(fig)
    return [quality_plot, accuracy_path]


def generate_all_plots_from_saved_data() -> list[Path]:
    """Rebuild every Mission 5 figure from saved CSV and JSON data without recapture."""
    difference_rows = read_csv_rows(MISSION5_DATA / "feature_difference_summary.csv")
    prediction_rows = read_csv_rows(MISSION5_DATA / "classifier_predictions.csv")
    audit_rows = read_csv_rows(MISSION5_DATA / "capture_audit.csv")
    quality_rows = read_csv_rows(MISSION5_DATA / "input_quality.csv")
    metrics_path = ARTIFACTS / "metrics.json"
    if not metrics_path.is_file():
        raise FileNotFoundError(f"Missing Mission 5 metrics: {metrics_path}")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

    # Retain the four original board-versus-laptop maps and accuracy summary.
    lookup = {
        (row["setting"], row["comparison"], row["label"], int(row["mel_band"])): float(
            row["mean_signed_difference_db"]
        )
        for row in difference_rows
    }
    outputs: list[Path] = []
    for setting_name in SETTING_ORDER:
        matrix = np.asarray([
            [lookup[(setting_name, "board_vs_laptop", label, band)] for band in range(MELS)]
            for label in CLASSES
        ])
        safe_name = setting_name.replace(".", "p")
        output = MISSION5_PLOTS / f"feature_difference_{safe_name}.png"
        save_heatmap(
            setting_name, matrix, output, str(metrics["settings"][setting_name]["port"])
        )
        outputs.append(output)
    outputs.append(save_accuracy_plot(metrics["settings"]))
    overall = {
        setting_name: metrics["settings"][setting_name]["feature_difference"]
        for setting_name in SETTING_ORDER
    }
    outputs.append(save_error_components_plot(overall))

    # Add every additional relationship supported by the persisted Mission 5 tables.
    outputs.extend(save_board_feature_relationships())
    outputs.extend(save_all_signed_difference_plots(difference_rows, metrics))
    outputs.extend(save_feature_error_relationships(difference_rows, metrics))
    outputs.extend(save_classifier_relationships(prediction_rows, metrics))
    outputs.append(save_capture_integrity_plot(audit_rows, metrics))
    outputs.extend(save_input_quality_plot(quality_rows, metrics))
    return outputs


def save_model_checkpoint(
    feature_mean: np.ndarray,
    feature_scale: np.ndarray,
    centroids: np.ndarray,
    training_ids: list[int],
) -> Path:
    """Write the trained nearest-centroid parameters as a PyTorch checkpoint."""
    try:
        import torch
    except ImportError as error:
        raise RuntimeError(
            "PyTorch is required to save artifacts/model.pt; install requirements.txt"
        ) from error

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "model_type": "nearest_centroid",
        "feature_definition": "concatenated per-clip mean and population standard deviation of 40 log-mel bands",
        "class_labels": list(CLASSES),
        "feature_mean": torch.as_tensor(feature_mean, dtype=torch.float32),
        "feature_scale": torch.as_tensor(feature_scale, dtype=torch.float32),
        "centroids": torch.as_tensor(centroids, dtype=torch.float32),
        "training_clip_ids": list(training_ids),
        "training_seed": TRAINING_SEED,
    }
    output = ARTIFACTS / "model.pt"
    torch.save(checkpoint, output)
    return output


def run_analysis(team: int = TEAM, port: str = DEFAULT_PORT) -> dict[str, Any]:
    """Compare all board settings, generate plots, train the model, and save results."""
    MISSION5_DATA.mkdir(parents=True, exist_ok=True)
    MISSION5_PLOTS.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    clips = clip_list(team)
    labels_by_clip = dict(clips)
    train_ids, test_ids = make_split(team)

    # The model is trained once on original filtered laptop features at 16 kHz.
    laptop_by_setting: dict[str, dict[int, np.ndarray]] = {}
    input_quality_rows: list[dict[str, object]] = []
    quantized_reference: dict[tuple[str, int], np.ndarray] = {}
    for setting_name, setting in ALL_SETTINGS.items():
        laptop_by_setting[setting_name] = {}
        quality_signals: list[np.ndarray] = []
        for clip_id, _label in clips:
            laptop_frames, same_quantized_frames, board_input = make_laptop_and_quantized_features(
                team, clip_id, setting
            )
            laptop_by_setting[setting_name][clip_id] = laptop_frames
            quantized_reference[(setting_name, clip_id)] = same_quantized_frames
            quality_signals.append(board_input.astype(np.float64))

        quality = measure_sqnr(
            np.concatenate(quality_signals),
            bits=8 if setting["fmt"] == "i8" else 16,
            scale=float(setting["scale"]),
        )
        input_quality_rows.append({
            "setting": setting_name,
            "format": setting["fmt"],
            "scale": setting["scale"],
            "sample_rate_hz": setting["fs"],
            "antialias_on_board_input": setting["input_antialias"],
            "input_samples": quality["total_samples"],
            "clipped_samples": quality["clipped_samples"],
            "clipped_percent": quality["clipped_percent"],
            "input_sqnr_db": quality["sqnr_db"],
            "raw_payload_bytes_per_second": int(setting["fs"]) * (8 if setting["fmt"] == "i8" else 16) // 8,
        })

    write_csv(
        MISSION5_DATA / "input_quality.csv",
        list(input_quality_rows[0]),
        input_quality_rows,
    )

    board_by_setting: dict[str, dict[int, dict[int, np.ndarray]]] = {}
    comparison_arrays: dict[tuple[str, str], list[list[np.ndarray]]] = {}
    overall: dict[str, dict[str, float]] = {}
    difference_rows: list[dict[str, object]] = []

    for setting_name, setting in ALL_SETTINGS.items():
        capture_port = str(setting.get("port", port))
        board_frames = load_latest_board_rows(setting_name, capture_port)
        board_by_setting[setting_name] = board_frames
        win = round(int(setting["fs"]) * 0.030)
        hop = round(int(setting["fs"]) * 0.020)
        domain_matrices: list[np.ndarray] = []
        quantized_matrices: list[np.ndarray] = []
        input_matrices: list[np.ndarray] = []
        class_comparison_lists = {
            comparison: [[] for _ in CLASSES]
            for comparison in (
                "board_vs_laptop",
                "board_vs_same_quantized_numpy",
                "same_quantized_numpy_vs_laptop",
            )
        }

        for clip_id, label in clips:
            board_matrix = frame_matrix(
                clip_id,
                board_frames,
                expected_frame_count=len(laptop_by_setting[setting_name][clip_id]),
            )
            laptop_matrix = laptop_by_setting[setting_name][clip_id]
            quantized_matrix = quantized_reference[(setting_name, clip_id)]
            if not (board_matrix.shape == laptop_matrix.shape == quantized_matrix.shape):
                raise ValueError(f"Feature shape mismatch for {setting_name}, clip {clip_id}")

            # Keep each source of error separate so a mismatch has an interpretable cause.
            domain_difference = board_matrix - laptop_matrix
            implementation_difference = board_matrix - quantized_matrix
            input_difference = quantized_matrix - laptop_matrix
            class_index = CLASSES.index(label)
            class_comparison_lists["board_vs_laptop"][class_index].append(domain_difference)
            class_comparison_lists["board_vs_same_quantized_numpy"][class_index].append(implementation_difference)
            class_comparison_lists["same_quantized_numpy_vs_laptop"][class_index].append(input_difference)
            domain_matrices.append(domain_difference)
            quantized_matrices.append(implementation_difference)
            input_matrices.append(input_difference)

        for comparison_name, class_arrays in class_comparison_lists.items():
            comparison_arrays[(setting_name, comparison_name)] = class_arrays
        domain_all = np.concatenate(domain_matrices, axis=0)
        implementation_all = np.concatenate(quantized_matrices, axis=0)
        input_all = np.concatenate(input_matrices, axis=0)
        overall[setting_name] = {
            "domain_mean_abs_db": float(np.mean(np.abs(domain_all))),
            "domain_worst_abs_db": float(np.max(np.abs(domain_all))),
            "implementation_mean_abs_db": float(np.mean(np.abs(implementation_all))),
            "implementation_worst_abs_db": float(np.max(np.abs(implementation_all))),
            "input_effect_mean_abs_db": float(np.mean(np.abs(input_all))),
            "input_effect_worst_abs_db": float(np.max(np.abs(input_all))),
        }

        # The heat map shows signed mean bias for each label and mel band.
        signed_means = np.stack([
            np.mean(np.concatenate(class_comparison_lists["board_vs_laptop"][index], axis=0), axis=0)
            for index in range(len(CLASSES))
        ])
        safe_name = setting_name.replace(".", "p")
        save_heatmap(
            setting_name,
            signed_means,
            MISSION5_PLOTS / f"feature_difference_{safe_name}.png",
            capture_port,
        )

    # Convert all comparison tensors to one long table with one row per class and band.
    for row in summarize_differences(comparison_arrays):
        difference_rows.append(row)
    write_csv(
        MISSION5_DATA / "feature_difference_summary.csv",
        [
            "setting", "comparison", "label", "mel_band", "frame_count",
            "mean_signed_difference_db", "mean_absolute_difference_db",
            "worst_absolute_difference_db",
        ],
        difference_rows,
    )

    # Form training vectors from the baseline laptop clips only, then freeze the split and scaler.
    baseline_clip_vectors = per_clip_statistics(laptop_by_setting[BASELINE_SETTING])
    training_vectors = np.stack([baseline_clip_vectors[clip_id] for clip_id in train_ids])
    training_labels = [labels_by_clip[clip_id] for clip_id in train_ids]
    feature_mean, feature_scale, centroids = fit_nearest_centroid(
        training_vectors, training_labels
    )

    metrics_by_setting: dict[str, dict[str, Any]] = {}
    predictions_rows: list[dict[str, object]] = []
    test_labels = [labels_by_clip[clip_id] for clip_id in test_ids]
    for setting_name in ALL_SETTINGS:
        laptop_vectors = per_clip_statistics(laptop_by_setting[setting_name])
        board_vectors = per_clip_statistics({
            clip_id: np.stack([board_by_setting[setting_name][clip_id][index] for index in sorted(board_by_setting[setting_name][clip_id])])
            for clip_id, _label in clips
        })
        # The test set is clip-disjoint from the fitted centroids for all input conditions.
        laptop_test_vectors = np.stack([laptop_vectors[clip_id] for clip_id in test_ids])
        board_test_vectors = np.stack([board_vectors[clip_id] for clip_id in test_ids])
        laptop_predictions = predict_nearest_centroid(
            laptop_test_vectors, feature_mean, feature_scale, centroids
        )
        board_predictions = predict_nearest_centroid(
            board_test_vectors, feature_mean, feature_scale, centroids
        )
        laptop_metrics = classification_metrics(test_labels, laptop_predictions)
        board_metrics = classification_metrics(test_labels, board_predictions)
        capture_port = str(ALL_SETTINGS[setting_name].get("port", port))
        setting_metrics = {
            "port": capture_port,
            "input": {
                "format": ALL_SETTINGS[setting_name]["fmt"],
                "scale": ALL_SETTINGS[setting_name]["scale"],
                "sample_rate_hz": ALL_SETTINGS[setting_name]["fs"],
                "board_antialias": ALL_SETTINGS[setting_name]["input_antialias"],
                "payload_bytes_per_second": int(ALL_SETTINGS[setting_name]["fs"])
                * (8 if ALL_SETTINGS[setting_name]["fmt"] == "i8" else 16) // 8,
            },
            "feature_difference": overall[setting_name],
            "laptop_test": laptop_metrics,
            "board_test": board_metrics,
        }
        metrics_by_setting[setting_name] = setting_metrics
        for clip_index, clip_id in enumerate(test_ids):
            predictions_rows.append({
                "setting": setting_name,
                "clip_id": clip_id,
                "label": test_labels[clip_index],
                "laptop_prediction": laptop_predictions[clip_index],
                "laptop_correct": laptop_predictions[clip_index] == test_labels[clip_index],
                "board_prediction": board_predictions[clip_index],
                "board_correct": board_predictions[clip_index] == test_labels[clip_index],
            })

    # Prefer held-out board accuracy; use lower domain error and smaller input rate to break ties.
    recommended = max(
        ALL_SETTINGS,
        key=lambda name: (
            metrics_by_setting[name]["board_test"]["accuracy"],
            -overall[name]["domain_mean_abs_db"],
            -metrics_by_setting[name]["input"]["payload_bytes_per_second"],
        ),
    )
    metrics: dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "team": team,
        "classes": list(CLASSES),
        "feature_count": MELS,
        "classifier": "nearest centroid with squared Euclidean distance",
        "clip_vector": "per-clip mean followed by population standard deviation for every mel band",
        "standardization": "training-set mean and population standard deviation; zero spread replaced with 1",
        "training_seed": TRAINING_SEED,
        "training_clips_per_class": TRAIN_CLIPS_PER_CLASS,
        "test_clips_per_class": len(test_ids) // len(CLASSES),
        "training_clip_ids": train_ids,
        "test_clip_ids": test_ids,
        "laptop_training_accuracy": classification_metrics(
            training_labels,
            predict_nearest_centroid(
                training_vectors, feature_mean, feature_scale, centroids
            ),
        )["accuracy"],
        "settings": metrics_by_setting,
        "recommendation": {
            "setting": recommended,
            "selection_rule": "highest held-out board accuracy; tie-break by lower board-vs-laptop mean absolute difference, then lower raw payload rate",
        },
    }

    write_csv(
        MISSION5_DATA / "classifier_predictions.csv",
        [
            "setting", "clip_id", "label", "laptop_prediction", "laptop_correct",
            "board_prediction", "board_correct",
        ],
        predictions_rows,
    )
    metrics_path = ARTIFACTS / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    model_path = save_model_checkpoint(
        feature_mean, feature_scale, centroids, train_ids
    )
    plot_paths = generate_all_plots_from_saved_data()
    metrics["outputs"] = {
        "metrics_json": str(metrics_path.relative_to(ROOT)),
        "model_checkpoint": str(model_path.relative_to(ROOT)),
        "accuracy_plot": "docs/mission5/plots/classifier_accuracy.png",
        "difference_components_plot": "docs/mission5/plots/difference_components.png",
        "plots": [str(path.relative_to(ROOT)) for path in plot_paths],
        "difference_summary_csv": "docs/mission5/data/feature_difference_summary.csv",
        "input_quality_csv": "docs/mission5/data/input_quality.csv",
        "classifier_predictions_csv": "docs/mission5/data/classifier_predictions.csv",
    }
    # Save again after adding generated-file paths to the JSON manifest.
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"Recommended setting: {recommended}")
    print(f"Metrics: {metrics_path}")
    print(f"Model: {model_path}")
    return metrics


def main() -> None:
    """Run the comparison or regenerate all figures from the saved Mission 5 data."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", type=int, default=TEAM)
    parser.add_argument("--port", default=DEFAULT_PORT, help="port used for Mission 5 board captures")
    parser.add_argument(
        "--plots-only", action="store_true",
        help="rebuild all Mission 5 plots from saved CSV and JSON files without board access",
    )
    args = parser.parse_args()
    if args.team != TEAM:
        parser.error("Mission 5 currently reuses the saved team 24 Mission 4 baseline")
    if args.plots_only:
        plot_paths = generate_all_plots_from_saved_data()
        metrics_path = ARTIFACTS / "metrics.json"
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        metrics.setdefault("outputs", {})["plots"] = [
            str(path.relative_to(ROOT)) for path in plot_paths
        ]
        metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
        print(f"Regenerated {len(plot_paths)} Mission 5 plots from saved data")
        print(f"Plot folder: {MISSION5_PLOTS}")
        return
    run_analysis(team=args.team, port=args.port)


if __name__ == "__main__":
    main()
