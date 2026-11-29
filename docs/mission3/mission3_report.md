# Mission 3 - Features on the Board

Module 2: The Doorbell's Ears

**Plot analyses:** [Measurer report](measurer.md) · [Skeptic report](skeptic.md)

## 1. Aim

Implement the README feature recipe in NumPy, optimize the ESP32-S3 feature
pipeline, validate its outputs against NumPy on the same quantized samples, and
measure board compute time, stream lag, loss, return bandwidth, and speed limits
on both serial interfaces.

## 2. Background

The default feature frame uses a 480-sample (30 ms) symmetric Hann window, a
320-sample (20 ms) hop, a 512-point FFT, and 40 log-mel bands. The alternate
setting uses a 400-sample (25 ms) window, a 160-sample (10 ms) hop, and 13 MFCC
outputs. `compute_us` measures the board's `FeaturePipeline::compute()` call;
`lag_s` measures when each frame arrives relative to its requested audio time.

The board is an ESP32-S3-DevKitC-1 N16R8 running at 240 MHz. COM6 is the CH343
USB-to-UART bridge on the COM/UART connector. COM7 is the ESP32-S3 native USB
CDC connection on the USB connector. COM6 uses 921,600 baud; COM7 is not
clocked by a UART baud setting.

| Port | Interface | Connector |
|---|---|---|
| COM6 | CH343 USB-to-UART bridge | COM/UART USB-C |
| COM7 | ESP32-S3 native USB CDC | USB USB-C |

## 3. Prediction

The LLM estimate for an isolated 512-point single-precision radix-2 FFT was
0.30 ms, with a 0.20-0.40 ms range at 240 MHz. This estimate covers the FFT
kernel only. Windowing, power calculation, mel filtering, logarithms, optional
DCT, and frame handling add to a complete feature frame.

The default hop gives 16,000 / 320 = 50 feature frames per second. The
25 ms / 10 ms setting gives 100 frames per second. At the protocol level, one
40-value feature frame is 181 bytes: 160 feature bytes, 8 metadata bytes, and
13 bytes of header and CRC. One 13-value MFCC frame is 73 bytes. The predicted
steady return rates are therefore 9,050 B/s and 7,300 B/s respectively.

The 10-second streams should produce 499 default frames and 998 alternate
frames because the README discards incomplete windows. At `speed=1`, the
optimized compute time should remain below the 20 ms default hop and the 10 ms
alternate hop, with all frames received and no CRC errors or sequence gaps.

## 4. Method

### NumPy and C++ validation

`tests/test_preprocessing.py` implements complete-frame extraction and the
symmetric Hann window. `tests/test_feature_extraction.py` implements the
NumPy log-mel and optional orthonormal DCT-II pipeline. The tests cover framing,
silence, tones, alternate output dimensions, and invalid FFT settings.

`tests/test_cpp_feature_validation.py` compiles `tests/feature_harness.cpp` against the
same `features.h` used by the firmware. It compares C++ and NumPy on
reconstructed int16 silence, impulse, 1 kHz tone, and deterministic broadband
samples for both configurations. Its numeric results are written to
[feature_validation.csv](data/feature_validation.csv).

### Firmware and board streams

The direct DFT was replaced with an in-place radix-2 FFT. `begin()` precomputes
and caches the FFT twiddle factors; each frame reuses them. The existing window,
power normalization, mel filters, log floor, and DCT equations remain in place.
The updated sketch was compiled with Arduino ESP32 core 3.2.1 and uploaded to
COM7.

The test audio was built from one filtered 16 kHz example of each team 24 class,
repeated and cropped to 10 seconds. It was quantized and packed as int16 at
scale 1.0. NumPy decoded those exact bytes for the board comparison. Each
10-second default and alternate stream was run twice on COM7 and twice on COM6
at `speed=1`, `samples_per_packet=320`, `feat=True`, and `store=none`.

Short two-second sweeps tested `feat=False` and `feat=True` at progressively
higher speed settings. A loss-free run required all input data packets to be
accepted and, with features enabled, all expected feature frames to be
returned. The sweep CSV retains board elapsed milliseconds, accepted packet
counts, sequence gaps, CRC errors, compute times, and lag. The reported feature
return byte counts use the protocol framing formula and exclude the summary
packet.

### Mission 3 role actions

