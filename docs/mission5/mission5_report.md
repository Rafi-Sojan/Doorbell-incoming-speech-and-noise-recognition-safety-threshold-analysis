# Mission 5 - Laptop vs Board

Module 2: The Doorbell's Ears

**Plot analyses:** [Measurer report](measurer.md) · [Skeptic report](skeptic.md)

## 1. Aim

Compare laptop and ESP32-S3 log-mel features across the original float32 signal,
quantized board inputs, and alternative sampling settings. Measure the resulting
domain shift with per-class and per-band statistics, then evaluate a
nearest-centroid classifier on held-out clips.

## 2. Background

Mission 4 stored one board feature vector for each of the 7,056 clip frames at
16 kHz, filtered, int16, and scale 1.0. Mission 5 uses that complete set as the
baseline board capture. Additional board measurements use the same team 24
clips and the Mission 3 40-band log-mel pipeline. COM6 is the CH343 USB-to-UART
bridge; its interface name and capture details are retained in the CSV data.

The alternate input settings are int8 at scale 1.0, int8 at scale 0.5, and
unfiltered 8 kHz int16. For the latter, the laptop reference is generated from
the filtered 8 kHz clips as specified in the README. Every clip is streamed
separately so frame indices remain local to the clip.

## 3. Prediction

Each one-second clip should yield 49 complete frames at both 16 kHz
(480-sample window, 320-sample hop) and 8 kHz (240-sample window, 160-sample
hop). Across 144 clips, the expected total is 7,056 frames, or 1,176 frames
per class. Mean absolute difference should be nonnegative; the worst absolute
difference is at least as large as the mean absolute difference. When NumPy
uses the same decoded quantized samples as the board, the residual should stay
near the 0.05 dB Mission 3 firmware validation tolerance.

The classifier uses the per-clip mean and population standard deviation of
each mel band. It trains on 16 of 24 clips per class and tests on the remaining
8, keeping all frames from a clip on the same side of the split. Standardizing
dimensions uses training clips only.

## 4. Method

`[test_measure_settings.py](../../tests/test_measure_settings.py)` records three
alternate board settings at `speed=1` on COM6, the CH343 USB-to-UART bridge at
921,600 baud. It writes returned features to `data/board_features.csv` and
packet, sample, feature, CRC, and end-reason checks to
`data/capture_audit.csv`. The default 16 kHz int16 baseline is reused from the
loss-free Mission 4 dataset captured on COM7, native USB CDC.

`[test_compare_features.py](../../tests/test_compare_features.py)` aligns board
frames by `first_sample`, computes laptop and same-quantized-sample NumPy
references, writes per-class/per-band difference statistics, generates PNG
relationship plots, trains the nearest-centroid model, and writes its
checkpoint and metrics to the root `artifacts` folder. The `--plots-only`
option reproduces all figures from the saved CSV and JSON data without another
board capture. The PyTorch checkpoint dependency is included in the root
`requirements.txt`.

Reproduce the captures and analysis with:

```text
python -m pip install -r requirements.txt
python tests/test_measure_settings.py --port COM6 --baud 921600
python tests/test_compare_features.py --port COM6
```

After data has been captured, rebuild the full plot set from the saved CSV and
JSON files without reconnecting to the board:

```text
python tests/test_compare_features.py --plots-only
```

### Mission 5 role actions

| Role | Work carried out |
|---|---|
| Builder | Implemented alternate-setting capture, frame alignment, difference summaries, visualizations, and classifier serialization. |
| Measurer | Recorded the board's returned features and transport counters for each setting. |
| Skeptic | Compared board output against both original-float laptop features and NumPy features computed from the same decoded quantized samples; kept clip IDs disjoint between training and test. |
| Scribe | Recorded numerical predictions, measured gaps, plots, CSV evidence, and the recommended setting. |

## 5. Observations

