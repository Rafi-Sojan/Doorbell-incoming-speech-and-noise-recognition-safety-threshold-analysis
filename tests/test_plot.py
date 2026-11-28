"""Generate and validate plots for all documented missions.

Run with ``python tests/test_plot.py``. Keep each mission's plotting functions
in this file and name its entry point ``generate_missionN_plots()``. Figures
must be written directly to that mission's ``docs/missionN/`` folder.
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

# Keep Mission 1's input CSVs and generated figures together with its report.
MISSION_DIR = ROOT / "docs" / "mission1"
TRIALS_FILE = MISSION_DIR / "throughput_trials.csv"
OUTPUT_FILE = MISSION_DIR / "throughput_vs_baud.png"
TIMING_FILE = MISSION_DIR / "host_write_vs_board_receive.png"
PACKET_FILE = MISSION_DIR / "packet_size_effect.png"
REALTIME_FILE = MISSION_DIR / "realtime_capacity_by_port.png"
FEATURE_FILE = MISSION_DIR / "feature_return_rate.png"
PACKET_DATA_FILE = MISSION_DIR / "packet_size_effect.csv"
REALTIME_DATA_FILE = MISSION_DIR / "realtime_capacity.csv"
FEATURE_DATA_FILE = MISSION_DIR / "feature_return_rate.csv"
MISSION2_DIR = ROOT / "docs" / "mission2"
SQNR_DATA_FILE = MISSION2_DIR / "sqnr_results.csv"
SQNR_FIGURE_FILE = MISSION2_DIR / "sqnr_comparison.png"
FORMAT_DATA_FILE = MISSION2_DIR / "format_selection_results.csv"
FORMAT_FIGURE_FILE = MISSION2_DIR / "format_selection_sqnr.png"
STORAGE_DATA_FILE = MISSION2_DIR / "storage_results.csv"
FLASH_DATA_FILE = MISSION2_DIR / "flash_results.csv"
STORAGE_FIGURE_FILE = MISSION2_DIR / "storage_capacity.png"
FLASH_FIGURE_FILE = MISSION2_DIR / "flash_utilization.png"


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


def generate_mission1_plots() -> list[Path]:
    """Regenerate Mission 1 plots and return their artifact paths."""
    # Add Mission 1 outputs here so the runner can validate the full figure set.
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
    return [
        plot_silence_spectra(team=24),
        plot_mission2_sqnr_comparison(),
        plot_mission2_format_selection(),
        plot_mission2_storage_capacity(),
        plot_mission2_flash_utilization(),
    ]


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

        outputs = [Path(path).resolve() for path in generator()]
        if not outputs:
            raise RuntimeError(f"{generator.__name__}() returned no plot paths")
        for output in outputs:
            # Verify that every generator writes beside the corresponding mission report.
            if output.parent != mission_dir.resolve():
                raise ValueError(f"{mission} plots must be stored in {mission_dir}: {output}")
            if not output.is_file() or output.stat().st_size == 0:
                raise FileNotFoundError(f"Plot was not created or is empty: {output}")
        all_outputs.extend(outputs)
    return all_outputs


if __name__ == "__main__":
    for path in generate_all_mission_plots():
        print(path)
