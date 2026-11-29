# Mission 4 — Measurer's Plot Report

Module 2: The Doorbell's Ears  
Role: Measurer — John Niranjan

## 1. Aim

Interpret all Mission 4 plots as evidence about capture completeness, intentional packet skips, sample-coordinate drift, feature labeling, and speed-dependent transport behavior.

## 2. Method and measurement basis

The data are 144 one-second, filtered 16 kHz clips, sent separately as int16 at 320 samples per packet. The board uses a 480-sample window and 320-sample hop, producing 49 complete feature frames per clip. COM6 is CH343 USB-UART at 921,600 baud; COM7 is native USB CDC. The injected skip run covers five clips and deliberately omits packets 10, 11, and 200. Speed-sweep points are two-second probes.

## 3. Plot-by-plot observations and interpretation

### 3.1 Feature counts by class

[View `feature_counts_by_class.png`](plots/feature_counts_by_class.png)

The reference line is 1,176 feature frames for each class. COM6 reaches that count throughout, and COM7 reaches it after the recorded retry. On the COM7 first pass, the `off` class has 1,127 frames, exactly 49 below target; the other class totals meet expectation.

Because clip 25 belongs to `off` and failed as a whole stream, the class-level shortfall is explained by one missing clip rather than evidence that the board computes fewer features for that label. Keeping the first-pass and retry bars visible is useful: the retry restores the corpus total, while the initial timeout remains part of the reliability record.

### 3.2 Per-clip capture integrity

[View `clip_pass_matrix.png`](plots/clip_pass_matrix.png)

Each cell records whether one clip capture met the specified integrity checks. Every COM6 clip passes; on COM7, only clip 25 fails during the first pass, and the retry passes. The matrix makes the isolated failure easy to locate without hiding it inside a corpus-wide total.

A passing cell means the recorded packet, sample, and frame criteria were satisfied. It does not rate the audio's acoustic quality, and the green/red encoding does not explain why the first attempt timed out. That cause must be taken from the capture log rather than inferred from color alone.

### 3.3 Class feature statistics

[View `class_feature_statistics.png`](plots/class_feature_statistics.png)

The first heat map reports mean log-mel level for each class and mel band across the 7,056 feature rows. The `_silence` row is low through most middle bands, while the speech classes show stronger frequency structure. The second heat map reports within-class standard deviation: several low and middle bands vary more for `go` and `_unknown` than for `_silence`.

Together, these panels describe both typical level and variability in the captured set. Since many rows come from overlapping frames within the same one-second clip, the 7,056 rows are not 7,056 independent recordings. The patterns are useful summaries of this dataset, but should not be interpreted as precise population estimates or proof of class separability.

### 3.4 Feature-band correlation

[View `feature_band_correlation.png`](plots/feature_band_correlation.png)

The matrix shows positive association among many nearby mel bands, with broader blocks spanning low and high-frequency regions. Bands that rise and fall together may be responding to shared speech energy, broad spectral envelopes, or differences between classes and clips.

Because all labels are pooled, the correlations include between-class as well as within-class patterns. Correlation does not show that one band causes another, nor does it prove that a band is redundant for prediction. A feature-removal decision would require clip-level classifier evaluation after the feature set is changed.

### 3.5 Packet, sample, and feature balance after skips

[View `skip_packet_balance.png`](plots/skip_packet_balance.png)

The chart follows the deliberate omission experiment through three counts. Of 250 source packets, three are intentionally skipped, leaving 247 packets sent and received. Those packets contain 79,040 of the 80,000 expected samples, and the feature count falls from 249 expected frames to 246. No CRC failures are recorded.

The consistent deficits—three packets, 960 samples, and three feature frames—show how this known skip pattern propagates through the pipeline. Displaying all stages matters because a packet counter alone cannot say how many samples or derived frames were affected. These are intentionally injected omissions, not spontaneous transport errors.

### 3.6 Offset drift and naive label check

[View `skip_offset_label_drift.png`](plots/skip_offset_label_drift.png)

The left panel tracks how the board's compact sample coordinate diverges from the original source after omitted packets. The offset reaches 640 samples after the first two skips and 960 after the third. The right panel tests a naive global label mapping based on compact `first_sample`: eight of 241 eligible frames receive a mismatched label. It also identifies two windows that cross a packet gap and four that cross clip boundaries.

