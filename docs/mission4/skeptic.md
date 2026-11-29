# Mission 4 — Skeptic's Plot Report

Module 2: The Doorbell's Ears  
Role: Skeptic — Ram Charan

## 1. Aim

Review the Mission 4 figures for incomplete accounting, hidden retry effects, invalid independence assumptions, offset/label errors, and overinterpretation of short speed tests.

## 2. Scope of the evidence

The clean corpus uses clip-isolated streams, so explicit clip identity is retained even when a separate diagnostic stream loses packets. The COM7 first-pass timeout is preserved alongside the retry. All plotted speed points come from short two-second probes; the full-corpus counts are a separate paced capture.

## 3. Plot-by-plot skeptical review

### 3.1 Feature counts by class

[View `feature_counts_by_class.png`](plots/feature_counts_by_class.png)

The first-pass deficit appears under `off` because clip 25 is labeled `off`; this is a consequence of one missing clip, not evidence that the board computes fewer features for that class. After retry, the aggregate count is restored, but the first-pass failure remains relevant to reliability.

The bars show frame counts only. They do not measure audio quality or estimate how often another capture would time out. Keep the retry as a separate attempt in any summary so the recovered total is not mistaken for a flawless first pass.

### 3.2 Per-clip capture integrity

[View `clip_pass_matrix.png`](plots/clip_pass_matrix.png)

The binary pass/fail colors hide both the severity and the cause of a failure. The red cell for clip 25 is consistent with the recorded complete timeout, but the matrix alone cannot distinguish a timeout from corruption or partial delivery. The CSV audit and recorded end reason supply that detail.

The retry should remain a separate row in summaries. Combining the retry with the first attempt into a single green cell would conceal the initial failure and overstate first-pass reliability. This plot is a compact integrity audit, not an explanation of the underlying transport event.

### 3.3 Class feature statistics

[View `class_feature_statistics.png`](plots/class_feature_statistics.png)

The heat maps summarize means and standard deviations across 7,056 feature rows, but many rows are overlapping windows from the same one-second recording. Their smooth structure does not create thousands of independent examples. Different loudness, recording conditions, or the particular clips selected may explain part of the class pattern.

Use these plots descriptively. A claim about classifier performance or general class separability would need clip-level aggregation and held-out clips, so that repeated frames from the same recording cannot appear to provide independent evidence for the result.

### 3.4 Feature-band correlation

[View `feature_band_correlation.png`](plots/feature_band_correlation.png)

The positive blocks may reflect overlap between adjacent mel filters, shared loudness changes, temporal content, or differences in class composition. Since the matrix pools labels and repeated frames, those group-level differences and within-clip dependence can create or strengthen correlations.

The chart does not establish that correlated bands are interchangeable for prediction. Removing dimensions on this basis alone could discard useful class information. Feature pruning should be evaluated with a classifier and clip-level splits, with the same validation protocol before and after removal.

### 3.5 Packet, sample, and feature balance after skips

[View `skip_packet_balance.png`](plots/skip_packet_balance.png)

This deliberate omission run is a controlled check of the expected packet-to-sample-to-feature accounting. The agreement between 247 packets received, 79,040 samples, and 246 resulting frames is useful because the planned skips are known in advance and the different totals reconcile.

It does not test arbitrary cable faults, corrupted packets, receiver-buffer overruns, or spontaneous transport loss. These are deliberately injected omissions, so the result should be presented as validation of this specific accounting path rather than evidence of real-world failure frequency.

### 3.6 Offset drift and naive label check

[View `skip_offset_label_drift.png`](plots/skip_offset_label_drift.png)

The 640- and 960-sample offsets can be calculated because the deliberately skipped packet locations are known. During an unknown loss event, compact `first_sample` values alone do not reveal where those samples belonged in the source recording. The plot's eight label mismatches among 241 eligible frames illustrate the failure of one particular global-offset rule.

That result is not a label-error estimate for the clean corpus, which uses clip-isolated streams and explicit clip identity. It demonstrates a specific mapping hazard and supports retaining sequence and clip metadata when source alignment matters.

### 3.7 Speed-dependent packet and feature delivery

[View `speed_loss_boundary.png`](plots/speed_loss_boundary.png)

The transition from complete delivery at COM7 speed 7 to loss at speed 8 brackets an observed change between these tested settings. It is not an exact physical threshold: only one short probe is shown per point, and host scheduling or board state may affect an individual result.

COM6's complete points mean that no loss was observed in this sweep, not that all higher rates or longer stress runs will succeed. Pair the percentages with error counters and duration; a delivery percentage alone is not a reliability certification.

### 3.8 Send rate versus board stream duration

[View `speed_rate_latency.png`](plots/speed_rate_latency.png)

The host send-rate curve measures how quickly the host submits bytes, not how many bytes the board accepts and processes. COM7 can show a higher submission rate while losing packets; COM6's plateau is consistent with the UART limit for this setup and packet format.

Board-reported stream duration can remain short even when packets are missing, so the right panel must be read alongside delivery and error counters. It is not an end-to-end latency measure and cannot by itself establish that the stream was complete or timely.

### 3.9 Error counters across the speed sweep

[View `speed_error_counters.png`](plots/speed_error_counters.png)

Zero sequence gaps do not prove that no packets were lost. A missing trailing packet cannot be identified through a sequence discontinuity if no later packet arrives. CRC errors instead count malformed frames that were received, while missing-packet totals capture another failure mode.

The zero returned-frame CRC count is useful but does not prove that every feature frame was returned. Compare it with packet totals and feature counts, and state each counter's meaning explicitly. These measures complement one another; none can stand in for the others.

## 4. Prediction → measurement → gap

| Claim | Prediction or claim | Evidence | Skeptical assessment of the gap |
|---|---|---|---|
| Dataset contains all expected frames | 7,056 total, 1,176 per class | COM6 exact; COM7 first pass short by 49, then retry restores 7,056 | Correct after retry; first-pass reliability is 143/144 on COM7 and must remain visible. |
| Skip accounting detects omissions | Three planned skips should yield 3 gaps, 960 lost samples, 3 fewer features | Exact results, zero CRC errors | Strong validation for this controlled pattern; not every spontaneous loss mode. |
| Labels remain correct after gaps | Avoid global source offsets | 8/241 naive global mapping mismatches; dataset uses clip-isolated labels | Demonstrates a specific hazard; does not measure general labeling error in all future data. |
| COM7 safe speed | Identify highest tested loss-free speed | 7× clean, 8× loses; unpaced also loses | One two-second result per speed; not a long-term guarantee. |
| COM6 capacity | Detect measured pipe ceiling | Saturates around 2.84× with no loss through tested 32×/unpaced | Supports UART saturation in these settings; no loss boundary was reached. |

## 5. Skeptic's finding

Mission 4's strongest evidence is the cross-checking of counts and the deliberate skip trace. The first-pass timeout is properly preserved, and its retry restores a complete dataset without rewriting history. The main risks in interpreting the plots are treating retries as first-pass success, treating frames as independent samples, equating no sequence gaps with no packet loss, and extending two-second speed observations into long-term guarantees.

## 6. Unresolved checks

For reliability estimates, repeat full-corpus captures and speed points, preserving every attempt and host/board state. For spontaneous loss diagnosis, test controlled injected faults beyond known sequence omissions. For feature relationships, use clip-level inference and held-out evaluation. Keep packet count, sequence gaps, CRC, sample count, feature count, and end reason as separate checks in future audits.
