# Mission 3 — Measurer's Plot Report

Module 2: The Doorbell's Ears  
Role: Measurer — John Niranjan

## 1. Aim

Interpret every Mission 3 figure against the feature recipe and the recorded board runs: inspect example features, compare C++ with NumPy, quantify the DFT-to-FFT change, and report port, speed, delivery, and lag behavior.

## 2. Method and measurement basis

The default feature configuration is 16 kHz, 30 ms window, 20 ms hop, 512-point FFT, and 40 log-mel outputs. The alternate configuration is 25 ms / 10 ms with 13 MFCCs. COM6 is CH343 USB-UART at 921,600 baud; COM7 is native USB CDC. Two 10-second trials were recorded for each port/configuration. The high-speed sweep uses separate two-second probes. Framed return rates are calculated from protocol bytes and exclude the summary packet.

## 3. Plot-by-plot observations and interpretation

### 3.1 Log-mel examples by class

[View `log_mel_by_class.png`](plots/log_mel_by_class.png)

The six panels show one filtered, 16 kHz, one-second example for each label: `on`, `off`, `stop`, `go`, `_unknown`, and `_silence`. Time runs horizontally, mel-band index vertically, and color represents log-mel power in dB. This makes it possible to see how energy moves across frequency bands during each clip rather than reducing the clip to a single average.

The speech examples contain changing regions of energy, while the selected `_silence` clip is comparatively low and uniform. The `_unknown` example contains several distinct bursts. These are useful illustrations of what the feature pipeline returns, but one selected recording per class cannot show how much clips vary or prove that the classes are separable in a classifier.

### 3.2 Numerical agreement with NumPy

[View `numpy_validation_error.png`](plots/numpy_validation_error.png)

The comparison separates two implementations and two questions. The host C++ harness differs from NumPy by at most 0.017701 for 40 log-mel outputs and 0.015655 for 13 MFCC outputs; both are below the stated 0.05 dB tolerance. The 1 kHz tone produces the largest host-harness error. Board results are closer still when the board and NumPy process the same int16 bytes: the maxima are about 0.0001011 for log-mel and 0.0001075 for MFCC, with the same values across the two ports.

The logarithmic scale lets the small board residual remain visible beside the larger host-harness errors. The measured values support numerical agreement for these input vectors and settings. They do not establish behavior for every signal amplitude, frame length, or malformed input, so the tolerance result should be read as a validation of the tested cases rather than a universal proof.

### 3.3 Direct DFT versus radix-2 FFT

[View `optimization_before_after.png`](plots/optimization_before_after.png)

The direct DFT baseline averaged 1,863,786 μs per returned frame. After the radix-2 FFT optimization, the complete feature computation averaged about 1,623 μs. On the plot's mean-time comparison, that is roughly a 1,149-fold reduction. The separate 10-second stream comparison shows the practical consequence: the DFT baseline returned 16 of 499 expected frames (3.2%), while the optimized runs returned all 499 (100%).

Taken together, the figures show that the optimized pipeline removed the compute backlog observed in the baseline capture. The timing bars measure the whole feature calculation and should not be interpreted as an isolated FFT-kernel benchmark. Also, these are distinct captures rather than randomized paired trials, so the magnitude of the improvement is compelling for this build but not a controlled estimate of run-to-run performance variation.

### 3.4 Port and feature-setting comparison

[View `port_setting_comparison.png`](plots/port_setting_comparison.png)

The comparison brings together compute time, arrival lag, and estimated framed return volume for COM7 (native USB CDC) and COM6 (CH343 USB-UART). Mean compute times are close: 1,622.7 versus 1,627.8 μs for log-mel, and 1,648.6 versus 1,650.6 μs for MFCC, with COM7 listed first. Mean lag is lower on COM7 in these runs: 15.7 versus 21.6 ms for log-mel and 16.8 versus 21.2 ms for MFCC. Estimated return volumes are 9,032 B/s and 7,285 B/s, respectively, excluding the summary packet.