This comparison shows why a compact coordinate should not be treated as an original-file timestamp. Labels should follow the explicit active clip, and reconstructing source positions across a gap requires the missing sequence information. The 8/241 result is specific to this diagnostic stream and mapping rule; it is not the error rate of the clean, clip-isolated corpus.

### 3.7 Speed-dependent packet and feature delivery

[View `speed_loss_boundary.png`](plots/speed_loss_boundary.png)

The delivery curves show different observed behavior on the two ports. COM7 remains at 100% through speed 7, falls to 86% at speed 8, and reaches 57% in unpaced mode for both packets and features. COM6 remains complete at every tested point, including speed 32 and unpaced operation.

These values identify the settings at which loss appeared in the two-second probes, but they do not define guaranteed limits for longer sessions or other host conditions. The absence of loss on COM6 means no failure was observed within this sweep; it does not show where COM6 would eventually fail.

### 3.8 Send rate versus board stream duration

[View `speed_rate_latency.png`](plots/speed_rate_latency.png)

The left panel shows COM6 host send rate reaching a plateau near 2.84 times real-time audio from about speed 3 onward. In the right panel, board-reported stream duration stays near 705 ms for the two-second probe. COM7's host send rate continues to increase at faster settings, but the separate delivery plot shows that packet and feature loss also begins at the upper settings.

Reading the panels together prevents the host-side rate from being mistaken for useful accepted throughput. A faster write is not a better operating point if the receiver misses packets. Board duration is also only one timing measure; by itself it does not describe end-to-end latency or stream integrity.

### 3.9 Error counters across the speed sweep

[View `speed_error_counters.png`](plots/speed_error_counters.png)

The counters distinguish several failure modes. At COM7 speed 8, 14 packets are absent and 6 input CRC errors are recorded; in the unpaced run, 43 packets are absent and 10 input CRC errors occur. COM6 remains at zero for the displayed counters. Sequence-gap counts are still zero in the lossy COM7 runs, and returned-frame CRC errors are zero throughout.

The zero gap count is compatible with trailing packet loss: without a later packet, the receiver has no sequence number that exposes the missing tail. CRC failures, missing packets, and returned-frame integrity therefore describe different events and should remain separate. The paired counter plot makes this distinction visible and explains why a single “errors” total would be misleading.

## 4. Prediction → measurement → gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| One clip | 50 packets, 16,000 samples, 49 features | Exact on complete streams; COM7 clip 25 timed out and returned none on first pass | One whole-stream timeout had no accepted packets; independent counts and timeout reason exposed it. Retry restored the clip. |
| Full corpus | 7,200 packets, 2,304,000 samples, 7,056 frames | COM6 exact; COM7 short by one clip on first pass, exact after retry | First-pass COM7 missed 50 packets, 16,000 samples, and 49 features; retry was recorded separately. |
| Deliberate skips | 3 packets missing; 960 samples and 3 feature frames absent | 247/250 packets, 79,040/80,000 samples, 246/249 frames, 3 sequence gaps | Exact accounting; no CRC errors. Compact `first_sample` lags source coordinates by 640 then 960 samples. |
| COM7 speed boundary | Empirical boundary to measure | 7× clean, 8× lossy; unpaced loses 43 packets and 43 features | Two-second test gives an observed boundary, not a long-run guarantee. |
| COM6 speed boundary | Empirical boundary to measure | No loss through 32× or unpaced; transfer saturates near 2.84× | No failing rate was observed; the UART became the measured bottleneck. |

## 5. Measurer's finding

The figures reconcile packet, sample, and feature counts, localize the one COM7 first-pass timeout, and show the successful retry without hiding the original failure. The intentional skip trace demonstrates that compact board offsets are not source timestamps. For speed behavior, COM7 loses data above the tested paced boundary, while COM6 saturates at the UART rate without observed loss in this sweep.

## 6. Measurement limitations

The full capture audit is one pass plus one explicitly retained retry. Speed points are two-second probes, not repeated long-duration trials. Correlation and class-statistic plots use overlapping frames. The injected-loss trace is a controlled diagnostic and is not part of the clean labeled dataset. See [mission4_report.md](mission4_report.md), the [data card](data_card.md), and [audit log](audit/audit_log.md).
