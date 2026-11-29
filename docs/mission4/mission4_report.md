# Mission 4 - Nothing Lost

Module 2: The Doorbell's Ears

**Plot analyses:** [Measurer report](measurer.md) · [Skeptic report](skeptic.md)

## 1. Aim

Audit packet, sample, and feature-frame delivery for all 144 team clips; demonstrate
intentional packet-loss accounting; keep frame labels attached to their source
clips; determine loss-free board speed settings; and save a labelled feature
dataset with a concise data card.

## 2. Background

The capture uses team 24 audio filtered and resampled to 16 kHz, quantized as
little-endian int16 at scale 1.0, and sent in 320-sample packets. The board uses
the Mission 3 default feature settings: a 480-sample window, 320-sample hop, a
512-point FFT, and 40 log-mel values. COM6 is the CH343 USB-to-UART bridge at
921,600 baud; COM7 is native USB CDC.

Each clip is sent in its own `STREAM` command. This resets the board's local
sample and feature counters at clip boundaries and discards any incomplete tail
within that clip. A returned frame receives its `clip_id` and label from the
active clip record, never from a global `first_sample` offset. That keeps a
packet loss within one clip from moving the labels of later clips.

## 3. Prediction

For one second at 16 kHz, the input contains 16,000 samples, 32,000 int16 payload
bytes, and `ceil(16,000 / 320) = 50` sample packets. With a 480-sample window
and 320-sample hop, each isolated clip produces
`1 + floor((16,000 - 480) / 320) = 49` complete feature frames.

For 144 isolated clips, the predicted totals are 2,304,000 samples, 7,200 data
packets, and 7,056 feature frames. Each of the six classes has 24 clips, or
1,176 expected feature frames. If every stream's end marker is accepted,
`board["frames_ok"]` should be 51 per clip: 50 sample frames plus one end frame.
At speed 1, the expected loss-free result is exact sample and frame counts,
zero sequence gaps, zero bad CRCs in both directions, and a normal end reason.

The injected-loss check uses five clips (80,000 samples, 250 packets) so packet
200 is in range. The diagnostic stream uses one clip from each of five classes
(clip ids 0, 24, 48, 72, and 96). Skipping sequences 10, 11, and 200 should
send 247 packets and remove 960 samples from the board's received stream. The
sequence-gap counter should report three missing packets. `first_sample` is
measured in the board's received-sample coordinate; after dropped packets it
does not jump over the missing source samples. Frames crossing a gap mix
samples from either side.

## 4. Method

`[test_clip_measurement.py](../../tests/test_clip_measurement.py)` collects one audit row
per clip and port at speed 1, writes the selected port's returned features to
`data/labeled_features.csv`, runs the deliberate skip case, and probes increasing
feature-enabled speed settings plus the unpaced mode. It records the board's
`frames_ok`, `seq_gaps`, CRC counts, sample totals, feature totals, end reason,
and the host-side packet count. A trial is marked loss-free only when every
expected data packet, sample, and feature frame is accounted for and both CRC
counters and the sequence-gap count are zero.

The COM7 first pass had one complete timeout on clip 25. The retry phase records
that recovered attempt separately in `data/clip_retry_audit.csv`; the original
timeout remains in `data/clip_audit.csv` so it is not hidden.

The 144-clip dataset is captured separately on each requested port for the
integrity audit. The capture follows `clip_list(team)`: each isolated stream's
active `clip_id` and label are attached to its feature frames, while
`first_sample` records each window's position within that clip. The CSV stores
these values, the selected `--dataset-port`, a per-clip integrity flag, capture
attempt, and all 40 mel values. Because every clip has its own stream, no frame
straddles two clips; incomplete clip tails are discarded by the documented
whole-frame rule. `first_sample` alone is not used as a global label offset:
after packet loss it is compacted and no longer identifies the original source
position. The diagnostic skip stream is not added to the dataset.

