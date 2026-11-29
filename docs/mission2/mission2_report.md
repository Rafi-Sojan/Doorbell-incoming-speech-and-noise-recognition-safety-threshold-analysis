# Mission 2 - What to Send and Where to Keep It

Module 2: The Doorbell's Ears

**Plot analyses:** [Measurer report](measurer.md) · [Skeptic report](skeptic.md)

## 1. Aim

Measure aliasing and quantisation, select a sample format that fits the 144-clip
dataset in LittleFS, measure the usable SRAM and PSRAM recording capacities,
and verify flash persistence and CRC integrity across a full power cycle. This
report records the predictions, measurements, and gaps required by the project
README.

## 2. Background

Mission 2 evaluates audio sampling and quantisation, temporary recording
capacity, and persistent storage. An 8 kHz stream has a 4 kHz Nyquist limit,
so content above that frequency must be filtered before downsampling to avoid
aliasing. SQNR compares signal power with quantisation-error power. SRAM and
PSRAM hold temporary recordings; LittleFS stores recordings across resets.

The board is an ESP32-S3-DevKitC-1 N16R8. The ports used were:

| Port | Interface | Mission 2 use |
|---|---|---|
| COM7 | ESP32-S3 native USB CDC | Capacity probes and 144-clip flash save |
| COM6 | CH343 USB-to-UART bridge | Seeded PSRAM power-cycle check and final flash verification |

### Team roles

| Role | Assigned person |
|---|---|
| Builder | Rafi Sojan S |
| Measurer | John Niranjan |
| Skeptic | Ram charan |
| Scribe | Shlok Choudhary |

## 3. Prediction

The 48 kHz `_silence` clip contains a regulator whine above the 4 kHz Nyquist
frequency of an 8 kHz stream. If its peak is 7,217 Hz, it should alias to
`abs(7,217 - 8,000) = 783 Hz` without a pre-sampling filter.

For an unclipped signal dominated by quantisation noise, reducing int8 scale
from `S=1.0` to `S=0.75` reduces the quantisation step by 25%. The expected SQNR
gain is `20 log10(1 / 0.75) = 2.50 dB`.

The initial board `INFO` reported a 229,364-byte largest internal heap block.
That is an upper bound of 7.168 seconds at 16 kHz int16; stream buffers and
feature allocations can reduce the recording allocation. The N16R8 module is
expected to provide 8 MiB of OPI PSRAM, but the usable allocation can be lower
than the chip size.

At 8 kHz, each one-second clip contains 8,000 samples. The full dataset should
therefore require 1,152,000 raw bytes as int8 or 2,304,000 raw bytes as int16.
The int8 dataset should fit if the LittleFS partition has more than 1,152,000
bytes plus filesystem overhead.

## 4. Method

### Offline audio analysis

All audio came from team 24's deterministic `team_audio.py` dataset: 144
one-second clips, 24 each for `on`, `off`, `stop`, `go`, `_unknown`, and
`_silence`. Spectra compared the 48 kHz silence clip, its unfiltered 8 kHz
version, and its 8 kHz version sampled with `antialias=True`.

The format-selection analysis resampled all 144 clips to 8 kHz with
`antialias=True`, then measured int8 `S=1.0`, int8 `S=0.75`, and int16 `S=1.0`.
SQNR compares each original float sample with the value reconstructed from the
packed bytes. The representative comparison in `data/sqnr_results.csv` separately
uses the `on` clip 0 and `_silence` clip 120 at 16 kHz.

### Board and storage measurements

Tests used COM7, the ESP32-S3 native USB CDC port, at 921,600 baud. The board
was configured as ESP32S3 Dev Module with USB CDC on boot enabled, OPI PSRAM,
16 MB flash, and the default partition scheme. `INFO` reported a 1,441,792-byte
LittleFS partition.

The SRAM and PSRAM limits were found by allocation probes, then filled with
deterministic payloads and verified by stored-byte count and CRC. SRAM was
streamed at real-time speed with 320-sample packets; PSRAM was streamed at 2x
with the same packet size. The all-clip save used filtered 8 kHz int8 at
`S=0.75`, appended one clip at a time to `/rec.bin`, and checked the full flash
dump against the expected bytes and CRC. Results are in
`tests/test_audio_analysis.py` and the supporting CSV files in section 5.

### Mission 2 role actions

| Role | Work carried out |
|---|---|
| Builder | Completed the sketch's LittleFS `SAVE` and `FCLEAR` commands and the reusable offline and storage-analysis helpers. |
| Measurer | Recorded all-clip SQNR, allocation limits, full-buffer CRCs, flash usage, and pre/post power-cycle state. |
| Skeptic | Excluded unpaced CRC-error runs, validated resumed flash data against an exact prefix, and checked a seeded PSRAM record across a physical power cycle. |
| Scribe | Organized predictions, measurements, gaps, figures, and supporting CSV results in this report. |