The Mission 4 baseline contains 7,056 clean feature rows. The three alternate
settings returned 21,168 rows total; all 432 clip-setting audit rows were
loss-free, with 49 frames for every one-second clip.

| Board setting | Port and interface | Format and sampling | Frames received | Loss-free clips | Raw input payload |
|---|---|---|---:|---:|---:|
| 16 kHz filtered baseline | COM7 - ESP32-S3 native USB CDC | int16, S=1.0 | 7,056/7,056 | 144/144 after the Mission 4 retry | 32,000 B/s |
| 16 kHz filtered | COM6 - CH343 USB-to-UART bridge | int8, S=1.0 | 7,056/7,056 | 144/144 | 16,000 B/s |
| 16 kHz filtered | COM6 - CH343 USB-to-UART bridge | int8, S=0.5 | 7,056/7,056 | 144/144 | 16,000 B/s |
| 8 kHz unfiltered | COM6 - CH343 USB-to-UART bridge | int16, S=1.0 | 7,056/7,056 | 144/144 | 16,000 B/s |

The detailed difference CSV has mean signed, mean absolute, and worst absolute
difference for each setting, comparison type, class, and mel band. The
comparisons separate board-versus-laptop domain shift, board-versus-NumPy
implementation residual, and quantization/sampling effects.

| Setting | Board vs laptop mean absolute | Board vs laptop worst absolute | Board vs same-quantized NumPy worst absolute |
|---|---:|---:|---:|
| 16 kHz filtered int16 baseline | 0.005956 dB | 0.156440 dB | 0.000235 dB |
| 16 kHz filtered int8, S=1.0 | 1.754031 dB | 18.719360 dB | 0.000161 dB |
| 16 kHz filtered int8, S=0.5 | 0.879316 dB | 24.735463 dB | 0.000155 dB |
| 8 kHz unfiltered int16 | 8.019621 dB | 53.561256 dB | 0.000136 dB |

![Per-class and per-band signed feature difference for filtered int16 at 16 kHz.](plots/feature_difference_int16_s1_16k_filtered.png)

![Per-class and per-band signed feature difference for filtered int8 at S=1.](plots/feature_difference_int8_s1_16k_filtered.png)

![Per-class and per-band signed feature difference for filtered int8 at S=0.5.](plots/feature_difference_int8_s0p5_16k_filtered.png)

![Per-class and per-band signed feature difference for unfiltered int16 at 8 kHz.](plots/feature_difference_int16_s1_8k_unfiltered.png)

The same-quantized NumPy comparison is within 0.00024 dB worst-case for all
settings, substantially below Mission 3's 0.05 dB tolerance. The larger gaps
therefore come from the input representation or filtering/sampling condition,
not a firmware feature-math mismatch.

| Setting | Quantized input SQNR | Clipped input samples | Clip percentage |
|---|---:|---:|---:|
| 16 kHz filtered int16, S=1.0 | 76.8847 dB | 0 | 0.0000% |
| 16 kHz filtered int8, S=1.0 | 28.6606 dB | 0 | 0.0000% |
| 16 kHz filtered int8, S=0.5 | 28.1952 dB | 2,203 | 0.0956% |
| 8 kHz unfiltered int16, S=1.0 | 77.5391 dB | 0 | 0.0000% |

The 8 kHz board input uses unfiltered decimation, while its laptop reference is
the filtered 8 kHz clip as required by the README. The regulator whine above
the 8 kHz Nyquist frequency aliases into the speech band. The 8 kHz comparison
therefore shows a large sampling/filtering mismatch despite the board's close
agreement with NumPy on its own decoded samples.

### Held-out nearest-centroid results

The classifier uses an 80-dimensional vector (mean and population standard
deviation of 40 mel bands per clip). A deterministic stratified split assigns
16 clips per class to training and 8 clips per class to testing. The scaler and
class centroids are fitted on the 96 original-float laptop training clips only.
The same 48 held-out clip IDs are evaluated under every laptop and board
setting.

