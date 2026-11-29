# Mission 2 — Measurer's Plot Report

Module 2: The Doorbell's Ears  
Role: Measurer — John Niranjan

## 1. Aim

Interpret Mission 2 plots on aliasing, quantization quality, usable memory, and flash storage. The report distinguishes spectra and SQNR captured from the audio data, measured memory limits, and the verified flash file from explanatory calculations.

## 2. Method and measurement basis

The plots use the recorded silence clip, the specified 8 kHz sampling/filter settings, the SQNR CSV, board allocation results, and LittleFS usage. At 8 kHz, Nyquist is 4 kHz. The spectrum identifies a 7,217 Hz component in the source; its fold relative to an 8 kHz sampling rate is 783 Hz. SQNR comparisons involving the 144-clip boxplot and the separate two-clip comparison are not the same sample set.

## 3. Plot-by-plot observations and interpretation

### 3.1 Silence spectra and aliasing

[View `silence_spectra.png`](plots/silence_spectra.png)

The figure follows the same clip through three stages: its 48 kHz source spectrum, the result after 8 kHz sampling without an antialias filter, and the result after filtering before the 8 kHz conversion. The source contains a strong component near 7,217 Hz. Because 8 kHz sampling has a Nyquist limit of 4 kHz, this component cannot remain at its original frequency after downsampling.

In the unfiltered 8 kHz panel, the energy folds to about 783 Hz, as predicted by abs(7,217 − 8,000) = 783 Hz. In the filtered panel, high-frequency energy is attenuated before decimation and the corresponding low-frequency spike is no longer prominent. The comparison clearly demonstrates the aliasing mechanism for this recording, while remaining specific to the clip and filter settings used.

### 3.2 SQNR by format and scale

[View `format_selection_sqnr.png`](plots/format_selection_sqnr.png)

The grouped distributions summarize 144 filtered 8 kHz clips for each format and scale. Median SQNR is about 27.97 dB for int8 S=1.0, 30.17 dB for int8 S=0.75, and 75.99 dB for int16. The higher int16 result is consistent with its finer quantization resolution. Within int8, the S=0.75 group has the higher median, and the spread indicates that individual clips do not all achieve the same SQNR.

Subtracting the two displayed int8 medians gives 2.202 dB, while the Mission 2 report's paired median per-clip gain is 2.215 dB. These are distinct summaries: the first compares group medians, and the second calculates each clip's gain before taking the median. No samples clipped at either scale in this 144-clip test. The pooled distributions nevertheless hide class-dependent behavior; quiet `_silence` clips have much lower SQNR than speech. Thus the figure supports an overall measured ordering, while per-class results remain necessary for choosing a robust scale.

### 3.3 SQNR comparison for selected clips

[View `sqnr_comparison.png`](plots/sqnr_comparison.png)

This chart compares two selected examples at filtered 16 kHz: one `on` clip and one `_silence` clip. For `on`, SQNR is about 79.6 dB for int16, 31.4 dB for int8 S=1, and 37.3 dB for int8 S=0.5. For `_silence`, the values are about 64.5, 16.3, and 22.3 dB. Quantization noise therefore forms a larger fraction of the quiet clip's signal than of the spoken clip.

The smaller int8 scale improves both examples relative to S=1. This is consistent with a finer quantization step when the input remains within range, but two selected clips cannot establish how often this improvement occurs across the corpus or how often clipping offsets it. This plot is illustrative; the 144-clip boxplot summarizes a broader, separate experiment at 8 kHz.

### 3.4 Storage capacity

[View `storage_capacity.png`](plots/storage_capacity.png)

The bars compare four capacity figures with different meanings: the largest tested contiguous SRAM allocation (221,172 bytes), the largest tested PSRAM allocation (8,257,524 bytes), the LittleFS partition capacity (1,441,792 bytes), and the selected raw dataset size (1,152,000 bytes). The logarithmic axis allows the much smaller SRAM allocation and the multi-megabyte storage values to be read on one chart.

These bars should not be treated as interchangeable “free memory” values. SRAM and PSRAM refer to allocation tests, the LittleFS bar is the configured filesystem partition, and the dataset bar is its raw payload. In particular, a largest contiguous allocation is not the same as total free memory, and the LittleFS partition is not the full flash-chip size. The plot is useful for planning only when those distinctions remain explicit.

### 3.5 Flash utilization and persistence

[View `flash_utilization.png`](plots/flash_utilization.png)

The stacked bar accounts for the complete 1,441,792-byte LittleFS partition: 1,152,000 bytes of raw audio, 11,264 bytes of overhead, and 278,528 bytes remaining. Most of the available space is used by the selected dataset, while the explicitly shown overhead explains why the stored file occupies more than the audio payload alone.

After a full power cycle, the saved bytes were read back and the CRC `a640f03c` matched the expected value. That is direct evidence that this dataset persisted through this reconnect. It does not demonstrate behavior during an interrupted write or repeated flash cycles, and the free-space figure applies only to the selected partition and recording settings.

## 4. Prediction → measurement → gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| 7,217 Hz tone sampled at 8 kHz | Alias at abs(7,217 − 8,000) = 783 Hz | Unfiltered 8 kHz spectrum shows the folded peak near 783 Hz | As predicted for this sinusoidal component; filtering removes the visible fold in this example. |
| Smaller int8 scale | About +2.50 dB paired median gain if unclipped | Group medians are 27.966 and 30.168 dB; paired median gain is +2.215 dB over 144 clips, with no clipping | The paired gain is 0.285 dB below the ideal estimate; clip signal distributions and quantization error are not perfectly uniform or signal-independent. |
| 16 kHz selected-clip SQNR | Lower scale may improve quantization quality | S=0.5 exceeds S=1 for both plotted clips | The two examples support the direction, but do not quantify the full dataset distribution. |
| Flash fit and persistence | 144 clips should fit under selected partition settings | 1,163,264 bytes used, 278,528 free; CRC matched after power cycle | Dataset fit and persistence were verified for this one saved dataset; no claim about future writes follows. |

## 5. Measurer's finding

The figures connect filter-before-decimation to suppression of an observed 783 Hz alias, show the int16/int8 SQNR trade-off, and distinguish volatile allocation capacity from persistent flash space. The full 144-clip SQNR distribution and the post-power-cycle CRC are stronger evidence than the two selected examples or a capacity bar alone.

## 6. Measurement limitations

The spectra use one synthetic silence recording. The selected SQNR comparison uses two clips, while the boxplot pools classes and can hide quiet-class behavior. Maximum allocation measurements depend on the tested allocation shape and current runtime state. Flash free-space values reflect one partition and one saved dataset. See [mission2_report.md](mission2_report.md), the [Mission 2 data](data/), and [audit log](audit/audit_log.md).