`[test_stream_accounting.py](../../tests/test_stream_accounting.py)` implements the
predicted packet/frame counts, mapping from compressed received-sample offsets
back to original offsets when deliberate skipped sequence numbers are known,
detection of frames crossing a gap, and explicit clip-label attachment.

### Mission 4 role actions

| Role | Work carried out |
|---|---|
| Builder | Implemented clip-isolated streaming, per-packet and per-frame audit output, explicit clip-label assignment, and the injected-loss trace. |
| Measurer | Recorded all 144 clips at speed 1 on both ports, then measured the loss case and speed sweeps. |
| Skeptic | Kept host packets, board-valid frames, sequence gaps, CRC errors, samples, feature counts, and end reason as separate checks; preserved the timeout and retry as separate records. |
| Scribe | Recorded count predictions, measured gaps, plots, supporting CSV data, and the data card. |

## 5. Observations

### Speed 1 clip audit

All 144 clips were attempted at speed 1 on each interface. COM6 completed the
full first pass. COM7 had one complete timeout at clip 25; a separate retry of
that clip returned a complete stream. The unmodified first pass is in
[clip_audit.csv](data/clip_audit.csv), the recovered attempt is in
[clip_retry_audit.csv](data/clip_retry_audit.csv), and the final selected-port
dataset is in [labeled_features.csv](data/labeled_features.csv).

| Port | First-pass clips | Packets expected / received (first pass; after retry) | Samples expected / received (first pass; after retry) | Features expected / received (first pass; after retry) | Sequence gaps | Board CRC errors | Return CRC errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| COM7 - native USB CDC | 143/144 clean; clip 25 timed out, then recovered | 7,200 / 7,150; 7,200 after retry | 2,304,000 / 2,288,000; 2,304,000 after retry | 7,056 / 7,007; 7,056 after retry | 0 | 0 | 0 |
| COM6 - CH343 USB-UART | 144/144 clean | 7,200 / 7,200 | 2,304,000 / 2,304,000 | 7,056 / 7,056 | 0 | 0 | 0 |

The timeout on COM7 reported `why=timeout`, zero accepted frames, zero samples,
and zero features even though the host sent all 50 data packets. The retry
reported 51 valid board frames (50 data packets plus the end marker), all
16,000 samples, and all 49 expected features. The initial loss was recovered
without changing any clip labels.

The final COM7 dataset has 7,056 rows: 1,176 per class. It contains 7,007
frames from first attempts and 49 frames from the successful second attempt
for clip 25. Every retained row is marked loss-free.

![Received frames per class on both ports, with the COM7 retry shown separately.](plots/feature_counts_by_class.png)

The class-total bars show that only `off` is short on COM7 during the first pass;
the successful retry restores its expected 1,176 frames. The per-clip matrix
locates the same timeout at clip 25 and shows the clean result after recovery.

![Per-clip capture integrity on COM6 and COM7, before and after the retry.](plots/clip_pass_matrix.png)

### Labeled-feature relationships

The dataset plots summarize the 40 board-computed mel values by class and show
which bands move together across the saved frames. They are descriptive
summaries: frames overlap within each clip, so the 7,056 rows are not
independent examples for statistical significance claims.

![Per-class mean and within-class standard deviation across the 40 mel bands.](plots/class_feature_statistics.png)

![Pearson correlation between each pair of mel bands across the saved dataset.](plots/feature_band_correlation.png)

### Injected packet loss

The five-clip audit and per-feature offset trace are retained in
[skip_accounting.csv](data/skip_accounting.csv) and
[skip_feature_frames.csv](data/skip_feature_frames.csv).

| Check | Prediction | Measurement |
|---|---:|---:|
| Source packets | 250 | 250 |
| Host packets sent after deliberate skips | 247 | 247 |
| Board data packets received | 247 | 247 |
| Board sequence gaps | 3 | 3 |
| Board CRC errors / return CRC errors | 0 / 0 | 0 / 0 |
| Board samples received | 79,040 | 79,040 (960 absent) |
| Complete feature frames expected / received | 249 / 246 | 249 / 246 (3 fewer) |