| Setting | Laptop accuracy | Board accuracy | Correct board clips |
|---|---:|---:|---:|
| 16 kHz filtered int16 baseline | 75.0% | 75.0% | 36/48 |
| 16 kHz filtered int8, S=1.0 | 75.0% | 68.8% | 33/48 |
| 16 kHz filtered int8, S=0.5 | 75.0% | 70.8% | 34/48 |
| 8 kHz unfiltered int16 | 16.7% | 18.8% | 9/48 |

| Board setting | on | off | stop | go | _unknown | _silence |
|---|---:|---:|---:|---:|---:|---:|
| 16 kHz filtered int16 baseline | 87.5% | 62.5% | 87.5% | 62.5% | 50.0% | 100.0% |
| 16 kHz filtered int8, S=1.0 | 37.5% | 62.5% | 100.0% | 25.0% | 87.5% | 100.0% |
| 16 kHz filtered int8, S=0.5 | 50.0% | 62.5% | 75.0% | 62.5% | 75.0% | 100.0% |
| 8 kHz unfiltered int16 | 12.5% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% |

| Setting | Laptop/board predictions agree | Both correct | Laptop only correct | Board only correct | Both wrong |
|---|---:|---:|---:|---:|---:|
| 16 kHz filtered int16 baseline | 48/48 | 36 | 0 | 0 | 12 |
| 16 kHz filtered int8, S=1.0 | 34/48 | 28 | 8 | 5 | 7 |
| 16 kHz filtered int8, S=0.5 | 42/48 | 32 | 4 | 2 | 10 |
| 8 kHz unfiltered int16 | 41/48 | 8 | 0 | 1 | 39 |

The unfiltered 8 kHz predictions agree between laptop and board on 41 clips,
but both are wrong on 39 of those clips. Agreement between sources therefore
does not by itself indicate accurate classification.

![Held-out laptop and board classification accuracy across the four settings.](plots/classifier_accuracy.png)

![Domain, quantization/sampling, and board implementation differences on separate scales.](plots/difference_components.png)

### Additional relationships from the saved data

The board feature profiles separate `_silence` from speech across most middle
mel bands, while the band-edge noise floor remains visible. The unfiltered
8 kHz profile shows a persistent feature increase around bands 14–15 across
classes, consistent with the aliased regulator whine described above. Clip
trajectories show speech-class energy rising and falling during the one-second
window, while silence remains comparatively flat. These are descriptive
patterns in the generated clips; the per-clip plots keep clips as the unit of
variation rather than treating every frame as an independent sample.

The difference plots preserve the signed direction of each gap and separately
show mean and worst absolute error by band and class. This makes the feature
pipeline residual visible alongside quantization and sampling effects instead
of hiding the much smaller firmware residual on the larger domain-shift scale.
The correlation plots use clip-level mean vectors and the full mean-plus-spread
classifier vectors; pooled class differences can contribute to these
correlations, so they are descriptive and do not imply causation.

## 6. Analysis

### Prediction -> measurement -> gap

