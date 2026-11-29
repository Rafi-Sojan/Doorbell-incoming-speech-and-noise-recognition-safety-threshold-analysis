"""Generate and validate plots for all documented missions.

Run with ``python tests/test_plot.py``. Keep each mission's plotting functions
in this file and name its entry point ``generate_missionN_plots()``. Figures
must be written to that mission's ``docs/missionN/plots/`` folder.
"""

from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch


ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

# Reuse the same reproducible spectrum calculation as the Mission 2 workbench.
from test_audio_analysis import plot_silence_spectra
from test_feature_extraction import features
from team_audio import clip_list, get_clip

# Keep each mission's data and generated plots in separate report subfolders.
MISSION1_DIR = ROOT / "docs" / "mission1"
MISSION1_DATA_DIR = MISSION1_DIR / "data"
MISSION1_PLOTS_DIR = MISSION1_DIR / "plots"
TRIALS_FILE = MISSION1_DATA_DIR / "throughput_trials.csv"
OUTPUT_FILE = MISSION1_PLOTS_DIR / "throughput_vs_baud.png"
TIMING_FILE = MISSION1_PLOTS_DIR / "host_write_vs_board_receive.png"
PACKET_FILE = MISSION1_PLOTS_DIR / "packet_size_effect.png"
REALTIME_FILE = MISSION1_PLOTS_DIR / "realtime_capacity_by_port.png"
FEATURE_FILE = MISSION1_PLOTS_DIR / "feature_return_rate.png"
PACKET_DATA_FILE = MISSION1_DATA_DIR / "packet_size_effect.csv"
REALTIME_DATA_FILE = MISSION1_DATA_DIR / "realtime_capacity.csv"
FEATURE_DATA_FILE = MISSION1_DATA_DIR / "feature_return_rate.csv"
MISSION2_DIR = ROOT / "docs" / "mission2"
MISSION2_DATA_DIR = MISSION2_DIR / "data"
MISSION2_PLOTS_DIR = MISSION2_DIR / "plots"
SQNR_DATA_FILE = MISSION2_DATA_DIR / "sqnr_results.csv"
SQNR_FIGURE_FILE = MISSION2_PLOTS_DIR / "sqnr_comparison.png"
FORMAT_DATA_FILE = MISSION2_DATA_DIR / "format_selection_results.csv"
FORMAT_FIGURE_FILE = MISSION2_PLOTS_DIR / "format_selection_sqnr.png"
STORAGE_DATA_FILE = MISSION2_DATA_DIR / "storage_results.csv"
FLASH_DATA_FILE = MISSION2_DATA_DIR / "flash_results.csv"
STORAGE_FIGURE_FILE = MISSION2_PLOTS_DIR / "storage_capacity.png"
FLASH_FIGURE_FILE = MISSION2_PLOTS_DIR / "flash_utilization.png"
MISSION3_DIR = ROOT / "docs" / "mission3"
MISSION3_DATA_DIR = MISSION3_DIR / "data"
MISSION3_PLOTS_DIR = MISSION3_DIR / "plots"
MISSION3_LOG_MEL_FILE = MISSION3_PLOTS_DIR / "log_mel_by_class.png"
MISSION3_BASELINE_COMPUTE_FILE = MISSION3_DATA_DIR / "baseline_compute_probe.csv"
MISSION3_BASELINE_STREAM_FILE = MISSION3_DATA_DIR / "baseline_feature_stream.csv"
MISSION3_BOARD_STREAM_FILE = MISSION3_DATA_DIR / "board_feature_stream.csv"
MISSION3_VALIDATION_FILE = MISSION3_DATA_DIR / "feature_validation.csv"
MISSION3_SPEED_SWEEP_FILE = MISSION3_DATA_DIR / "speed_sweep.csv"
MISSION3_OPTIMIZATION_FIGURE_FILE = MISSION3_PLOTS_DIR / "optimization_before_after.png"
MISSION3_PORT_FIGURE_FILE = MISSION3_PLOTS_DIR / "port_setting_comparison.png"
MISSION3_SPEED_FIGURE_FILE = MISSION3_PLOTS_DIR / "speed_delivery.png"
MISSION3_LATENCY_FIGURE_FILE = MISSION3_PLOTS_DIR / "speed_latency.png"
MISSION3_VALIDATION_FIGURE_FILE = MISSION3_PLOTS_DIR / "numpy_validation_error.png"
MISSION4_DIR = ROOT / "docs" / "mission4"
MISSION4_DATA_DIR = MISSION4_DIR / "data"
MISSION4_PLOTS_DIR = MISSION4_DIR / "plots"
MISSION4_CLIP_AUDIT_FILE = MISSION4_DATA_DIR / "clip_audit.csv"
MISSION4_RETRY_AUDIT_FILE = MISSION4_DATA_DIR / "clip_retry_audit.csv"
MISSION4_FEATURE_FILE = MISSION4_DATA_DIR / "labeled_features.csv"
MISSION4_SKIP_ACCOUNTING_FILE = MISSION4_DATA_DIR / "skip_accounting.csv"
MISSION4_SKIP_FEATURE_FILE = MISSION4_DATA_DIR / "skip_feature_frames.csv"
MISSION4_SPEED_SWEEP_FILE = MISSION4_DATA_DIR / "speed_sweep.csv"
MISSION4_CLASS_FIGURE_FILE = MISSION4_PLOTS_DIR / "feature_counts_by_class.png"
MISSION4_SPEED_FIGURE_FILE = MISSION4_PLOTS_DIR / "speed_loss_boundary.png"
MISSION4_CLIP_MATRIX_FIGURE_FILE = MISSION4_PLOTS_DIR / "clip_pass_matrix.png"
MISSION4_SKIP_BALANCE_FIGURE_FILE = MISSION4_PLOTS_DIR / "skip_packet_balance.png"
MISSION4_SKIP_OFFSET_FIGURE_FILE = MISSION4_PLOTS_DIR / "skip_offset_label_drift.png"
MISSION4_CLASS_FEATURE_FIGURE_FILE = MISSION4_PLOTS_DIR / "class_feature_statistics.png"
MISSION4_BAND_CORRELATION_FIGURE_FILE = MISSION4_PLOTS_DIR / "feature_band_correlation.png"
MISSION4_SPEED_PERFORMANCE_FIGURE_FILE = MISSION4_PLOTS_DIR / "speed_rate_latency.png"
MISSION4_SPEED_ERRORS_FIGURE_FILE = MISSION4_PLOTS_DIR / "speed_error_counters.png"
MISSION5_DIR = ROOT / "docs" / "mission5"
MISSION5_PLOTS_DIR = MISSION5_DIR / "plots"


def read_speed_zero_trials() -> tuple[dict[int, list[float]], list[float]]:
    """Return COM rates grouped by baud and native USB CDC rates.

    Keep only the repeated, matching 1,024-sample-packet comparison. The
    separate 320-sample USB timeout and the COM baseline are not plot points.
    """
    com_rates: dict[int, list[float]] = {}
    usb_rates: list[float] = []

    with TRIALS_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
        for row in csv.DictReader(csv_file):
            # Compare matched speed=0 runs; exclude other packet sizes and failed runs.
            if row["speed"] != "0" or row["samples_per_packet"] != "1024":
                continue
            if row["result"] != "complete" or not row["payload_bytes_per_s"]:
                continue

            rate = float(row["payload_bytes_per_s"])
            if row["link"] == "COM":
                baud = int(row["baud"])
                com_rates.setdefault(baud, []).append(rate)
            elif row["link"] == "USB CDC":
                usb_rates.append(rate)

    # Fail early if a baud setting or one of the three repeated trials is missing.
    expected_bauds = {115200, 921600, 2000000}
    if set(com_rates) != expected_bauds:
        raise ValueError(f"Expected COM trials at {sorted(expected_bauds)}, got {sorted(com_rates)}")
    if any(len(rates) != 3 for rates in com_rates.values()) or len(usb_rates) != 3:
        raise ValueError("The comparable COM and USB configurations must each have three trials")

    return com_rates, usb_rates