The last complete frame before the first gap began at board offset 2,560. A
frame at 2,880 crossed the compact-coordinate boundary at 3,200. The first
fully post-gap frame reported `first_sample=3,200`, which maps to original
source sample 3,840: its offset is 640 samples behind because packets 10 and 11
were omitted. After packet 200 was skipped, a frame reported offset 63,360 but
mapped to source sample 64,320, a 960-sample shift. The trace shows the crossing
frames explicitly. If the label were calculated from the compact reported
offset across the concatenated diagnostic stream, 8 of 241 otherwise eligible
frames would receive the wrong class after the gaps. The dataset code avoids
this by binding each returned row to the explicit clip id and label for that
separate stream.

The accounting chart balances each stage explicitly: 250 source packets become
247 transmitted packets after the three planned omissions, all 247 reach the
board, and the remaining sample and feature deficits are 960 samples and three
frames. The offset chart shows the 640-sample then 960-sample source-coordinate
shift and distinguishes the two gap-crossing windows from the four clip-edge
windows. The naive global-offset label check is wrong on 8 of 241 eligible
frames; the separately streamed dataset does not use that global mapping.

![Packet, sample, and feature totals balanced around the intentional skips.](plots/skip_packet_balance.png)

![Source-offset drift and diagnostic label outcomes after the intentional skips.](plots/skip_offset_label_drift.png)

### Fastest tested loss-free setting

The speed sweep uses the same two-second feature-enabled probe on both ports.
The complete evidence is in [speed_sweep.csv](data/speed_sweep.csv).

| Port | Highest tested paced speed with zero loss | First paced speed with loss | Unpaced result |
|---|---:|---:|---|
| COM7 - native USB CDC | 7× (100/100 packets; 99/99 features) | 8× (86/100 packets; 85/99 features; 6 board CRC errors) | `speed=0` lost 43 packets and 43 features; 10 board CRC errors |
| COM6 - CH343 USB-UART | 32× tested, with no loss through that setting | None observed through 32× or unpaced | `speed=0` loss-free; 100/100 packets and 99/99 features in 703 ms (about 2.84× audio rate) |

COM6 did not reach a lossy setting. Requested speeds from 3× through 32× and
unpaced mode all took about 0.705 seconds for the two-second probe, so the
921,600-baud UART saturated near 2.84× effective audio speed; increasing the
requested multiplier did not increase the measured transfer rate. On COM7,
the first observed loss was at 8×, and unpaced mode was also lossy.

![Input-packet and feature-frame delivery across the speed sweep for COM7 and COM6.](plots/speed_loss_boundary.png)

The rate and duration plot separates host send rate from the board's reported
stream time. COM6 reaches a plateau near 2.84× real-time audio from speed 3
onward; requesting a larger multiplier does not shorten its roughly 705 ms
board time for the two-second probe. COM7 reaches higher send rates, but its
first loss occurs at speed 8. The error-counter plot shows why gap counts alone
are insufficient: COM7's lossy trials have trailing packet loss with zero
sequence gaps, while board CRC errors rise to 6 at speed 8 and 10 when unpaced.
Return-frame CRC errors remain zero in all speed trials.

![Host send rate and board-reported duration versus requested speed.](plots/speed_rate_latency.png)

![Missing-packet, sequence-gap, and CRC counters versus requested speed.](plots/speed_error_counters.png)

## 6. Analysis

### Prediction -> measurement -> gap