| Role | Work carried out |
|---|---|
| Builder | Implemented the NumPy pipeline, added three separate test modules, replaced the direct DFT with a cached-twiddle radix-2 FFT, and uploaded the firmware. |
| Measurer | Ran two 10-second trials for both feature settings on COM6 and COM7, then recorded compute time, lag, output counts, byte rates, and speed sweeps. |
| Skeptic | Compared both implementations on the same int16-reconstructed data, checked frame counts and CRC/sequence counters, and treated burst losses and short speed probes as limits on the conclusion. |
| Scribe | Recorded predictions, measurements, gaps, port identities, figures, and reproducible CSV evidence in this report. |

## 5. Observations

### Log-mel examples

The shared Matplotlib runner generates one log-mel plot for each of the six
classes. It uses filtered team 24 audio at 16 kHz, a 30 ms window, and a 20 ms
hop.

![Mission 3 log-mel features for one example from each class.](plots/log_mel_by_class.png)

### Feature validation

All outputs in the C++ host harness stayed within the required 0.05 tolerance
of the NumPy results on reconstructed int16 samples.

| Configuration | Signals compared | Maximum absolute output error | Limit |
|---|---|---:|---:|
| 30 ms window, 40 log-mel values | Silence, impulse, 1 kHz tone, random int16 | 0.017701 | 0.05 |
| 25 ms window, 13 MFCCs | Silence, impulse, 1 kHz tone, random int16 | 0.015655 | 0.05 |

The largest host-harness difference occurred on the 1 kHz tone and remained
below the limit. On the board, the largest observed same-sample error was
0.0001011 for the default features and 0.0001075 for the MFCC setting. The
test results are in [feature_validation.csv](data/feature_validation.csv), and the
board comparisons are in [board_feature_stream.csv](data/board_feature_stream.csv).

![Host C++ and board feature errors compared with NumPy for both configurations.](plots/numpy_validation_error.png)

### Ten-second board streams at speed=1

Values below summarize two runs per port and setting. Compute and mean-lag
values are the averages of the two run means; maxima are the largest observed
per run.

| Port | Features | Expected / received per run | Mean compute | Worst frame compute | Mean lag | Worst lag | Data sent to board | Estimated framed feature return |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| COM7 - native USB CDC | 40 log-mel | 499 / 499 | 1,622.7 μs | 1,814 μs | 15.65 ms | 35.47 ms | 320,000 B | 90,319 B total; 9,031.9 B/s |
| COM6 - CH343 UART | 40 log-mel | 499 / 499 | 1,627.8 μs | 1,814 μs | 21.59 ms | 22.27 ms | 320,000 B | 90,319 B total; 9,031.9 B/s |
| COM7 - native USB CDC | 13 MFCC | 998 / 998 | 1,648.6 μs | 1,835 μs | 16.77 ms | 30.64 ms | 320,000 B | 72,854 B total; 7,285.4 B/s |
| COM6 - CH343 UART | 13 MFCC | 998 / 998 | 1,650.6 μs | 1,831 μs | 21.21 ms | 26.38 ms | 320,000 B | 72,854 B total; 7,285.4 B/s |

Every 10-second run accepted all 500 data packets and returned every expected
feature frame. Board sequence gaps, input CRC errors, and return CRC errors
were zero. The default profiles returned 49.9 frames/s over the finite
10-second clip; the alternate profiles returned 99.8 frames/s. The measured
per-frame compute time was below both hop intervals, including the 10 ms MFCC
hop.

The streams passed the loss check, but not every frame met a strict one-hop
arrival deadline. For the default 20 ms hop, mean lag was 15.65 ms on COM7 and
21.59 ms on COM6; maximum lag reached 35.47 ms and 22.27 ms respectively.
Thus the board processed the complete stream without cumulative frame loss,
while individual frames sometimes arrived late. These measurements do not
isolate whether the short lag peaks came from host scheduling, serial buffering,
or board output timing.

The same-sample board error stayed below 0.000108 in all four settings. Mean
compute time differed by about 5.0 μs between ports for the default profile
(about 0.31%); this small difference is not evidence of a compute advantage
for either port. COM7 had about 5.9 ms lower mean lag on the default profile.
These are two trials per condition, so the lag difference should be treated as
an observation for this host and setup, not a universal interface property.

![Compute time, mean lag, and framed return rate by port and feature setting.](plots/port_setting_comparison.png)

### Before and after optimization