## 5. Observations

### Aliasing and filtering

The 48 kHz silence spectrum's whine peak was 7,217 Hz. The unfiltered 8 kHz
spectrum placed it at 783 Hz, matching the prediction. With `antialias=True`,
the whine was suppressed before decimation. The filter must run before
sampling because frequencies above the new Nyquist limit otherwise fold into
the sampled band.

![Silence spectra at 48 kHz, unfiltered 8 kHz, and filtered 8 kHz.](plots/silence_spectra.png)

### Format selection across all clips

| Format | Scale | Clips measured | Bytes per clip | Dataset bytes | Median SQNR | SQNR range | Clipped samples |
|---|---:|---:|---:|---:|---:|---:|---:|
| int8 | 1.0 | 144 | 8,000 | 1,152,000 | 27.966 dB | 10.387–34.353 dB | 0 / 1,152,000 |
| int8 | 0.75 | 144 | 8,000 | 1,152,000 | 30.168 dB | 12.408–36.674 dB | 0 / 1,152,000 |
| int16 | 1.0 | 144 | 16,000 | 2,304,000 | 75.993 dB | 58.265–82.494 dB | 0 / 1,152,000 |

For the selected int8 `S=0.75` setting, median SQNR by class was:

| Class | Median SQNR |
|---|---:|
| `_silence` | 12.538 dB |
| `_unknown` | 31.177 dB |
| `go` | 29.803 dB |
| `off` | 30.736 dB |
| `on` | 32.304 dB |
| `stop` | 30.406 dB |

The lower silence SQNR reflects the very low signal power; it is not a clipping
result. The full per-clip measurements are in
[format_selection_results.csv](data/format_selection_results.csv).

![Per-clip SQNR distributions for the three filtered 8 kHz candidate formats.](plots/format_selection_sqnr.png)
![Representative 16 kHz word and silence quantisation comparison.](plots/sqnr_comparison.png)

### Usable recording capacity

| Storage | Board-reported size/largest block | Largest tested allocation | 16 kHz int16 equivalent | 16 kHz int8 equivalent | Full transfer |
|---|---:|---:|---:|---:|---|
| SRAM | 229,364-byte initial largest heap block | 221,172 bytes | 6.912 s | 13.823 s | Passed at 1x; CRC matched |
| PSRAM | 8,388,608-byte chip; 8,257,524-byte largest block | 8,257,524 bytes | 258.048 s | 516.095 s | Passed at 2x; CRC matched |

Both verified full-capacity transfers reported zero store-full events, sequence
gaps, or receive CRC errors. The int8 durations are byte-capacity equivalents;
the capacity probes and full-payload checks used int16 sample framing. The
complete probe history is in [storage_results.csv](data/storage_results.csv).

![Verified SRAM and PSRAM allocations alongside LittleFS and dataset sizes.](plots/storage_capacity.png)

### Flash save and persistence

| Measurement | Result |
|---|---:|
| Clips saved | 144 / 144 |
| Selected format | 8 kHz, antialias on, int8, `S=0.75` |
| Raw clip bytes | 1,152,000 |
| LittleFS total | 1,441,792 bytes |
| LittleFS used after save | 1,163,264 bytes |
| Filesystem overhead above raw audio | 11,264 bytes |
| Space remaining | 278,528 bytes |
| Expected / observed CRC32 | `a640f03c` |

The run resumed from a previously saved 16-clip prefix only after byte-for-byte
checking that prefix against the expected data. It then appended the remaining
128 clips. The completed 144-clip dump matched both the expected CRC and every
expected byte before and after reopening the serial connection. The recorded
LittleFS used count includes the final complete file.

A separate 64-byte PSRAM record was no longer addressable after the firmware
restarted: the post-reset stored count, CRC length, and dump length were all
zero. After a full power cycle, the 1,152,000-byte flash dump again matched the
expected dataset byte for byte and by CRC32 (`a640f03c`). The board detected
8 MiB of PSRAM. To test PSRAM across power loss, a known 64-byte sentinel was
then streamed into PSRAM and verified byte-for-byte with CRC32 `ffbae609`
before unplugging both cables. After reconnection, the board detected 8 MiB of
PSRAM but reported zero stored bytes and an empty PSRAM dump. The seeded record
did not survive power loss. Firmware-reset and physical power-cycle evidence
is in [psram_reset_results.csv](data/psram_reset_results.csv),
[power_cycle_results.csv](data/power_cycle_results.csv), and
[psram_power_cycle_results.csv](data/psram_power_cycle_results.csv).