The close compute values are consistent with feature computation being performed by the same board, while the lag values include transport and scheduling effects. The two runs per port are not enough to establish a stable interface advantage, and the return-volume values are derived from protocol structure rather than a separate physical byte counter. The plot is best read as a comparison of these recorded conditions, not as a general ranking of COM6 and COM7.

### 3.5 Delivery across requested speed

[View `speed_delivery.png`](plots/speed_delivery.png)

Each point summarizes a two-second probe, with delivery shown against the requested speed setting. On COM7 with features disabled, delivery remains at 100% through speed 10, then drops to 88% at speed 11 and 65% when unpaced. With features enabled, it remains complete through speed 7, falls to 85% at speed 8, and returns 58 of 99 features (58.6%) when unpaced. COM6 shows full delivery at every tested point, including the unpaced run.

The feature-on COM7 stream reaches its observed loss boundary at a lower requested speed than the feature-off stream, which is consistent with the added work and return traffic. However, these short probes provide one observation per point and cannot define a guaranteed operating limit. The plot establishes what happened under these test settings; longer repeated runs would be needed to claim sustained reliability.

### 3.6 Feature lag across speed

[View `speed_latency.png`](plots/speed_latency.png)

The figure shows mean and maximum feature-arrival lag on a logarithmic vertical axis, with a reference line for the default 20 ms hop. On COM7, the maximum is 12.9 ms at speed 4, below one hop. It rises to about 80.3 ms at speed 5 and about 187.3 ms at speed 7. At speed 7, all expected features still arrive, so the plot demonstrates that complete delivery can coexist with substantial delay.

COM6 lag also rises as feature-on pacing increases, while its input rate is constrained by the UART link. Speed 0 has no lag estimate in the source data and is therefore absent rather than representing zero delay. Because the vertical axis is logarithmic and each point comes from a short probe, compare the labeled values and the hop reference rather than visual distance alone. The principal result is the distinction between receiving every frame and receiving each frame on time.

## 4. Prediction → measurement → gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| 512-point FFT estimate | 0.30 ms, 0.20–0.40 ms range for isolated FFT kernel | Full feature compute averages about 1.623 ms | Not directly comparable: full compute includes windowing, power, mel filtering, logarithm, and frame handling. No isolated board FFT timer was recorded. |
| Numerical tolerance | Every output within 0.05 of NumPy on same quantized input | Host max 0.017701 / 0.015655; board max 0.0001011 / 0.0001075 | Both stay within tolerance; largest host gap is on the 1 kHz tone. |
| Default and alternate frame counts | 499 / 998 frames in 10 s | All expected frames returned in two runs on both ports | Exact counts; finite stream length accounts for rates slightly below infinite steady-state estimates. |
| DFT-to-FFT performance | Optimized compute should fit within the hop interval | 1,863,786 μs to 1,622.7 μs; 16/499 to 499/499 frames | About 1,149× faster mean and restored delivery in measured capture; separate runs leave run-to-run benchmarking uncertainty. |
| COM7 speed boundary | Find fastest complete feature-on and feature-off setting | Off 10× complete / 11× loss; on 7× complete / 8× loss | Bound lies between tested settings; at 7×, complete output is still late (187.3 ms worst observed). |
| Framed return rate | 9,050 B/s log-mel; 7,300 B/s MFCC steady rate | 9,031.9 and 7,285.4 B/s over finite 10 s | Lower by 18.1 and 14.6 B/s because 499 and 998 complete frames fit the finite clip. |

## 5. Measurer's finding

The FFT optimization sharply reduced measured compute time and restored complete 10-second feature delivery. The board implementation matches the same-quantized NumPy reference by a wide margin under the 0.05 tolerance. Port and speed plots show that complete output is not equivalent to real-time output: lag grows sharply on COM7 before frames begin to disappear.

## 6. Measurement limitations

Example spectrograms contain one clip per class. Validation uses silence, impulse, 1 kHz tone, and deterministic broadband samples. Optimization compares different runs. Port results have two trials per condition; speed probes have one two-second run per speed. Return B/s is calculated from frame structure, not measured by an independent physical byte counter. See [mission3_report.md](mission3_report.md) and the [Mission 3 data](data/).