The pre-optimization 2-second COM7 probe used the direct DFT. It measured a
mean of 1,863,786 μs per returned frame, with only 7 of 99 expected features
arriving; 92 frames were missing and mean lag was 7,439 ms. A separate
10-second direct-DFT stream returned 16 of 499 expected frames, with mean lag
15,762 ms. The before-run records are
[baseline_compute_probe.csv](data/baseline_compute_probe.csv) and
[baseline_feature_stream.csv](data/baseline_feature_stream.csv).

After optimization, the COM7 default mean was 1,622.7 μs per frame, with 499
of 499 returned at speed=1 and 15.65 ms mean lag. This is about 1,149 times
faster by the measured per-frame mean and removes the prior compute backlog.
The optimized board compute time is now a small fraction of each hop interval.

![Direct-DFT baseline versus optimized compute time and 10-second frame delivery.](plots/optimization_before_after.png)

### Speed limits and bottlenecks

Two-second speed tests recorded the following boundaries:

| Port | Features | Fastest tested complete delivery | First tested setting with loss | What the counters showed |
|---|---|---:|---:|---|
| COM7 - native USB CDC | Off | `speed=10` | `speed=11` | At 10, 100/100 data packets arrived. At 11, 88/100 arrived, 12 sequence gaps and 6 CRC errors were recorded. `speed=0` delivered only 65/100. |
| COM7 - native USB CDC | On | `speed=7` | `speed=8` | At 7, 99/99 features arrived, with 187.3 ms maximum lag. At 8, 85/99 arrived, 14 features were missing, and 6 board CRC errors occurred. `speed=0` delivered 58/99 features. |
| COM6 - CH343 UART | Off | `speed=0` | None in tested settings | All 100/100 data packets arrived at `speed=0`; the board took 703 ms to receive two seconds of int16 audio. |
| COM6 - CH343 UART | On | `speed=0` | None in tested settings | All 99/99 features arrived at `speed=0`; the board took 707 ms. Compute averaged 1,671 μs/frame. |

![Received packet and feature percentages over the speed sweep for COM7 and COM6.](plots/speed_delivery.png)

![Mean and maximum feature lag over speed, with the default 20 ms hop marked.](plots/speed_latency.png)

On COM7 with features enabled, `speed=4` was the fastest tested setting whose
maximum lag stayed below one 20 ms hop (12.9 ms). At `speed=5`, all features
arrived, but the maximum lag rose to about 80.3 ms. Thus the highest complete
delivery setting (`speed=7`) is not a real-time setting; the stream is late
even though it eventually returns every frame. The `speed=8` loss, increased
compute measurements during overload, and burst failures identify the board's
feature receive/compute path as a constraint on native USB at high rates.

COM6 delivered 64,000 int16 payload bytes in 703 ms at `speed=0`, about
91,000 payload B/s. Increasing the requested speed from 4 through 12 did not
reduce that board time, which is close to the 92,160 B/s ideal for 921,600-baud
8N1 UART before framing. The UART pipe is the limiting factor in these burst
tests. At speed=1, however, both interfaces completed the 10-second streams
without loss. COM7's speed=0 burst lost packets despite succeeding at paced
settings; therefore the unpaced native USB result cannot be treated as its
maximum reliable operating point.

The speed sweep used one two-second run per setting. Its fastest complete
values are the highest tested settings with no recorded loss, not guarantees
for longer recordings. Keep `speed=1` for the measured real-time operating
case unless a longer stress test establishes a higher safe setting.

### Feature return bandwidth and supporting data

The framed feature total uses 21 + 4D bytes per feature frame: 13 bytes of
outer header and CRC, 8 bytes of `first_sample` and `compute_us`, and D float32
values. The summary packet is excluded. The 10-second defaults therefore
returned 499 x 181 = 90,319 bytes. The MFCC configuration returned
998 x 73 = 72,854 bytes. These counts match the per-frame protocol layout;
they are not a separate physical USB/UART byte-counter measurement.

`[tests/test_plot.py](../../tests/test_plot.py)` regenerates this Matplotlib
figure and the CSV comparison plots together with the Mission 1 and Mission 2
figures. The measurement runner is [test_measure.py](../../tests/test_measure.py).
Every Mission 3 CSV is used by at least one generated plot:

| CSV evidence | Generated comparison |
|---|---|
| [baseline_compute_probe.csv](data/baseline_compute_probe.csv), [baseline_feature_stream.csv](data/baseline_feature_stream.csv) | [optimization_before_after.png](plots/optimization_before_after.png) |
| [board_feature_stream.csv](data/board_feature_stream.csv) | [optimization_before_after.png](plots/optimization_before_after.png), [port_setting_comparison.png](plots/port_setting_comparison.png), [numpy_validation_error.png](plots/numpy_validation_error.png) |
| [feature_validation.csv](data/feature_validation.csv) | [numpy_validation_error.png](plots/numpy_validation_error.png) |
| [speed_sweep.csv](data/speed_sweep.csv) | [speed_delivery.png](plots/speed_delivery.png), [speed_latency.png](plots/speed_latency.png) |

Supporting evidence is retained in:

- [feature_validation.csv](data/feature_validation.csv): C++ host versus NumPy error by signal and configuration.
- [board_feature_stream.csv](data/board_feature_stream.csv): repeated default and MFCC board runs, compute, lag, packet integrity, and same-sample error.
- [speed_sweep.csv](data/speed_sweep.csv): feature-on/off speed probes with board counters and elapsed time.
- [baseline_compute_probe.csv](data/baseline_compute_probe.csv) and [baseline_feature_stream.csv](data/baseline_feature_stream.csv): direct-DFT timing before optimization.

## 6. Analysis

### Prediction -> measurement -> gap

| Check | Numerical prediction | Measurement | Gap and explanation |
|---|---|---|---|
| Default feature count | 499 complete frames in 10 s | 499 / 499 on both ports in each of two runs | 0 frames; whole-frame accounting matches. |
| Alternate feature count | 998 complete frames in 10 s | 998 / 998 on both ports in each of two runs | 0 frames; whole-frame accounting matches. |
| Isolated 512-point FFT | 0.30 ms estimate, 0.20-0.40 ms range | Full default compute averaged 1.623 ms on COM7 | Apparent difference is +1.323 ms, but this is not a like-for-like comparison: `compute_us` includes window, FFT, power, mel, log, and DCT work. No isolated board-only FFT timer was added. |
| Full compute before and after | The optimized implementation should fit inside each hop | 1,863,786 μs/frame before versus 1,622.7 μs/frame after; 499/499 returned at speed=1 | 99.913% reduction (about 1,149x). The direct DFT's 92/99 loss in the short probe and 483/499 loss in the 10-second run were eliminated. |
| Default steady framed return | 9,050 B/s | 90,319 B over 10 s, or 9,031.9 B/s | 18.1 B/s below steady state because 499 complete frames fit in the finite 10-second signal rather than 500. |
| MFCC steady framed return | 7,300 B/s | 72,854 B over 10 s, or 7,285.4 B/s | 14.6 B/s below steady state because 998 complete frames fit rather than 1,000. |
| Highest complete tested USB setting | Increase speed until loss appears | COM7 off: 10 complete, 11 loses packets; on: 7 complete, 8 loses features | The boundary lies between the tested values. At speed=7 with features on, completion does not mean timely delivery: max lag was 187.3 ms. |
| UART burst ceiling | 92,160 B/s ideal payload ceiling at 921,600 baud | COM6 received 64,000 B in 703 ms, about 91,000 B/s, with no loss | About 1.2% below the ideal ceiling; protocol framing and board/host timing account for the difference. |

The LLM estimate is not described as a failed prediction because it is for the
FFT kernel alone. The full feature-frame timing includes additional operations.
The measured before/after comparison uses the same firmware timing boundary
and therefore provides the direct optimization result.

## 7. What we learnt

- Replacing the direct DFT with a radix-2 FFT and cached twiddles reduced full-frame compute time by about 1,149x in the COM7 comparison and restored loss-free 10-second realtime streaming.
- The NumPy reference and optimized C++ outputs stayed within 0.05 on both test configurations; board results on the same quantized samples differed by at most 0.000108.
- At `speed=1`, both COM6 and COM7 returned every expected frame with no sequence gaps or CRC errors.
- Native USB tolerated higher paced input speeds than UART, but feature-enabled operation became late at speed 5 and lost frames at speed 8. The UART saturated around its 921,600-baud limit.
- Thirteen MFCCs reduced the framed return bytes per second from about 9.03 kB/s to 7.29 kB/s even though the shorter hop doubled the frame count.
- A complete delivery at a high speed can still be late. Keep the measured lag alongside packet and feature counts when deciding whether a setting is realtime.

## 8. LLM log

The README-required 512-point FFT estimate and its measurement scope are
recorded in [the LLM log](../llm_log.md). The estimate refers to an isolated
FFT kernel; the board's `compute_us` is the full feature calculation.