![LittleFS partition usage after saving the 144-clip dataset.](plots/flash_utilization.png)

### Supporting data

Per-clip format results, representative SQNR data, allocation probes, flash
append checks, and reset/power-cycle results are retained in these files:

- [sqnr_results.csv](data/sqnr_results.csv) and [format_selection_results.csv](data/format_selection_results.csv): per-clip quantisation measurements.
- [storage_results.csv](data/storage_results.csv): SRAM/PSRAM capacity probes and full-transfer CRC results.
- [flash_clip_results.csv](data/flash_clip_results.csv) and [flash_results.csv](data/flash_results.csv): per-clip append checks and whole-dataset CRC results.
- [psram_reset_results.csv](data/psram_reset_results.csv), [power_cycle_results.csv](data/power_cycle_results.csv), and [psram_power_cycle_results.csv](data/psram_power_cycle_results.csv): reset and power-cycle evidence.

[test_plot.py](../../tests/test_plot.py) regenerates the Mission 1 and Mission 2
Matplotlib figures. The Mission 2 quantisation helpers and unit tests are in
[test_audio_analysis.py](../../tests/test_audio_analysis.py).

## 6. Analysis

### Prediction -> measurement -> gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---|---|---|
| Whine alias at 8 kHz without filtering | 7,217 Hz maps to 783 Hz | 783 Hz peak | 0 Hz gap; the measured fold matches the sampling prediction. |
| Int8 scale from 1.0 to 0.75 | About +2.50 dB median SQNR if unclipped and quantisation noise dominates | Paired median gain: +2.215 dB across 144 clips | -0.284 dB from the ideal estimate. The finite clips' signal distributions and quantisation errors do not behave as perfectly uniform, signal-independent noise. No samples clipped at either scale. |
| SRAM from initial largest block | At most 229,364 bytes, or 7.168 s int16 | Maximum allocation 221,172 bytes, or 6.912 s | -8,192 bytes (-0.256 s). Runtime allocations and stream setup reduce the space available to the recording buffer. |
| N16R8 PSRAM | 8,388,608-byte chip capacity | Maximum contiguous allocation 8,257,524 bytes | -131,084 bytes from chip size. The full largest allocation was nevertheless streamed and CRC-verified. |
| 144-clip int8 data in LittleFS | 1,152,000 raw bytes plus filesystem overhead | 1,163,264 bytes used in a 1,441,792-byte partition | 11,264 bytes above raw audio; 278,528 bytes remain. The dataset fits with measured margin. |
| 64-byte PSRAM record after full power cycle | The volatile record is expected to be cleared | 64 bytes and CRC `ffbae609` verified before unplug; 0 stored bytes and empty dump after reconnect; 8 MiB PSRAM detected | The record did not survive power loss, consistent with PSRAM being volatile. |

### Format decision

Use 8 kHz, `antialias=True`, int8, `S=0.75` for the saved 144-clip dataset.
It uses half the raw storage of int16, fits in LittleFS with 278,528 bytes
remaining, produced no clipping in the 144 clips, and improved median SQNR by
2.215 dB over int8 `S=1.0`. Int16 has much higher SQNR but its 2,304,000-byte
raw dataset exceeds the measured LittleFS partition. This is a storage and
quantisation decision; it does not establish classifier accuracy or complete
the later Mission 4 and Mission 5 targets.

## 7. What we learnt

- Filtering before decimation suppresses the 7,217 Hz whine that aliases to 783 Hz in an unfiltered 8 kHz stream.
- Int8 at 8 kHz with `S=0.75` stores all 144 clips in LittleFS with 278,528 bytes remaining and no clipped samples in this dataset.
- Int16 has much higher SQNR, but its 2,304,000-byte raw dataset does not fit in the current LittleFS partition.
- The largest verified buffers were 221,172 bytes in SRAM and 8,257,524 bytes in PSRAM; both full-capacity transfer CRC checks passed.
- Flash persisted through a physical power cycle with an exact byte match and CRC `a640f03c`; the seeded 64-byte PSRAM record did not survive, while 8 MiB of PSRAM was detected again.
- The `_silence` class has a lower median SQNR than word classes, so feature and classifier validation remains necessary before selecting a production format.

## 8. LLM log

No separate LLM numerical prediction was used for Mission 2. The alias,
quantisation, and storage expectations above were calculated from the stated
sampling and byte-count formulas, then checked against the spectra, all-clip
CSV data, and board measurements. The Mission 1 USB estimate and its measured
gap are documented in [the LLM log](../llm_log.md); that estimate was not used
to predict memory capacity or flash persistence. The README-required 512-point
FFT estimate is recorded there, and its relationship to the board's complete
feature-frame timing is analyzed in [the Mission 3 report](../mission3/mission3_report.md).