| Check | Numerical prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| Frames per one-second clip | 49 at 16 kHz and 8 kHz | 49 in each of 432 alternate clip-setting captures | Exact; 30 ms windows and 20 ms hops were scaled to each sampling rate. |
| Frames across 144 clips | 7,056 total; 1,176 per class | 7,056 per setting; all 432 clip-setting audit rows loss-free | Exact; no packets, samples, or features were missing. |
| Board vs same-quantized NumPy | No more than 0.05 dB per output | Worst observed residual: 0.000235 dB | 0.049765 dB below tolerance; the optimized board feature math matches NumPy closely. |
| Laptop vs board, 16 kHz int16 | Near-identical feature values expected after quantization | 0.005956 dB mean absolute; 0.156440 dB worst | The mean gap is small; the worst difference is attributable to int16 quantization, with a 0.000235 dB board implementation residual. |
| Laptop vs board, int8 S=1.0 | Quantization noise may increase low-level feature error | 1.754031 dB mean; 18.719360 dB worst | Input precision is reduced; no samples clipped at S=1.0. |
| Laptop vs board, int8 S=0.5 | Smaller scale can reduce quantization steps but may clip | 0.879316 dB mean; 24.735463 dB worst; 2,203 samples clipped | Mean error improved over S=1.0, while rare clipping increased the worst-case difference. |
| Laptop vs board, unfiltered 8 kHz | High-frequency regulator whine aliases below Nyquist | 8.019621 dB mean; 53.561256 dB worst | Filtering differs by design between board input and laptop reference; the alias creates strong low-band feature shifts. |
| Held-out classifier | 48 test clips, 8 per class | 36/48 baseline; 33/48 int8 S=1; 34/48 int8 S=0.5; 9/48 8 kHz | The higher domain shift tracks lower cross-domain accuracy, especially for unfiltered 8 kHz. |

### Figure index