def plot_mission1_throughput() -> Path:
    """Generate the COM baud comparison and separate USB CDC reference plot."""
    com_rates, usb_rates = read_speed_zero_trials()
    bauds = sorted(com_rates)
    means = [statistics.mean(com_rates[baud]) for baud in bauds]
    # Error bars show the observed minimum-to-maximum range, not a confidence interval.
    lows = [min(com_rates[baud]) for baud in bauds]
    highs = [max(com_rates[baud]) for baud in bauds]
    lower_errors = [mean - low for mean, low in zip(means, lows)]
    upper_errors = [high - mean for mean, high in zip(means, highs)]
    usb_mean = statistics.mean(usb_rates)

    fig, ax = plt.subplots(figsize=(9.4, 5.7), constrained_layout=True)
    # The x-axis applies to UART baud rates; native USB CDC has no meaningful baud value.
    ax.errorbar(
        bauds,
        [rate / 1000 for rate in means],
        yerr=[[rate / 1000 for rate in lower_errors], [rate / 1000 for rate in upper_errors]],
        fmt="o-",
        color="#176B87",
        linewidth=2,
        markersize=7,
        capsize=5,
        label="COM6 - CH343 USB-UART (mean and trial range)",
    )
    ax.axhline(
        usb_mean / 1000,
        color="#D06B28",
        linestyle="--",
        linewidth=2,
        label="COM7 - ESP32-S3 native USB CDC (baud N/A)",
    )
    ax.set_xscale("log")
    ax.set_xticks(bauds, [f"{baud:,}" for baud in bauds])
    ax.set_xlim(90_000, 3_600_000)
    ax.set_ylim(0, 250)
    ax.set_xlabel("COM UART baud rate (8N1; logarithmic scale)")
    ax.set_ylabel("Received payload throughput (kB/s)")
    ax.set_title(
        "ESP32-S3 speed=0 throughput: COM6 and COM7\n"
        "32,000-byte int16 payload; 1,024 samples per packet; three trials"
    )
    ax.grid(True, which="major", alpha=0.28)
    ax.grid(True, which="minor", axis="x", alpha=0.12)
    ax.legend(loc="lower right", frameon=True)

    for baud, mean in zip(bauds, means):
        vertical_offset = -18 if baud == 2_000_000 else 9
        ax.annotate(
            f"{mean / 1000:.2f}",
            (baud, mean / 1000),
            textcoords="offset points",
            xytext=(0, vertical_offset),
            ha="center",
            fontsize=8,
            color="#124D61",
        )
    ax.annotate(
        f"COM7: {usb_mean / 1000:.2f} kB/s",
        xy=(3_300_000, usb_mean / 1000),
        xytext=(-4, 7),
        textcoords="offset points",
        ha="right",
        fontsize=8,
        color="#9D4F19",
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return OUTPUT_FILE


def read_records(path: Path) -> list[dict[str, str]]:
    """Load a CSV into row dictionaries for the plotting helpers."""
    with path.open("r", newline="", encoding="utf-8-sig") as csv_file:
        return list(csv.DictReader(csv_file))


def plot_host_write_vs_board_receive() -> Path:
    """Show that host write duration can differ from board receive duration."""
    # Host write() can return before transmission finishes, so compare it with
    # the board's own receive timer for the same completed stream.
    rows = [
        row for row in read_records(TRIALS_FILE)
        if row["speed"] == "0"
        and row["samples_per_packet"] == "1024"
        and row["result"] == "complete"
        and row["host_send_s"]
        and row["board_ms"]
    ]
    grouped: dict[tuple[str, str], list[tuple[float, float]]] = {}
    for row in rows:
        key = (row["port"], row["baud"] or "USB CDC")
        grouped.setdefault(key, []).append((float(row["host_send_s"]), int(row["board_ms"]) / 1000))

    fig, ax = plt.subplots(figsize=(8.8, 6.0), constrained_layout=True)
    limits = 3.1
    ax.plot([0, limits], [0, limits], linestyle="--", color="#7B8990", label="Equal elapsed time")
    colors_by_port = {"COM6": "#176B87", "COM7": "#D06B28"}
    for key, pairs in sorted(grouped.items()):
        port, baud = key
        host_mean = statistics.mean(pair[0] for pair in pairs)
        board_mean = statistics.mean(pair[1] for pair in pairs)
        ax.scatter(
            host_mean,
            board_mean,
            s=75,
            color=colors_by_port.get(port, "#6A7880"),
            edgecolor="white",
            linewidth=1,
            label=(f"COM6 - CH343 UART at {int(baud):,} baud" if port == "COM6"
                   else "COM7 - ESP32-S3 native USB CDC; baud N/A"),
            zorder=3,
        )

    ax.set_xlim(0, limits)
    ax.set_ylim(0, limits)
    ax.set_xlabel("Host serial write duration (s)")
    ax.set_ylabel("Board-reported receive duration (s)")
    ax.set_title("Host write time vs board receive time\nspeed=0; 32,000-byte int16 payload; COM6 / COM7")
    ax.grid(True, alpha=0.25)
    handles, labels = ax.get_legend_handles_labels()
    unique = dict(zip(labels, handles))
    ax.legend(unique.values(), unique.keys(), loc="upper left", frameon=True, fontsize=8)
    fig.savefig(TIMING_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return TIMING_FILE


def plot_packet_size_effect() -> Path:
    """Plot packet size against useful throughput and framing overhead."""
    rows = read_records(PACKET_DATA_FILE)
    if any(row["port"] != "COM6" for row in rows):
        raise ValueError("Packet-size sweep is expected on COM6")
    rows.sort(key=lambda row: int(row["samples_per_packet"]))
    packet_sizes = [int(row["samples_per_packet"]) for row in rows]
    # Useful payload rate excludes framing; wire rate includes it.
    payload_kbps = [int(row["payload_bytes_per_s"]) / 1000 for row in rows]
    wire_kbps = [int(row["wire_bytes_per_s"]) / 1000 for row in rows]
    overhead_pct = [float(row["framing_percent"]) for row in rows]

    fig, (ax_rate, ax_overhead) = plt.subplots(
        2, 1, figsize=(9.2, 7.0), sharex=True,
        gridspec_kw={"height_ratios": [2, 1]}, constrained_layout=True,
    )
    ax_rate.semilogx(packet_sizes, payload_kbps, "o-", color="#176B87", linewidth=2,
                     label="Useful payload rate")
    ax_rate.semilogx(packet_sizes, wire_kbps, "s--", color="#D06B28", linewidth=2,
                     label="Total wire rate")
    ax_rate.set_ylabel("Rate (kB/s)")
    ax_rate.set_ylim(0, 105)
    ax_rate.grid(True, which="both", alpha=0.25)
    ax_rate.legend(loc="lower right")
    ax_rate.set_title("Packet-size effect on COM6 - CH343 USB-UART at 921,600 baud")

    # The lower panel isolates protocol overhead so it can be compared across packet sizes.
    ax_overhead.semilogx(packet_sizes, overhead_pct, "o-", color="#5E8C5A", linewidth=2)
    ax_overhead.set_xticks(packet_sizes, [f"{size:,}" for size in packet_sizes])
    ax_overhead.set_xlabel("Samples per packet (log scale)")
    ax_overhead.set_ylabel("Framing overhead (%)")
    ax_overhead.set_ylim(0, 50)
    ax_overhead.grid(True, which="both", alpha=0.25)
    for size, pct in zip(packet_sizes, overhead_pct):
        ax_overhead.annotate(f"{pct:.2f}%", (size, pct), xytext=(0, 7),
                             textcoords="offset points", ha="center", fontsize=8)

    fig.savefig(PACKET_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return PACKET_FILE


def plot_realtime_capacity() -> Path:
    """Plot the real-time pass/late relationship by audio format and port."""
    # Combine the standard one- and two-second checks, keyed by connection and format.
    rows = [
        row for row in read_records(REALTIME_DATA_FILE)
        if row["speed"] == "1" and row["duration_audio_s"] in {"1", "2"}
    ]
    columns = [
        ("COM6", "115200"), ("COM6", "921600"), ("COM6", "2000000"), ("COM7", "")
    ]
    formats = [
        ("f32", "16000", "16 kHz float32"),
        ("i16", "16000", "16 kHz int16"),
        ("i8", "16000", "16 kHz int8"),
        ("i16", "8000", "8 kHz int16"),
        ("i8", "8000", "8 kHz int8"),
    ]
    record_map = {}
    for row in rows:
        key = (row["port"], row["baud"], row["format"], row["sample_rate_hz"])
        record_map[key] = row

    # Each cell is one format/port combination; 1 means pass and 0 means late.
    matrix = []
    annotations = []
    for fmt, sample_rate, _label in formats:
        state_row, annotation_row = [], []
        for port, baud in columns:
            row = record_map.get((port, baud, fmt, sample_rate))
            if row is None:
                raise ValueError(f"Missing real-time result for {port} {baud} {fmt} {sample_rate}")
            state_row.append(1 if row["result"] == "pass" else 0)
            annotation_row.append(f"{row['result'].upper()}\n{int(row['target_payload_bytes_per_s']):,} B/s")
        matrix.append(state_row)
        annotations.append(annotation_row)

    fig, ax = plt.subplots(figsize=(11.2, 5.8), constrained_layout=True)
    ax.imshow(matrix, cmap=ListedColormap(["#E7A6A0", "#9CCBA8"]), vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(
        range(len(columns)),
        ["COM6\nCH343 UART\n115,200 baud", "COM6\nCH343 UART\n921,600 baud",
         "COM6\nCH343 UART\n2,000,000 baud", "COM7\nNative USB CDC\nbaud N/A"],
    )
    ax.set_yticks(range(len(formats)), [label for _, _, label in formats])
    ax.set_title(
        "Real-time capacity by audio format and board port\n"
        "speed=1; samples_per_packet=320; standard 1-2 s checks"
    )
    ax.set_xlabel("ESP32-S3 connection")
    ax.set_ylabel("Audio stream format")
    ax.set_xticks([x - 0.5 for x in range(1, len(columns))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(formats))], minor=True)
    ax.grid(which="minor", color="white", linewidth=3)
    ax.tick_params(which="minor", bottom=False, left=False)
    for y, row in enumerate(annotations):
        for x, value in enumerate(row):
            ax.text(x, y, value, ha="center", va="center", fontsize=8, fontweight="bold", color="#19313A")
    ax.legend(
        handles=[Patch(facecolor="#9CCBA8", label="Pass"), Patch(facecolor="#E7A6A0", label="Late")],
        loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False,
    )
    fig.savefig(REALTIME_FILE, dpi=180, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return REALTIME_FILE


def plot_feature_return_rate() -> Path:
    """Plot the calculated feature values, metadata, and wire framing rates."""
    rows = read_records(FEATURE_DATA_FILE)
    values = {row["item"]: int(row["value"]) for row in rows}
    frames_per_second = values["steady_feature_rate"]
    # Convert per-frame metadata and framing bytes to rates, then sum with feature values.
    components = [
        ("Feature values", values["feature_values_return_rate"]),
        ("Frame metadata", frames_per_second * values["metadata_bytes_per_frame"]),
        ("Header and CRC", frames_per_second * values["frame_header_crc_bytes"]),
    ]
    total = sum(rate for _, rate in components)
    expected_total = values["total_steady_wire_return_rate"]
    # Keep the plotted breakdown consistent with the total stored in the source CSV.
    if total != expected_total:
        raise ValueError(f"Feature-return components sum to {total}, expected {expected_total}")

    labels = [label for label, _ in components] + ["Total return stream"]
    rates = [rate for _, rate in components] + [total]
    bar_colors = ["#176B87", "#E3A43B", "#7D9B76", "#173442"]
    fig, ax = plt.subplots(figsize=(9.2, 4.7), constrained_layout=True)
    y_positions = list(range(len(labels)))
    ax.barh(y_positions, rates, color=bar_colors, edgecolor="white", height=0.62)
    for y_position, rate in zip(y_positions, rates):
        ax.annotate(f"{rate:,} B/s", (rate, y_position), xytext=(7, 0),
                    textcoords="offset points", va="center", fontsize=9, fontweight="bold")
    ax.set_xlim(0, 10_000)
    ax.set_yticks(y_positions, labels)
    ax.invert_yaxis()
    ax.set_xlabel("Calculated board-to-host return rate (B/s)")
    ax.set_title(
        "Feature-return bandwidth breakdown\n"
        "COM6 (CH343 UART) or COM7 (native USB CDC); 50 frames/s\n"
        "Protocol calculation only; no feature-on return stream measured"
    )
    ax.grid(True, axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    fig.savefig(FEATURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return FEATURE_FILE


def plot_mission2_sqnr_comparison() -> Path:
    """Compare measured SQNR for the word and silence clips across encodings."""
    rows = read_records(SQNR_DATA_FILE)
    row_map = {
        (row["label"], int(row["bits"]), float(row["scale"])): row
        for row in rows
    }
    categories = [("on", 0), ("_silence", 120)]
    settings = [
        (16, 1.0, "int16, S=1.0"),
        (8, 1.0, "int8, S=1.0"),
        (8, 0.5, "int8, S=0.5"),
    ]
    for label, _clip_id in categories:
        for bits, scale, _legend in settings:
            if (label, bits, scale) not in row_map:
                raise ValueError(f"Missing SQNR result for {label}, int{bits}, S={scale}")

    fig, ax = plt.subplots(figsize=(9.4, 5.6), constrained_layout=True)
    bar_width = 0.24
    group_positions = list(range(len(categories)))
    colors = ["#176B87", "#D06B28", "#7D9B76"]

    for setting_index, (bits, scale, legend) in enumerate(settings):
        offset = (setting_index - (len(settings) - 1) / 2) * bar_width
        positions = [position + offset for position in group_positions]
        setting_rows = [row_map[(label, bits, scale)] for label, _ in categories]
        sqnr_values = [float(row["sqnr_db"]) for row in setting_rows]
        bars = ax.bar(
            positions,
            sqnr_values,
            width=bar_width,
            color=colors[setting_index],
            label=legend,
        )
        for bar, value, row in zip(bars, sqnr_values, setting_rows):
            ax.annotate(
                f"{value:.1f} dB",
                (bar.get_x() + bar.get_width() / 2, value),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
    ax.set_xticks(
        group_positions,
        [f"{label} (clip {clip_id})" for label, clip_id in categories],
    )
    ax.set_ylabel("SQNR (dB)")
    ax.set_ylim(bottom=0)
    ax.set_title(
        "Quantisation SQNR by clip and encoding\n"
        "16 kHz; antialias=True; full one-second clips"
    )
    ax.grid(True, axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.legend(frameon=True)
    fig.savefig(SQNR_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return SQNR_FIGURE_FILE


def plot_mission2_format_selection() -> Path:
    """Plot the per-clip SQNR distributions used to select the saved format."""
    rows = [
        row for row in read_records(FORMAT_DATA_FILE)
        if row["sample_rate_hz"] == "8000" and row["antialias"].lower() == "true"
    ]
    settings = [
        ("int8", 1.0, "int8, S=1.0"),
        ("int8", 0.75, "int8, S=0.75"),
        ("int16", 1.0, "int16, S=1.0"),
    ]

    grouped: list[list[float]] = []
    labels: list[str] = []
    clipped_counts: list[int] = []
    for audio_format, scale, label in settings:
        # Keep the plot tied to the recorded experiment rather than a hard-coded sample.
        selected = [
            row for row in rows
            if row["format"] == audio_format and float(row["scale"]) == scale
        ]
        if len(selected) != 144:
            raise ValueError(
                f"Expected 144 rows for {audio_format} S={scale}; found {len(selected)}"
            )
        grouped.append([float(row["sqnr_db"]) for row in selected])
        labels.append(label)
        clipped_counts.append(sum(int(row["clipped_samples"]) for row in selected))

    fig, ax = plt.subplots(figsize=(9.2, 5.6), constrained_layout=True)
    colors = ["#D06B28", "#7D9B76", "#176B87"]
    boxes = ax.boxplot(
        grouped,
        tick_labels=labels,
        patch_artist=True,
        showfliers=False,
        whis=(0, 100),  # Whiskers show the complete observed range across 144 clips.
        medianprops={"color": "#173442", "linewidth": 2},
    )
    for box, color in zip(boxes["boxes"], colors):
        box.set_facecolor(color)
        box.set_alpha(0.78)
        box.set_edgecolor("#173442")

    # Report each median explicitly so the selected scale is easy to compare.
    for position, values in enumerate(grouped, start=1):
        median = statistics.median(values)
        ax.annotate(
            f"median {median:.1f} dB",
            (position, max(values)),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
            color="#173442",
        )
    clip_note = "; ".join(
        f"{label}: {count:,} clipped" for label, count in zip(labels, clipped_counts)
    )
    ax.text(
        0.02,
        0.98,
        clip_note,
        transform=ax.transAxes,
        va="top",
        fontsize=8,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.9},
    )
    ax.set_ylabel("SQNR (dB)")
    ax.set_ylim(bottom=min(min(values) for values in grouped) - 2,
                top=max(max(values) for values in grouped) + 10)
    ax.set_title(
        "Filtered 8 kHz format selection\n"
        "Per-clip SQNR distribution; 144 clips, 24 per class"
    )
    ax.grid(True, axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    fig.savefig(FORMAT_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return FORMAT_FIGURE_FILE


def plot_mission2_storage_capacity() -> Path:
    """Compare measured buffer limits with the flash partition and audio file."""
    storage_rows = read_records(STORAGE_DATA_FILE)
    verified = {
        row["storage"]: row
        for row in storage_rows
        if row["status"] == "verified_full_capacity"
    }
    if not {"sram", "psram"}.issubset(verified):
        raise ValueError("Storage results must include verified SRAM and PSRAM limits")
    flash = read_records(FLASH_DATA_FILE)
    if len(flash) != 1:
        raise ValueError("Expected one whole-dataset flash result row")
    flash_row = flash[0]
    capacities = [
        ("SRAM buffer", int(verified["sram"]["stored_bytes"]), "#D06B28"),
        ("Saved audio file", int(flash_row["expected_bytes"]), "#7D9B76"),
        ("LittleFS partition", int(flash_row["fs_total"]), "#E3A43B"),
        ("PSRAM buffer", int(verified["psram"]["stored_bytes"]), "#176B87"),
    ]

    fig, ax = plt.subplots(figsize=(9.2, 4.8), constrained_layout=True)
    y_positions = list(range(len(capacities)))
    for y_position, (label, size, color) in zip(y_positions, capacities):
        # A logarithmic axis keeps the much smaller SRAM value legible beside PSRAM.
        ax.scatter(size, y_position, s=85, color=color, edgecolor="white", zorder=3)
        ax.annotate(
            f"{size:,} B",
            (size, y_position),
            xytext=(9, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            fontweight="bold",
        )
    ax.set_xscale("log")
    ax.set_xlim(100_000, 20_000_000)
    ax.set_yticks(y_positions, [item[0] for item in capacities])
    ax.invert_yaxis()
    ax.set_xlabel("Bytes (log scale)")
    ax.set_title(
        "Mission 2 measured storage capacities\n"
        "Buffer values are verified maximum allocations; flash values are partition/file sizes"
    )
    ax.grid(True, axis="x", which="both", alpha=0.25)
    ax.set_axisbelow(True)
    fig.savefig(STORAGE_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return STORAGE_FIGURE_FILE


def plot_mission2_flash_utilization() -> Path:
    """Show the saved data, filesystem overhead, and free LittleFS space."""
    rows = read_records(FLASH_DATA_FILE)
    if len(rows) != 1:
        raise ValueError("Expected one whole-dataset flash result row")
    row = rows[0]
    audio_bytes = int(row["expected_bytes"])
    used_bytes = int(row["fs_used_after"])
    total_bytes = int(row["fs_total"])
    overhead_bytes = used_bytes - audio_bytes
    free_bytes = total_bytes - used_bytes
    if min(audio_bytes, overhead_bytes, free_bytes) < 0:
        raise ValueError("Flash byte counts are inconsistent")

    fig, ax = plt.subplots(figsize=(9.4, 3.4), constrained_layout=True)
    y_position = 0
    height = 0.46
    ax.barh(y_position, audio_bytes, height=height, color="#176B87", label="Saved audio")
    ax.barh(
        y_position,
        overhead_bytes,
        left=audio_bytes,
        height=height,
        color="#D06B28",
        label="Filesystem overhead",
    )
    ax.barh(
        y_position,
        free_bytes,
        left=used_bytes,
        height=height,
        color="#A9C5A0",
        label="Free space",
    )
    ax.text(
        audio_bytes / 2,
        y_position,
        f"Audio\n{audio_bytes:,} B",
        color="white",
        ha="center",
        va="center",
        fontsize=9,
        fontweight="bold",
    )
    ax.text(
        used_bytes + free_bytes / 2,
        y_position,
        f"Free\n{free_bytes:,} B",
        color="#173442",
        ha="center",
        va="center",
        fontsize=9,
        fontweight="bold",
    )
    # The overhead slice is too narrow for an in-bar label, so point to it explicitly.
    ax.annotate(
        f"Filesystem overhead: {overhead_bytes:,} B",
        xy=(audio_bytes + overhead_bytes / 2, y_position + height / 2),
        xytext=(audio_bytes * 0.83, 0.62),
        arrowprops={"arrowstyle": "->", "color": "#9D4F19"},
        ha="center",
        fontsize=8,
        color="#9D4F19",
    )
    ax.set_xlim(0, total_bytes)
    ax.set_ylim(-0.42, 0.82)
    ax.set_yticks([y_position], ["LittleFS"])
    ax.set_xlabel("Partition bytes")
    ax.set_title(
        "Mission 2 flash usage after saving all 144 clips\n"
        f"Total partition: {total_bytes:,} B; stored file plus overhead: {used_bytes:,} B"
    )
    ax.grid(True, axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    fig.savefig(FLASH_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return FLASH_FIGURE_FILE


def plot_mission3_log_mel_by_class(team: int = 24) -> Path:
    """Plot one filtered 16 kHz log-mel example for each of the six classes."""
    class_order = ["on", "off", "stop", "go", "_unknown", "_silence"]
    example_by_class: dict[str, int] = {}
    # Keep the first dataset clip per label so the same example is selected on every run.
    for clip_id, label in clip_list(team):
        example_by_class.setdefault(label, clip_id)
    missing = [label for label in class_order if label not in example_by_class]
    if missing:
        raise ValueError(f"Missing Mission 3 example clips for classes: {missing}")

    fig, axes = plt.subplots(3, 2, figsize=(11.2, 9.0), constrained_layout=True)
    image = None
    for ax, label in zip(axes.flat, class_order):
        clip_id = example_by_class[label]
        # Use the same filtered source rate and feature settings for every class.
        samples = get_clip(team, clip_id, fs=16_000, antialias=True)
        values = features(samples, fs=16_000, win=480, hop=320, nfft=512, mels=40)
        # Frame centres advance by one hop; this gives the displayed time-axis duration.
        duration = max(0.0, (values.shape[0] - 1) * 320 / 16_000)
        image = ax.imshow(
            values.T,
            origin="lower",
            aspect="auto",
            extent=(0.0, duration, 0, values.shape[1]),
            cmap="magma",
            vmin=-100,
            vmax=0,
            interpolation="nearest",
        )
        ax.set_title(f"{label} — clip {clip_id}")
        ax.set_xlabel("Time (s)")
        ax.set_ylabel("Mel band")
        ax.set_yticks([0, 10, 20, 30, 39])

    if image is None:
        raise RuntimeError("No class plots were generated")
    fig.colorbar(image, ax=list(axes.flat), label="Log-mel power (dB)", shrink=0.86)
    fig.suptitle("Log-mel examples — 16 kHz, 30 ms window, 20 ms hop")
    fig.savefig(MISSION3_LOG_MEL_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_LOG_MEL_FILE


def read_mission3_rows(path: Path) -> list[dict[str, str]]:
    """Read one Mission 3 CSV and fail clearly if its evidence is missing."""
    if not path.is_file():
        raise FileNotFoundError(f"Mission 3 plot input is missing: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError(f"Mission 3 plot input has no data rows: {path}")
    return rows


def plot_mission3_optimization_comparison() -> Path:
    """Compare direct-DFT baseline timing and frame delivery with optimized runs."""
    before_compute = read_mission3_rows(MISSION3_BASELINE_COMPUTE_FILE)[0]
    before_stream = read_mission3_rows(MISSION3_BASELINE_STREAM_FILE)[0]
    optimized = read_mission3_rows(MISSION3_BOARD_STREAM_FILE)
    default_rows = [row for row in optimized if row["setting"] == "win480_hop320_40mel"]
    by_port = {
        port: [row for row in default_rows if row["port"] == port]
        for port in ("COM7", "COM6")
    }
    if any(not rows for rows in by_port.values()):
        raise ValueError("Optimization plot requires default-feature results from COM7 and COM6")

    # The before timing probe collected seven frames; the optimized timing averages two 10 s runs.
    # Use the baseline probe once and average the two measured optimized trials per port.
    compute_values = [float(before_compute["mean_compute_us"])] + [
        statistics.mean(float(row["compute_mean_us"]) for row in by_port[port])
        for port in ("COM7", "COM6")
    ]
    labels = ["Direct DFT\nCOM7 baseline\n(n=7 frames)",
              "Radix-2 FFT\nCOM7 (2 runs)", "Radix-2 FFT\nCOM6 (2 runs)"]
    colors = ["#9b5d4d", "#25768c", "#d18a2f"]
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.3), constrained_layout=True)

    bars = axes[0].bar(range(3), compute_values, color=colors, width=0.68)
    axes[0].set_yscale("log")
    axes[0].set_xticks(range(3), labels)
    axes[0].set_ylabel("Mean compute time per frame (μs, log scale)")
    axes[0].set_title("Feature computation")
    axes[0].grid(True, axis="y", which="both", alpha=0.22)
    axes[0].set_axisbelow(True)
    for bar, value in zip(bars, compute_values):
        # Keep units readable across the multi-order-of-magnitude optimization.
        label = f"{value / 1_000_000:.3f} s" if value >= 1_000_000 else f"{value / 1_000:.3f} ms"
        axes[0].annotate(label, (bar.get_x() + bar.get_width() / 2, value),
                         xytext=(0, 5), textcoords="offset points", ha="center", fontsize=8)

    # Compare the 10-second direct-DFT stream with the optimized default streams.
    # Normalize received feature frames by each run's own expected frame count.
    delivery_values = [
        100.0 * float(before_stream["frames_received"]) / float(before_stream["expected_features"])
    ]
    delivery_values.extend(
        statistics.mean(
            100.0 * float(row["received_features"]) / float(row["expected_features"])
            for row in by_port[port]
        )
        for port in ("COM7", "COM6")
    )
    bars = axes[1].bar(range(3), delivery_values, color=colors, width=0.68)
    axes[1].axhline(100, color="#354b59", linestyle="--", linewidth=1)
    axes[1].set_ylim(0, 112)
    axes[1].set_xticks(range(3), labels)
    axes[1].set_ylabel("Expected feature frames received (%)")
    axes[1].set_title("Ten-second stream delivery")
    axes[1].grid(True, axis="y", alpha=0.22)
    axes[1].set_axisbelow(True)
    for bar, value in zip(bars, delivery_values):
        axes[1].annotate(f"{value:.1f}%", (bar.get_x() + bar.get_width() / 2, value),
                         xytext=(0, 5), textcoords="offset points", ha="center", fontsize=8)

    fig.suptitle("Direct DFT baseline versus radix-2 FFT")
    fig.savefig(MISSION3_OPTIMIZATION_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_OPTIMIZATION_FIGURE_FILE


def plot_mission3_port_setting_comparison() -> Path:
    """Compare compute, lag, and estimated feature return for both ports/settings."""
    rows = read_mission3_rows(MISSION3_BOARD_STREAM_FILE)
    settings = ["win480_hop320_40mel", "win400_hop160_13mfcc"]
    setting_labels = ["40 log-mel\n30 ms / 20 ms", "13 MFCC\n25 ms / 10 ms"]
    ports = [("COM7", "ESP32-S3 native USB CDC", "#25768c"),
             ("COM6", "CH343 USB-to-UART", "#d18a2f")]
    # Build matching trial groups for every serial interface and feature configuration.
    grouped = {
        (port, setting): [row for row in rows if row["port"] == port and row["setting"] == setting]
        for port, _, _ in ports for setting in settings
    }
    if any(not group for group in grouped.values()):
        raise ValueError("Port comparison plot is missing a port/configuration combination")

    x = [0, 1]
    width = 0.34
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.3))
    # Timing and lag are measured per run; show the trial standard deviation as error bars.
    metric_specs = [
        ("compute_mean_us", "Compute per frame (μs)", "Mean compute_us"),
        ("lag_mean_ms", "Mean feature lag (ms)", "Mean lag_s"),
    ]
    for ax, (field, ylabel, title) in zip(axes[:2], metric_specs):
        for port_index, (port, interface, color) in enumerate(ports):
            values = [
                statistics.mean(float(row[field]) for row in grouped[(port, setting)])
                for setting in settings
            ]
            spread = [
                statistics.stdev(float(row[field]) for row in grouped[(port, setting)])
                if len(grouped[(port, setting)]) > 1 else 0.0
                for setting in settings
            ]
            positions = [position + (port_index - 0.5) * width for position in x]
            bars = ax.bar(positions, values, width, yerr=spread, capsize=3,
                          label=f"{port} — {interface}", color=color)
            for bar, value in zip(bars, values):
                ax.annotate(f"{value:.1f}", (bar.get_x() + bar.get_width() / 2, value),
                            xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7)
        ax.set_xticks(x, setting_labels)
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.grid(True, axis="y", alpha=0.22)
        ax.set_axisbelow(True)

    # The framed return depends on dimension and hop, not on the transport port.
    # Average across both ports because feature packet size is independent of transport type.
    rate_values = [
        statistics.mean(float(row["feature_return_bytes_per_second_estimate"])
                         for row in grouped[(port, setting)])
        for setting in settings for port, _, _ in ports
    ]
    setting_rates = [statistics.mean(rate_values[index:index + 2]) for index in (0, 2)]
    bars = axes[2].bar(x, setting_rates, width=0.58, color=["#527f69", "#775b94"])
    axes[2].set_xticks(x, setting_labels)
    axes[2].set_ylabel("Estimated framed return rate (B/s)")
    axes[2].set_title("Feature return volume\n(summary packet excluded)")
    axes[2].grid(True, axis="y", alpha=0.22)
    axes[2].set_axisbelow(True)
    for bar, value in zip(bars, setting_rates):
        axes[2].annotate(f"{value:,.0f}", (bar.get_x() + bar.get_width() / 2, value),
                         xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8)

    # Keep the two port labels outside the plotting areas so they do not cover bars.
    port_handles = [Patch(facecolor=color, label=f"{port} — {interface}")
                    for port, interface, color in ports]
    fig.legend(handles=port_handles, loc="lower center", ncol=2, frameon=False)
    fig.suptitle("Port and feature-setting comparison — two 10-second runs each", y=0.99)
    fig.tight_layout(rect=(0, 0.10, 1, 0.94))
    fig.savefig(MISSION3_PORT_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_PORT_FIGURE_FILE


def plot_mission3_speed_delivery() -> Path:
    """Plot received packet/frame percentages across the tested speed settings."""
    rows = read_mission3_rows(MISSION3_SPEED_SWEEP_FILE)
    # Treat speed=0 as a separate unpaced category instead of placing it at numeric zero.
    speeds = sorted({float(row["speed_setting"]) for row in rows}, key=lambda value: (-1 if value == 0 else value))
    speed_positions = {speed: index for index, speed in enumerate(speeds)}
    panels = [("COM7", False), ("COM6", False), ("COM7", True), ("COM6", True)]
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.4), sharex=True, sharey=True,
                             constrained_layout=True)
    for ax, (port, features_on) in zip(axes.flat, panels):
        panel_rows = [
            row for row in rows
            if row["port"] == port and row["features_enabled"].lower() == str(features_on).lower()
        ]
        panel_rows.sort(key=lambda row: speed_positions[float(row["speed_setting"])])
        x_values, percentages = [], []
        for row in panel_rows:
            if features_on:
                # Feature-enabled runs are judged by returned feature count versus expectation.
                numerator = float(row["received_features"])
                denominator = float(row["expected_features"])
            else:
                # Transport-only runs are judged by board data frames versus sent packets.
                numerator = float(row["board_data_frames_received"])
                denominator = float(row["packets_sent"])
            x_values.append(speed_positions[float(row["speed_setting"])])
            percentages.append(100.0 * numerator / denominator if denominator else 0.0)

        # Open circles mark runs with loss; filled points reached the full count.
        # Use categorical points: speed=0 is an unpaced mode, not a numeric value.
        for x_value, percent, row in zip(x_values, percentages, panel_rows):
            complete = percent >= 100.0
            ax.scatter(x_value, percent, s=45,
                       facecolors="#2c806c" if complete else "white",
                       edgecolors="#2c806c" if complete else "#b5483f",
                       linewidths=1.5, zorder=2)
            if not complete:
                denominator = float(row["expected_features"] if features_on else row["packets_sent"])
                numerator = float(row["received_features"] if features_on else row["board_data_frames_received"])
                ax.annotate(f"-{int(denominator - numerator)}", (x_value, percent),
                            xytext=(0, -13), textcoords="offset points", ha="center",
                            fontsize=7, color="#9e332d")
        ax.axhline(100, color="#354b59", linestyle="--", linewidth=1)
        interface = "native USB CDC" if port == "COM7" else "CH343 USB-UART"
        mode = "features on" if features_on else "features off"
        ax.set_title(f"{port} — {interface}, {mode}")
        ax.set_ylim(0, 108)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.grid(True, axis="y", alpha=0.2)
        ax.set_axisbelow(True)
        ax.set_xticks(range(len(speeds)), ["0*" if speed == 0 else f"{speed:g}" for speed in speeds])

    for ax in axes[-1]:
        ax.set_xlabel("Requested speed setting (* = unpaced maximum-link mode)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Data packets or features received (%)")
    fig.suptitle("Speed sweep — each point is a two-second run")
    fig.savefig(MISSION3_SPEED_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_SPEED_FIGURE_FILE


def plot_mission3_speed_latency() -> Path:
    """Relate requested speed to mean and maximum lag for feature-on runs."""
    rows = read_mission3_rows(MISSION3_SPEED_SWEEP_FILE)
    fig, ax = plt.subplots(figsize=(9.8, 5.8), constrained_layout=True)
    port_styles = [("COM7", "ESP32-S3 native USB CDC", "#25768c"),
                   ("COM6", "CH343 USB-to-UART", "#d18a2f")]
    for port, interface, color in port_styles:
        # Unpaced trials have no requested interval, so only positive speed settings are plotted.
        port_rows = [
            row for row in rows
            if row["port"] == port
            and row["features_enabled"].lower() == "true"
            and float(row["speed_setting"]) > 0
            and row["lag_mean_ms"]
            and row["lag_max_ms"]
        ]
        port_rows.sort(key=lambda row: float(row["speed_setting"]))
        speeds = [float(row["speed_setting"]) for row in port_rows]
        mean_lag = [float(row["lag_mean_ms"]) for row in port_rows]
        max_lag = [float(row["lag_max_ms"]) for row in port_rows]
        ax.plot(speeds, mean_lag, marker="o", linestyle="--", color=color,
                label=f"{port} mean — {interface}")
        ax.plot(speeds, max_lag, marker="s", linestyle="-", color=color,
                label=f"{port} maximum — {interface}")

    # The 20 ms reference is the default 40-band hop interval.
    ax.axhline(20, color="#6c374a", linestyle=":", linewidth=1.5, label="20 ms default hop")
    ax.set_yscale("log")
    ax.set_xlabel("Requested speed multiplier")
    ax.set_ylabel("Frame arrival lag (ms, log scale)")
    ax.set_title("Feature-on latency — unpaced speed=0 has no lag estimate")
    ax.grid(True, which="both", alpha=0.22)
    ax.set_axisbelow(True)
    ax.legend(fontsize=8, frameon=False, ncol=2)
    fig.savefig(MISSION3_LATENCY_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_LATENCY_FIGURE_FILE


def plot_mission3_validation_error() -> Path:
    """Compare host C++ and board outputs with NumPy by configuration and signal."""
    host_rows = read_mission3_rows(MISSION3_VALIDATION_FILE)
    board_rows = read_mission3_rows(MISSION3_BOARD_STREAM_FILE)
    configs = ["30ms_40mel", "25ms_13mfcc"]
    config_labels = ["40 log-mel\n30 ms / 20 ms", "13 MFCC\n25 ms / 10 ms"]
    signals = ["silence", "impulse", "tone_1khz", "random_i16"]
    config_aliases = {
        "30ms_40mel": "win480_hop320_40mel",
        "25ms_13mfcc": "win400_hop160_13mfcc",
    }
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.5), constrained_layout=True)
    x = list(range(len(signals)))
    width = 0.36
    host_colors = ["#25768c", "#775b94"]
    for index, (config, label) in enumerate(zip(configs, config_labels)):
        # Use the worst measured signal error per host configuration to show a conservative bound.
        values = []
        for signal in signals:
            matching = [
                float(row["max_abs_error"])
                for row in host_rows
                if row["configuration"] == config and row["signal"] == signal
            ]
            if not matching:
                raise ValueError(f"No host validation result for {config}/{signal}")
            values.append(max(matching))
        positions = [position + (index - 0.5) * width for position in x]
        # A symlog axis keeps exact-zero silence error visible with the small errors.
        axes[0].bar(positions, values, width, color=host_colors[index], label=label)
    axes[0].axhline(0.05, color="#a43f36", linestyle="--", linewidth=1.2,
                    label="0.05 tolerance")
    axes[0].set_yscale("symlog", linthresh=1e-6)
    axes[0].set_xticks(x, ["Silence", "Impulse", "1 kHz tone", "Random int16"])
    axes[0].set_ylabel("Maximum absolute output error")
    axes[0].set_title("Host C++ harness versus NumPy")
    axes[0].grid(True, axis="y", which="both", alpha=0.2)
    axes[0].set_axisbelow(True)
    axes[0].legend(fontsize=8, frameon=False)

    ports = [("COM7", "native USB CDC", "#25768c"),
             ("COM6", "CH343 USB-UART", "#d18a2f")]
    for index, (port, interface, color) in enumerate(ports):
        # Collapse each board port/configuration to its maximum measured frame error.
        values = []
        for config in configs:
            matching = [
                float(row["numpy_board_max_abs_error"])
                for row in board_rows
                if row["port"] == port and row["setting"] == config_aliases[config]
            ]
            if not matching:
                raise ValueError(f"No board validation result for {port}/{config}")
            values.append(max(matching))
        positions = [position + (index - 0.5) * width for position in range(len(configs))]
        axes[1].bar(positions, values, width, color=color, label=f"{port} — {interface}")
    axes[1].axhline(0.05, color="#a43f36", linestyle="--", linewidth=1.2,
                    label="0.05 tolerance")
    axes[1].set_yscale("log")
    axes[1].set_xticks(range(len(configs)), config_labels)
    axes[1].set_ylabel("Maximum absolute output error (log scale)")
    axes[1].set_title("Board stream versus NumPy, same int16 samples")
    axes[1].grid(True, axis="y", which="both", alpha=0.2)
    axes[1].set_axisbelow(True)
    axes[1].legend(fontsize=8, frameon=False)

    fig.suptitle("Numerical agreement — every measured output is below 0.05")
    fig.savefig(MISSION3_VALIDATION_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION3_VALIDATION_FIGURE_FILE


def read_mission4_rows(path: Path) -> list[dict[str, str]]:
    """Read one Mission 4 measurement file and fail if its evidence is unavailable."""
    if not path.is_file():
        raise FileNotFoundError(f"Mission 4 plot input is missing: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError(f"Mission 4 plot input has no data rows: {path}")
    return rows


def plot_mission4_feature_counts() -> Path:
    """Compare observed per-class frames before and after recovering the timed-out clip."""
    initial_rows = read_mission4_rows(MISSION4_CLIP_AUDIT_FILE)
    retry_rows = read_mission4_rows(MISSION4_RETRY_AUDIT_FILE)
    classes = ["on", "off", "stop", "go", "_unknown", "_silence"]

    # Keep each clip's best completed capture; this merges successful recoveries without hiding retries.
    final_by_clip = {
        (row["port"], int(row["clip_id"])): row for row in initial_rows
    }
    for row in retry_rows:
        key = (row["port"], int(row["clip_id"]))
        previous = final_by_clip.get(key)
        if previous is None or int(row["received_features"]) > int(previous["received_features"]):
            final_by_clip[key] = row

    def class_totals(rows: list[dict[str, str]], port: str) -> list[int]:
        """Sum delivered feature rows by class for one serial port."""
        return [
            sum(
                int(row["received_features"])
                for row in rows
                if row["port"] == port and row["label"] == label
            )
            for label in classes
        ]

    final_rows = list(final_by_clip.values())
    com6_initial = class_totals(initial_rows, "COM6")
    com7_initial = class_totals(initial_rows, "COM7")
    com7_recovered = class_totals(final_rows, "COM7")
    expected_per_class = 24 * 49

    fig, ax = plt.subplots(figsize=(11.2, 5.8), constrained_layout=True)
    x = list(range(len(classes)))
    width = 0.24
    bars = [
        ax.bar([value - width for value in x], com6_initial, width,
               color="#43866b", label="COM6 - CH343 UART, first pass"),
        ax.bar(x, com7_initial, width,
               color="#25768c", label="COM7 - native USB CDC, first pass"),
        ax.bar([value + width for value in x], com7_recovered, width,
               color="#d18a2f", label="COM7 - after recorded retry"),
    ]
    ax.axhline(expected_per_class, color="#354b59", linestyle="--", linewidth=1.2,
               label=f"Expected: {expected_per_class:,} frames per class")
    ax.set_xticks(x, classes)
    ax.set_ylim(0, expected_per_class * 1.09)
    ax.set_ylabel("Received feature frames")
    ax.set_title("Feature coverage across the six audio classes")
    ax.grid(True, axis="y", alpha=0.22)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, ncol=2)

    # Mark any shortfall directly so a class-specific transport failure is easy to spot.
    for group in bars:
        for bar in group:
            if bar.get_height() < expected_per_class:
                ax.annotate(
                    f"{int(bar.get_height()):,}",
                    (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 4), textcoords="offset points", ha="center", fontsize=7,
                )

    fig.savefig(MISSION4_CLASS_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_CLASS_FIGURE_FILE


def plot_mission4_speed_delivery() -> Path:
    """Compare data-packet and feature-frame delivery at each tested speed."""
    rows = read_mission4_rows(MISSION4_SPEED_SWEEP_FILE)
    speeds = sorted(
        {float(row["requested_speed"]) for row in rows if float(row["requested_speed"]) > 0}
    )
    if any(float(row["requested_speed"]) == 0 for row in rows):
        speeds.append(0.0)  # speed=0 is an unpaced category, so place it after numeric speeds.
    positions = {speed: index for index, speed in enumerate(speeds)}
    ports = [
        ("COM7", "ESP32-S3 native USB CDC", "#25768c"),
        ("COM6", "CH343 USB-to-UART", "#d18a2f"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.6), sharex=True, sharey=True,
                             constrained_layout=True)
    metric_specs = [
        ("board_data_frames_received", "expected_packets", "Input packets received (%)"),
        ("received_features", "expected_features", "Feature frames returned (%)"),
    ]
    for ax, (numerator_field, denominator_field, title) in zip(axes, metric_specs):
        for port, interface, color in ports:
            port_rows = [row for row in rows if row["port"] == port]
            port_rows.sort(key=lambda row: positions[float(row["requested_speed"])])
            x_values = [positions[float(row["requested_speed"])] for row in port_rows]
            percentages = [
                100.0 * float(row[numerator_field]) / float(row[denominator_field])
                if float(row[denominator_field]) else 0.0
                for row in port_rows
            ]
            ax.plot(x_values, percentages, marker="o", linewidth=1.8, color=color,
                    label=f"{port} - {interface}")
            for x_value, percent in zip(x_values, percentages):
                if percent < 100.0:
                    ax.annotate(f"{percent:.0f}%", (x_value, percent), xytext=(0, -13),
                                textcoords="offset points", ha="center", fontsize=8, color=color)

        ax.axhline(100, color="#354b59", linestyle="--", linewidth=1)
        ax.set_title(title)
        ax.set_ylim(0, 108)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.grid(True, axis="y", alpha=0.22)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8)

    axes[0].set_ylabel("Received / expected (%)")
    for ax in axes:
        ax.set_xticks(
            range(len(speeds)), ["0*" if speed == 0 else f"{speed:g}" for speed in speeds]
        )
        ax.set_xlabel("Requested speed (* = unpaced mode)")
    fig.suptitle("Packet and feature delivery by requested input speed")
    fig.savefig(MISSION4_SPEED_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_SPEED_FIGURE_FILE


def plot_mission4_clip_pass_matrix() -> Path:
    """Show the per-clip first-pass outcomes and the recovered COM7 attempt."""
    initial_rows = read_mission4_rows(MISSION4_CLIP_AUDIT_FILE)
    retry_rows = read_mission4_rows(MISSION4_RETRY_AUDIT_FILE)
    clip_ids = sorted({int(row["clip_id"]) for row in initial_rows})

    # Preserve first-pass results, then merge a retry only into the after-retry row.
    initial_by_port = {
        (row["port"], int(row["clip_id"])): row for row in initial_rows
    }
    recovered_by_port = dict(initial_by_port)
    for row in retry_rows:
        key = (row["port"], int(row["clip_id"]))
        previous = recovered_by_port.get(key)
        if previous is None or int(row["received_features"]) > int(previous["received_features"]):
            recovered_by_port[key] = row

    row_specs = [
        ("COM6 - CH343, first pass", initial_by_port, "COM6"),
        ("COM7 - native USB CDC, first pass", initial_by_port, "COM7"),
        ("COM7 - after recorded retry", recovered_by_port, "COM7"),
    ]
    values = [
        [
            int(records.get((port, clip_id), {}).get("loss_free", "False").lower() == "true")
            for clip_id in clip_ids
        ]
        for _, records, port in row_specs
    ]

    # A two-color matrix makes the isolated full-stream timeout visible by clip id.
    fig, ax = plt.subplots(figsize=(14.0, 3.8), constrained_layout=True)
    ax.imshow(
        values,
        aspect="auto",
        interpolation="nearest",
        cmap=ListedColormap(["#bd6658", "#55956e"]),
        vmin=0,
        vmax=1,
    )
    ax.set_yticks(range(len(row_specs)), [name for name, _, _ in row_specs])
    tick_positions = list(range(0, len(clip_ids), 12))
    ax.set_xticks(tick_positions, [str(clip_ids[index]) for index in tick_positions])
    ax.set_xlabel("Clip id")
    ax.set_title("Per-clip capture integrity on each port")
    ax.legend(
        handles=[
            Patch(facecolor="#55956e", label="All expected packets, samples, and features received"),
            Patch(facecolor="#bd6658", label="At least one integrity check failed"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.26),
        ncol=2,
        frameon=False,
        fontsize=8,
    )
    ax.grid(False)
    fig.savefig(MISSION4_CLIP_MATRIX_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_CLIP_MATRIX_FIGURE_FILE


def plot_mission4_skip_packet_balance() -> Path:
    """Balance source packets, samples, and feature frames around the injected skips."""
    row = read_mission4_rows(MISSION4_SKIP_ACCOUNTING_FILE)[0]
    fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.8), constrained_layout=True)

    # Represent each stage as delivered items plus omissions, so every bar balances to its total.
    packet_bars = [
        (
            "Source packets",
            int(row["packets_sent_by_host"]),
            int(row["intentional_skipped_packets"]),
            int(row["expected_packets"]),
            "Sent",
            "Deliberately skipped",
        ),
        (
            "Host to board",
            int(row["board_data_frames_received"]),
            int(row["missing_packets_after_transmit"]),
            int(row["packets_sent_by_host"]),
            "Received",
            "Missing after send",
        ),
    ]
    samples_bar = [
        (
            "Received samples",
            int(row["board_samples"]),
            int(row["lost_samples"]),
            int(row["expected_samples"]),
            "Received",
            "Missing",
        )
    ]
    features_bar = [
        (
            "Returned features",
            int(row["received_features"]),
            int(row["lost_features"]),
            int(row["expected_features"]),
            "Returned",
            "Missing",
        )
    ]

    # Use one independent scale per panel because packets, samples, and frames have different units.
    panel_titles = [
        f"Packet accounting ({int(row['expected_packets']):,} source)",
        f"Sample accounting ({int(row['expected_samples']):,} expected)",
        f"Feature accounting ({int(row['expected_features']):,} expected)",
    ]
    for ax, title, entries in zip(
        axes,
        panel_titles,
        [packet_bars, samples_bar, features_bar],
    ):
        for index, (label, complete, missing, total, _, _) in enumerate(entries):
            ax.barh(index, complete, color="#43866b", height=0.56)
            if missing:
                ax.barh(index, missing, left=complete, color="#c66a5e", height=0.56)
            ax.text(
                complete / 2,
                index,
                f"{complete:,}",
                va="center",
                ha="center",
                color="white",
                fontsize=8,
                fontweight="bold",
            )
            if missing:
                # Put tiny loss segments outside the bar so their counts remain readable.
                if missing / total < 0.08:
                    ax.text(
                        total * 1.015,
                        index,
                        f"{missing:,} skipped/lost",
                        va="center",
                        ha="left",
                        color="#a34d43",
                        fontsize=8,
                    )
                else:
                    ax.text(
                        complete + missing / 2,
                        index,
                        f"{missing:,}",
                        va="center",
                        ha="center",
                        color="white",
                        fontsize=7,
                        fontweight="bold",
                    )
        ax.set_yticks(range(len(entries)), [entry[0] for entry in entries])
        ax.set_xlim(0, max(entry[3] for entry in entries) * 1.32)
        ax.set_title(title)
        ax.grid(True, axis="x", alpha=0.2)
        ax.set_axisbelow(True)
        ax.set_xlabel("Count")

    # The subtitle explains the shared colors used by all three accounting panels.
    fig.suptitle(
        f"{row['port']} - {row['port_interface']}: skips at sequences 10, 11, and 200\n"
        "Green = sent or received; red = deliberately skipped or missing"
    )
    fig.savefig(MISSION4_SKIP_BALANCE_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_SKIP_BALANCE_FIGURE_FILE


def plot_mission4_skip_offset_and_labels() -> Path:
    """Compare compact board offsets with mapped source positions and label outcomes."""
    rows = read_mission4_rows(MISSION4_SKIP_FEATURE_FILE)
    accounting = read_mission4_rows(MISSION4_SKIP_ACCOUNTING_FILE)[0]
    rows.sort(key=lambda row: int(row["feature_number"]))
    feature_numbers = [int(row["feature_number"]) for row in rows]
    offsets = [
        int(row["mapped_source_first_sample"]) - int(row["reported_first_sample"])
        for row in rows
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.2), constrained_layout=True)
    axes[0].step(feature_numbers, offsets, where="post", color="#25768c", linewidth=1.6,
                 label="Source offset minus board offset")
    axes[0].scatter(feature_numbers, offsets, s=8, color="#25768c", alpha=0.65)

    # Mark windows that overlap a missing input packet; their samples span a source gap.
    gap_rows = [row for row in rows if row["straddles_missing_packet"].lower() == "true"]
    if gap_rows:
        gap_x = [int(row["feature_number"]) for row in gap_rows]
        gap_y = [
            int(row["mapped_source_first_sample"]) - int(row["reported_first_sample"])
            for row in gap_rows
        ]
        axes[0].scatter(gap_x, gap_y, marker="*", s=110, color="#c66a5e",
                        label="Window crosses a missing packet", zorder=3)
    clip_rows = [row for row in rows if row["straddles_clip_boundary"].lower() == "true"]
    if clip_rows:
        clip_x = [int(row["feature_number"]) for row in clip_rows]
        clip_y = [
            int(row["mapped_source_first_sample"]) - int(row["reported_first_sample"])
            for row in clip_rows
        ]
        axes[0].scatter(clip_x, clip_y, marker="x", s=45, color="#8e67a5",
                        label="Window crosses a clip boundary", zorder=3)
    axes[0].set_xlabel("Returned feature number")
    axes[0].set_ylabel("Mapped source offset − reported offset (samples)")
    axes[0].set_title("Offset drift after skipped packets")
    axes[0].grid(True, alpha=0.2)
    axes[0].legend(frameon=False, fontsize=8)

    # Label agreement is restricted to frames that can be compared unambiguously.
    eligible = int(accounting["eligible_label_comparisons"])
    mismatches = int(accounting["naive_label_mismatches_after_skips"])
    label_matches = eligible - mismatches
    categories = [
        "Naive label correct\n(eligible frames)",
        "Naive label wrong\n(eligible frames)",
        "Window crosses\npacket gap",
        "Window crosses\nclip boundary",
    ]
    counts = [
        label_matches,
        mismatches,
        len(gap_rows),
        len(clip_rows),
    ]
    colors = ["#55956e", "#c66a5e", "#d18a2f", "#8e67a5"]
    bars = axes[1].bar(categories, counts, color=colors, width=0.68)
    axes[1].set_ylabel("Feature-frame count")
    axes[1].set_title(f"Global-offset label check: {mismatches}/{eligible} mismatches")
    axes[1].grid(True, axis="y", alpha=0.2)
    axes[1].set_axisbelow(True)
    axes[1].tick_params(axis="x", labelsize=8)
    for bar, count in zip(bars, counts):
        axes[1].annotate(
            str(count),
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            fontsize=8,
        )

    fig.suptitle(f"{accounting['port']} - {accounting['port_interface']}: skip trace")
    fig.savefig(MISSION4_SKIP_OFFSET_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_SKIP_OFFSET_FIGURE_FILE


def plot_mission4_class_feature_statistics() -> Path:
    """Compare each class's mean log-mel profile and within-class spread."""
    rows = read_mission4_rows(MISSION4_FEATURE_FILE)
    classes = ["on", "off", "stop", "go", "_unknown", "_silence"]
    bands = [f"mel_{index:02d}" for index in range(40)]
    ports = sorted({row["port"] for row in rows})
    grouped = {
        label: [row for row in rows if row["label"] == label]
        for label in classes
    }
    if any(not grouped[label] for label in classes):
        raise ValueError("Mission 4 feature CSV is missing one or more class labels")

    # Summarize each class across all returned frames; the rows overlap in time and are descriptive.
    means = [
        [statistics.fmean(float(row[band]) for row in grouped[label]) for band in bands]
        for label in classes
    ]
    spreads = [
        [statistics.pstdev(float(row[band]) for row in grouped[label]) for band in bands]
        for label in classes
    ]

    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.6), constrained_layout=True)
    mean_image = axes[0].imshow(means, aspect="auto", interpolation="nearest", cmap="magma")
    spread_image = axes[1].imshow(spreads, aspect="auto", interpolation="nearest", cmap="viridis")
    axes[0].set_title("Mean log-mel level by class")
    axes[1].set_title("Within-class log-mel standard deviation")
    for ax in axes:
        ax.set_yticks(range(len(classes)), classes)
        ax.set_xticks(range(0, len(bands), 4), [str(index) for index in range(0, len(bands), 4)])
        ax.set_xlabel("Mel band index")
    axes[0].set_ylabel("Audio class")
    fig.colorbar(mean_image, ax=axes[0], label="Mean level (dB)", shrink=0.82)
    fig.colorbar(spread_image, ax=axes[1], label="Standard deviation (dB)", shrink=0.82)
    fig.suptitle(
        f"Board feature profiles on {', '.join(ports)} across {len(rows):,} labeled frames"
    )
    fig.savefig(MISSION4_CLASS_FEATURE_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_CLASS_FEATURE_FIGURE_FILE


def plot_mission4_feature_band_correlation() -> Path:
    """Show correlations between all board-computed log-mel bands."""
    import numpy as np

    rows = read_mission4_rows(MISSION4_FEATURE_FILE)
    bands = [f"mel_{index:02d}" for index in range(40)]
    ports = sorted({row["port"] for row in rows})
    # Pearson correlation describes co-variation across the saved labeled frame rows.
    matrix = np.asarray(
        [[float(row[band]) for band in bands] for row in rows],
        dtype=np.float64,
    )
    correlation = np.corrcoef(matrix, rowvar=False)
    correlation = np.nan_to_num(correlation, nan=0.0)

    fig, ax = plt.subplots(figsize=(8.4, 7.2), constrained_layout=True)
    image = ax.imshow(
        correlation,
        interpolation="nearest",
        cmap="coolwarm",
        vmin=-1.0,
        vmax=1.0,
    )
    tick_positions = list(range(0, len(bands), 5))
    ax.set_xticks(tick_positions, [str(index) for index in tick_positions])
    ax.set_yticks(tick_positions, [str(index) for index in tick_positions])
    ax.set_xlabel("Mel band index")
    ax.set_ylabel("Mel band index")
    ax.set_title(f"Log-mel band correlation on {', '.join(ports)}")
    fig.colorbar(image, ax=ax, label="Pearson correlation", shrink=0.84)
    fig.savefig(MISSION4_BAND_CORRELATION_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_BAND_CORRELATION_FIGURE_FILE


def plot_mission4_speed_rate_and_latency() -> Path:
    """Compare host send rate and board-reported stream time across pacing settings."""
    rows = read_mission4_rows(MISSION4_SPEED_SWEEP_FILE)
    speeds = sorted(
        {float(row["requested_speed"]) for row in rows if float(row["requested_speed"]) > 0}
    )
    if any(float(row["requested_speed"]) == 0 for row in rows):
        speeds.append(0.0)
    positions = {speed: index for index, speed in enumerate(speeds)}
    ports = [
        ("COM7", "COM7 - native USB CDC", "#25768c"),
        ("COM6", "COM6 - CH343 USB-to-UART", "#d18a2f"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), sharex=True, constrained_layout=True)
    for port, label, color in ports:
        port_rows = [row for row in rows if row["port"] == port]
        port_rows.sort(key=lambda row: positions[float(row["requested_speed"])])
        x_values = [positions[float(row["requested_speed"])] for row in port_rows]
        host_rates = [float(row["effective_audio_speed"]) for row in port_rows]
        board_times = [float(row["board_elapsed_ms"]) for row in port_rows]
        axes[0].plot(x_values, host_rates, marker="o", linewidth=1.8, color=color, label=label)
        axes[1].plot(x_values, board_times, marker="o", linewidth=1.8, color=color, label=label)

    axes[0].set_ylabel("Host send rate (× real-time audio)")
    axes[0].set_title("Input send rate")
    axes[1].set_ylabel("Board-reported stream time (ms)")
    axes[1].set_title("Two-second probe duration")
    for ax in axes:
        ax.set_xticks(
            range(len(speeds)),
            ["0*" if speed == 0 else f"{speed:g}" for speed in speeds],
        )
        ax.set_xlabel("Requested speed (* = unpaced)")
        ax.grid(True, alpha=0.22)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8)
    fig.suptitle("Pacing setting versus send rate and board stream time")
    fig.savefig(MISSION4_SPEED_PERFORMANCE_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_SPEED_PERFORMANCE_FIGURE_FILE


def plot_mission4_speed_error_counters() -> Path:
    """Compare missing packets, sequence gaps, and CRC counters across speed trials."""
    rows = read_mission4_rows(MISSION4_SPEED_SWEEP_FILE)
    speeds = sorted(
        {float(row["requested_speed"]) for row in rows if float(row["requested_speed"]) > 0}
    )
    if any(float(row["requested_speed"]) == 0 for row in rows):
        speeds.append(0.0)
    positions = {speed: index for index, speed in enumerate(speeds)}
    ports = [
        ("COM7", "COM7 - native USB CDC", "#25768c"),
        ("COM6", "COM6 - CH343 USB-to-UART", "#d18a2f"),
    ]
    metrics = [
        ("missing_packets_from_expected_source", "Packets absent at board"),
        ("board_seq_gaps", "Sequence gaps counted by board"),
        ("board_bad_crc", "Board input CRC errors"),
        ("return_bad_crc", "Returned-frame CRC errors"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 8.2), sharex=True, constrained_layout=True)
    for ax, (field, title) in zip(axes.flat, metrics):
        max_value = 0.0
        for port, label, color in ports:
            port_rows = [row for row in rows if row["port"] == port]
            port_rows.sort(key=lambda row: positions[float(row["requested_speed"])])
            x_values = [positions[float(row["requested_speed"]) ] for row in port_rows]
            values = [float(row[field] or 0) for row in port_rows]
            max_value = max(max_value, max(values, default=0.0))
            ax.plot(x_values, values, marker="o", linewidth=1.6, color=color, label=label)
        ax.set_title(title)
        ax.set_ylim(-0.2, max(1.0, max_value * 1.2 + 0.4))
        ax.grid(True, axis="y", alpha=0.22)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=7)
    for ax in axes[-1, :]:
        ax.set_xticks(
            range(len(speeds)),
            ["0*" if speed == 0 else f"{speed:g}" for speed in speeds],
        )
        ax.set_xlabel("Requested speed (* = unpaced)")
    axes[0, 0].set_ylabel("Count")
    axes[1, 0].set_ylabel("Count")
    fig.suptitle("Packet-loss and integrity signals across the speed sweep")
    fig.savefig(MISSION4_SPEED_ERRORS_FIGURE_FILE, dpi=180, facecolor="white")
    plt.close(fig)
    return MISSION4_SPEED_ERRORS_FIGURE_FILE


def generate_mission1_plots() -> list[Path]:
    """Regenerate Mission 1 plots in its plots folder and return their paths."""
    # Add Mission 1 outputs here so the runner can validate the full figure set.
    MISSION1_PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    outputs = [
        plot_mission1_throughput(),
        plot_host_write_vs_board_receive(),
        plot_packet_size_effect(),
        plot_realtime_capacity(),
        plot_feature_return_rate(),
    ]
    return outputs


def generate_mission2_plots() -> list[Path]:
    """Regenerate Mission 2 spectrum, SQNR, and storage plots from source data."""
    MISSION2_PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    return [
        plot_silence_spectra(team=24),
        plot_mission2_sqnr_comparison(),
        plot_mission2_format_selection(),
        plot_mission2_storage_capacity(),
        plot_mission2_flash_utilization(),
    ]


def generate_mission3_plots() -> list[Path]:
    """Regenerate Mission 3 feature examples and comparisons from its CSV data."""
    MISSION3_PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    return [
        plot_mission3_log_mel_by_class(team=24),
        plot_mission3_optimization_comparison(),
        plot_mission3_port_setting_comparison(),
        plot_mission3_speed_delivery(),
        plot_mission3_speed_latency(),
        plot_mission3_validation_error(),
    ]


def generate_mission4_plots() -> list[Path]:
    """Regenerate Mission 4 figures from every saved measurement CSV."""
    MISSION4_PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    return [
        plot_mission4_feature_counts(),
        plot_mission4_speed_delivery(),
        plot_mission4_clip_pass_matrix(),
        plot_mission4_skip_packet_balance(),
        plot_mission4_skip_offset_and_labels(),
        plot_mission4_class_feature_statistics(),
        plot_mission4_feature_band_correlation(),
        plot_mission4_speed_rate_and_latency(),
        plot_mission4_speed_error_counters(),
    ]


def generate_mission5_plots() -> list[Path]:
    """Regenerate Mission 5 comparisons from its saved CSV and JSON evidence."""
    MISSION5_PLOTS_DIR.mkdir(parents=True, exist_ok=True)

    # Reuse Mission 5's saved-data plotting pipeline; it does not reconnect to the board.
    from test_compare_features import generate_all_plots_from_saved_data

    return generate_all_plots_from_saved_data()


def generate_all_mission_plots() -> list[Path]:
    """Run the plotting entry point for every mission folder under docs/."""
    # Each docs/missionN folder maps to a same-file entry point named
    # generate_missionN_plots(); no separate plotter module is needed.
    mission_dirs = sorted(
        path for path in (ROOT / "docs").glob("mission*") if path.is_dir()
    )
    if not mission_dirs:
        raise RuntimeError("No docs/missionN folders found")

    all_outputs: list[Path] = []
    for mission_dir in mission_dirs:
        mission = mission_dir.name
        # Require an explicit handler so adding a report folder cannot silently skip its plots.
        generator = globals().get(f"generate_{mission}_plots")
        if not callable(generator):
            raise RuntimeError(
                f"Add generate_{mission}_plots() to {Path(__file__).name} "
                f"to handle {mission_dir}"
            )

        plot_dir = mission_dir / "plots"
        plot_dir.mkdir(parents=True, exist_ok=True)
        outputs = [Path(path).resolve() for path in generator()]
        if not outputs:
            raise RuntimeError(f"{generator.__name__}() returned no plot paths")
        for output in outputs:
            # Verify that every generator writes into the mission's dedicated plots folder.
            if output.parent != plot_dir.resolve():
                raise ValueError(f"{mission} plots must be stored in {plot_dir}: {output}")
            if not output.is_file() or output.stat().st_size == 0:
                raise FileNotFoundError(f"Plot was not created or is empty: {output}")
        all_outputs.extend(outputs)
    return all_outputs


if __name__ == "__main__":
    for path in generate_all_mission_plots():
        print(path)
