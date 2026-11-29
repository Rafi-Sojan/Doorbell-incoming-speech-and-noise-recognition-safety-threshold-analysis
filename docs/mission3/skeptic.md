# Mission 3 — Skeptic's Plot Report

Module 2: The Doorbell's Ears  
Role: Skeptic — Ram Charan

## 1. Aim

Examine the Mission 3 plots for scope mismatches, sample-size limits, timing interpretation, and distinctions between numerical correctness, throughput, completeness, and deadlines.

## 2. Scope of the evidence

The comparison inputs and board conditions are defined in [mission3_report.md](mission3_report.md). COM6 is the CH343 USB-UART path; COM7 is native USB CDC. Two 10-second trials support the paced stream comparison, but each plotted speed point is a separate two-second probe. The “FFT estimate” is an LLM estimate for an isolated kernel, while `compute_us` times the complete feature calculation.

## 3. Plot-by-plot skeptical review

### 3.1 Log-mel examples by class

[View `log_mel_by_class.png`](plots/log_mel_by_class.png)

Each class is represented by one selected clip. Any visible difference could therefore come from that recording's speaker, loudness, timing, or background conditions rather than a repeatable property of the label. The heat map documents the output of the feature pipeline for these six examples, but it does not establish the quality of the labels or demonstrate classifier separation.

A stronger class-level interpretation would compare all 24 clips per class and retain clips as the independent observations. Treating overlapping frames as independent would make the sample appear larger than the number of distinct recordings and would understate uncertainty. The figure is appropriate as an illustration of feature behavior, not as a statistical class comparison.

### 3.2 Numerical agreement with NumPy

[View `numpy_validation_error.png`](plots/numpy_validation_error.png)

The errors below 0.05 provide useful evidence for the vectors and configurations that were tested. In the board comparison, NumPy receives the same reconstructed int16 samples as the firmware, which isolates implementation agreement more cleanly than a comparison against the original floating-point audio.

The vectors do not cover every numerical edge case: extreme amplitudes, energies near the log floor, alternate sample rates, or malformed lengths could behave differently. Host-harness errors and board residuals also answer different questions and should not be combined with quantization or domain-shift error. If the implementation is intended for a broader input range, the validation set should be extended around those boundaries.

### 3.3 Direct DFT versus radix-2 FFT

[View `optimization_before_after.png`](plots/optimization_before_after.png)

The measured change is large, and the optimized run's complete feature delivery is consistent with the much shorter compute time. Still, the direct DFT baseline has only seven timed returned frames in its two-second probe. Startup, buffering, or scheduler state could influence that small sample, and the compute-time comparison and 10-second delivery comparison come from separate captures.

The figure supports a strong before-and-after association with the firmware optimization. It does not isolate twiddle caching from every other difference between builds or estimate timing variability. A controlled benchmark would repeat both builds under the same conditions, randomize run order, and compare per-frame timing distributions.

### 3.4 Port and feature-setting comparison

[View `port_setting_comparison.png`](plots/port_setting_comparison.png)

The similar compute times are consistent with the same board doing the feature work, but only two runs per port are shown. The lower COM7 lag in these observations could reflect transport buffering, host scheduling, or run-to-run variation; the plot does not isolate which factor accounts for it. It is not sufficient evidence for a general latency advantage.

The return-volume panel is explicitly a protocol-based estimate, not a physical line counter. The figure's displayed heading `Mean lag_s` also conflicts with its millisecond axis and value labels; the report table's conversion is consistent, but the unit should be corrected or clearly stated whenever the chart is reused. Read the compute, lag, and return panels as separate measurements with different evidential status.

### 3.5 Delivery across requested speed

[View `speed_delivery.png`](plots/speed_delivery.png)

The sharp delivery transitions are visible at the integer settings that were tested, but each speed has a single short probe and no uncertainty interval. The COM7 points therefore identify an observed change in this run, not a guaranteed threshold for longer transfers, a different host load, or altered packet sizes.

Likewise, COM6's complete delivery means that no loss was observed at the tested points, including the unpaced case. It does not imply that arbitrarily higher rates or different workloads will also be loss-free. Paced and unpaced runs exercise different scheduling behavior, so they should not be treated as equivalent points on one continuous capacity curve.

### 3.6 Feature lag across speed

[View `speed_latency.png`](plots/speed_latency.png)

The logarithmic vertical scale emphasizes orders of magnitude, so equal visual distances do not represent equal millisecond changes. The 20 ms hop line is a useful timing reference, but it is not automatically the application's end-to-end deadline. Maximum lag from a two-second capture can also be dominated by a small number of delayed frames.

Speed 7 illustrates the central caveat: 99 of 99 features arrive, yet the maximum lag reaches about 187.3 ms. The raw `speed_sweep.csv` value is 187.2838 ms; this supports 187.3 ms and resolves the earlier 187.1 ms table discrepancy. Speed 0 has no lag estimate and must not be read as zero lag. A deployment boundary would require longer steady-state measurements and a distribution of delays, not only a maximum from one short probe.

## 4. Prediction → measurement → gap

| Claim | Prediction or claim | Evidence | Skeptical assessment of the gap |
|---|---|---|---|
| FFT estimate | 0.30 ms for isolated 512-point FFT | Full `compute_us` about 1.623 ms | Scope mismatch explains the difference; no isolated FFT-only board measurement validates the original estimate. |
| C++ output correctness | Error below 0.05 dB | Max 0.017701 host and 0.0001075 board | Passes on selected test vectors; not an exhaustive correctness proof. |
| Optimization solved backlog | Faster compute and complete stream expected | 1,149× timing ratio; 499/499 after versus 16/499 in separate DFT run | Strong before/after result, but few baseline samples and non-paired runs leave benchmarking confounds. |
| COM7 feature-on boundary | Measure highest complete speed | 7× completes, 8× loses | Boundary is only between tested speeds, on one host and two-second clips. |
| Real-time behavior | Per-frame compute below hop suggests keeping up | Compute about 1.6 ms, but COM7 speed 7 max lag about 187 ms | Compute budget alone omits transport, queueing, scheduling, and bursts. Completion does not imply timely output. |

## 5. Skeptic's finding

The numerical validation and observed optimization are compelling for the exact tested pipeline, while the latency and speed results are more conditional. Most importantly, frame computation time, frame-arrival lag, packet completeness, and real-time success are separate quantities. The figures do not justify collapsing them into one “board is fast” statement.

## 6. Unresolved checks

Repeat the optimization with controlled, repeated captures and a larger baseline sample. Extend the numerical vectors around amplitude and numerical-floor boundaries. Collect longer speed and lag traces with host load recorded, and report distributions plus packet/CRC counters. Those additions would sharpen the limits without altering the existing measurements.