| Check | Numerical prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| One-clip packet count | 50 packets | 50 packets on every complete stream | Exact on 287/288 first-pass streams; the single COM7 timeout accepted none and had no CRC or sequence indication; retry completed. |
| One-clip feature count | 49 frames | 49 on every complete stream | Exact for all 144 clips on COM6 and after the COM7 clip-25 retry. |
| All 144 isolated clips | 7,200 packets; 2,304,000 samples; 7,056 frames | COM6 exact; COM7 7,150/7,200 packets and 7,007/7,056 frames first pass, exact after retry | The 50-packet shortfall was one whole timed-out clip, not a sequence-gap burst; `frames_ok`, samples, features, and `why` exposed it. |
| Injected loss | 3 sequence gaps; 960 samples absent; 247 packets sent | 3 gaps; 79,040/80,000 samples; 247/250 board data packets; 246/249 features | Exact packet and feature deficits; no CRC errors. `first_sample` stayed compact, then lagged source offsets by 640 and 960 samples. |
| COM7 speed boundary | Empirical boundary to measure | 7× clean; 8× lossy; unpaced lossy | Highest observed paced zero-loss speed was 7×; a two-second probe is a measured boundary, not a longer-duration guarantee. |
| COM6 speed boundary | Empirical boundary to measure | No loss at 32× or unpaced; about 2.84× effective transfer | No lossy setting was observed; the baud-limited sender saturated, so requests above that ceiling did not increase wire rate. |

### Figure index

| Figure | CSV source | Relationship or comparison shown |
|---|---|---|
| [feature_counts_by_class.png](plots/feature_counts_by_class.png) | `data/clip_audit.csv`, `data/clip_retry_audit.csv` | Received feature frames by class, port, and retry status. |
| [clip_pass_matrix.png](plots/clip_pass_matrix.png) | `data/clip_audit.csv`, `data/clip_retry_audit.csv` | Per-clip integrity on each port before and after the COM7 retry. |
| [speed_loss_boundary.png](plots/speed_loss_boundary.png) | `data/speed_sweep.csv` | Packet and feature delivery percentages by requested speed and port. |
| [speed_rate_latency.png](plots/speed_rate_latency.png) | `data/speed_sweep.csv` | Host send rate and board-reported stream time by requested speed. |
| [speed_error_counters.png](plots/speed_error_counters.png) | `data/speed_sweep.csv` | Missing packets, sequence gaps, and CRC errors by speed and port. |
| [skip_packet_balance.png](plots/skip_packet_balance.png) | `data/skip_accounting.csv` | Expected, deliberately skipped, transmitted, received, and missing packet/sample/frame counts. |
| [skip_offset_label_drift.png](plots/skip_offset_label_drift.png) | `data/skip_accounting.csv`, `data/skip_feature_frames.csv` | Compact-to-source offset drift, gap-crossing windows, clip-edge windows, and naive label mismatches. |
| [class_feature_statistics.png](plots/class_feature_statistics.png) | `data/labeled_features.csv` | Per-class mean and within-class standard deviation across all 40 mel bands. |
| [feature_band_correlation.png](plots/feature_band_correlation.png) | `data/labeled_features.csv` | Pearson correlation for every pair of mel bands across saved frames. |

`first_sample` counts samples received by the board; it is not an original
source timestamp. When packets are missing, later offsets remain compacted.
The skip trace maps offsets back to source positions only because the deliberate
missing sequence numbers are known. The full-corpus dataset avoids cross-clip
label drift by assigning each frame the active clip's explicit id and label.
Any clip with a packet, sample, CRC, or feature mismatch is marked as not
loss-free in the dataset so it can be excluded from downstream training.

## 7. What we learnt

- The three deliberate omissions produced exactly three sequence gaps. A full
  stream timeout had no sequence gap because the board accepted no valid packet;
  the frame, sample, feature, and end-reason checks exposed it.
- After one recorded retry, the dataset has 7,056 clean rows across 144 clip ids,
  with 1,176 frames per class. No incomplete clip was relabelled as a later one.
- In the concatenated skip diagnostic, using `first_sample` as a global source
  offset would mislabel 8 of 241 eligible frames. The dataset attaches labels
  from the active clip record instead.
- COM7's highest tested paced zero-loss setting was 7×. COM6 stayed loss-free
  through 32× and unpaced mode but saturated near 2.84× effective audio speed.

## 8. Data card

See [data_card.md](data_card.md) for the dataset source, stream settings,
per-class usable frame counts, packet-loss evidence, known limitations, and
appropriate and inappropriate uses.