| Figure | CSV/JSON source | Relationship or comparison shown |
|---|---|---|
| [feature_difference_int16_s1_16k_filtered.png](plots/feature_difference_int16_s1_16k_filtered.png) | `data/feature_difference_summary.csv` | Signed board-minus-laptop difference by class and mel band for the baseline; title names COM7 and native USB CDC. |
| [feature_difference_int8_s1_16k_filtered.png](plots/feature_difference_int8_s1_16k_filtered.png) | `data/feature_difference_summary.csv` | Signed board-minus-laptop difference by class and mel band for int8 S=1; title names COM6 and the CH343 bridge. |
| [feature_difference_int8_s0p5_16k_filtered.png](plots/feature_difference_int8_s0p5_16k_filtered.png) | `data/feature_difference_summary.csv` | Signed board-minus-laptop difference by class and mel band for int8 S=0.5. |
| [feature_difference_int16_s1_8k_unfiltered.png](plots/feature_difference_int16_s1_8k_unfiltered.png) | `data/feature_difference_summary.csv` | Signed board-minus-laptop difference by class and mel band for unfiltered 8 kHz int16. |
| [classifier_accuracy.png](plots/classifier_accuracy.png) | `data/classifier_predictions.csv`, `artifacts/metrics.json` | Laptop and board held-out accuracy for each of the four settings. |
| [difference_components.png](plots/difference_components.png) | `data/feature_difference_summary.csv`, `artifacts/metrics.json` | Aggregate domain shift, quantization/sampling effect, and board-versus-NumPy residual. |
| [board_feature_profiles.png](plots/board_feature_profiles.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Mean board log-mel profile by audio class, band, and setting. |
| [per_clip_feature_distribution.png](plots/per_clip_feature_distribution.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Distribution across clips of the mean over 40 mel bands, grouped by class and setting. |
| [feature_trajectory_by_class.png](plots/feature_trajectory_by_class.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Mean log-mel level through the one-second clip by class and setting; shading is ±1 standard error across clips. |
| [within_clip_feature_variability.png](plots/within_clip_feature_variability.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Frame-to-frame standard deviation by class and mel band, averaged over clips and compared across settings. |
| [feature_band_correlations.png](plots/feature_band_correlations.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Pearson correlation between mel-band clip means for each setting, using 144 clip-level observations. |
| [classifier_feature_correlations.png](plots/classifier_feature_correlations.png) | `data/board_features.csv`, Mission 4 baseline feature CSV | Correlation among all 80 board classifier inputs: per-clip means and frame-to-frame standard deviations for the 40 mel bands. |
| [signed_difference_board_vs_same_quantized_numpy.png](plots/signed_difference_board_vs_same_quantized_numpy.png) | `data/feature_difference_summary.csv` | Signed firmware residual by class and mel band for all four settings. |
| [signed_difference_same_quantized_numpy_vs_laptop.png](plots/signed_difference_same_quantized_numpy_vs_laptop.png) | `data/feature_difference_summary.csv` | Signed quantization/sampling input effect by class and mel band for all four settings. |
| [feature_error_by_band.png](plots/feature_error_by_band.png) | `data/feature_difference_summary.csv` | Mean absolute error averaged across classes and worst class error per mel band, for all three comparisons and settings. Log axes keep small firmware residuals visible. |
| [feature_error_by_class.png](plots/feature_error_by_class.png) | `data/feature_difference_summary.csv` | Mean absolute difference across bands for each class, comparison, and setting. |
| [classifier_confusion_matrices.png](plots/classifier_confusion_matrices.png) | `data/classifier_predictions.csv`, `artifacts/metrics.json` | True-versus-predicted class counts for laptop and board features under every setting. |
| [classifier_per_class_accuracy.png](plots/classifier_per_class_accuracy.png) | `data/classifier_predictions.csv` | Held-out per-class accuracy comparing laptop and board feature sources. |
| [laptop_board_prediction_agreement.png](plots/laptop_board_prediction_agreement.png) | `data/classifier_predictions.csv` | Cross-tab of laptop predictions against board predictions on the same held-out clips; diagonal fraction is agreement. |
| [paired_classification_outcomes.png](plots/paired_classification_outcomes.png) | `data/classifier_predictions.csv` | Counts clips where both sources are correct, only laptop is correct, only board is correct, or both are wrong. |
| [capture_integrity.png](plots/capture_integrity.png) | `data/capture_audit.csv` | Loss-free and failed attempts plus missing packet/feature, sequence-gap, CRC, and feature-loss counters by alternate setting. |
| [input_quality_tradeoffs.png](plots/input_quality_tradeoffs.png) | `data/input_quality.csv` | Raw payload rate, input SQNR, and clipped-sample percentage/count by setting. |
| [board_accuracy_vs_payload.png](plots/board_accuracy_vs_payload.png) | `data/input_quality.csv`, `data/classifier_predictions.csv`, `artifacts/metrics.json` | Board held-out accuracy against raw input bytes per second. Points with equal payload remain separate setting measurements. |

The mel-band correlation matrices are descriptive: they pool the 24 clips per
class, so class differences contribute to the correlations. They do not show
causation. Accuracy plots use the same 48 held-out clip IDs for all settings;
each class contributes eight clips. The capture audit plot covers the 432
Mission 5 alternate-setting attempts; the baseline audit remains in the
Mission 4 data. All figures are PNGs generated by Matplotlib.

## 7. What we learnt

- At 16 kHz, the board's implementation agrees with NumPy within 0.00024 dB
  worst-case for all formats; representation and sampling explain the measured
  laptop-to-board differences.
- Int8 at S=0.5 had a smaller mean feature difference than S=1.0 and one more
  correct held-out clip, but clipped 0.0956% of samples and had a larger worst
  feature difference. This is a trade-off, not an across-the-board improvement.
- Unfiltered 8 kHz int16 had a 53.56 dB worst feature difference and only 9/48
  board test clips classified correctly. The unfiltered regulator whine folds
  into lower-frequency mel bands.
- The saved classifier uses 96 training clips and 48 held-out clips from this
  small synthetic dataset. Its accuracy is a comparison result, not evidence
  of deployment or safety-critical performance.

## 8. Decision

Ship the 16 kHz filtered int16 setting for this project. It had the highest
held-out board accuracy (36/48), matched the laptop baseline's 75.0%, had no
clipped samples, and kept mean feature difference to 0.005956 dB. Int8 at S=0.5
uses half the payload bytes and improved on int8 S=1.0, but still lost two
held-out clips relative to int16 and clipped 2,203 input samples. The unfiltered
8 kHz setting also halves payload rate, but its aliasing and 18.8% accuracy
make it unsuitable for the current classifier. The 48-clip test split is small
and synthetic, so these results support the coursework choice only.
