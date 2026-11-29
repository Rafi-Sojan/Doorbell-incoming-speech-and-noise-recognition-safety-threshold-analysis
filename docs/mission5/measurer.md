# Mission 5 — Measurer's Plot Report

Module 2: The Doorbell's Ears  
Role: Measurer — John Niranjan

## 1. Aim

Interpret every Mission 5 plot comparing laptop and ESP32-S3 features, quantized and sampled inputs, and held-out classifier outcomes. The central measurement question is whether a laptop-to-board difference comes from feature implementation or from changing the samples supplied to that implementation.

## 2. Method and measurement basis

The comparison uses 144 one-second clips in six classes. The held-out classifier split is fixed at 16 training and 8 test clips per class; all 48 test clip IDs are reused across settings. The baseline is 16 kHz filtered int16 on COM7 (native USB CDC); alternate settings are 16 kHz filtered int8 S=1.0, 16 kHz filtered int8 S=0.5, and 8 kHz unfiltered int16, recorded on COM6 (CH343 USB-UART). Same-quantized NumPy uses the board's decoded quantized samples. Feature-error residuals are separated from the laptop-versus-input-condition difference.

## 3. Plot-by-plot observations and interpretation

### 3.1 Baseline signed board-minus-laptop heat map

[View `feature_difference_int16_s1_16k_filtered.png`](plots/feature_difference_int16_s1_16k_filtered.png)

The heat map is centered very close to zero across all six classes and 40 bands; the color scale spans only about ±0.001 dB. At this scale, the plotted cells show little consistent positive or negative shift. The clip-level mean absolute difference is 0.005956 dB, so the filtered int16 board features closely track the original-float laptop features on average.

The signed map and the absolute-error summary answer different questions. Positive and negative differences can offset one another in a signed average, so a near-zero center does not mean every frame is identical. The largest absolute difference is 0.156440 dB; it remains important to report that tail value alongside the small average.

### 3.2 Int8 S=1 signed board-minus-laptop heat map

[View `feature_difference_int8_s1_16k_filtered.png`](plots/feature_difference_int8_s1_16k_filtered.png)

Most cells are positive, meaning that board values are numerically higher (less negative in dB) than the laptop reference under the plot's board-minus-laptop convention. The average absolute difference is 1.754031 dB and the worst value is 18.719360 dB. The broad directional shift indicates a systematic change across much of the feature map rather than a handful of isolated bands.

The board agrees with NumPy to within 0.000161 dB worst-case when both process the same quantized samples. That contrast points to the int8 input representation as the leading source of the laptop-to-board difference in this test, rather than a mismatch in the firmware's feature calculation. Low-energy bands can show larger relative changes when quantization noise is added.

### 3.3 Int8 S=0.5 signed board-minus-laptop heat map

[View `feature_difference_int8_s0p5_16k_filtered.png`](plots/feature_difference_int8_s0p5_16k_filtered.png)

The signed shifts remain predominantly positive, but their average magnitude is smaller than at S=1.0. Mean absolute difference falls to 0.879316 dB, while the maximum increases to 24.735463 dB. In other words, the typical difference improves, but the most extreme measured case becomes larger.

This average-versus-maximum trade-off is consistent with finer quantization helping much of the input while rare samples exceed the narrower range. The data records 2,203 clipped samples, or 0.0956%. The heat map averages by class and band, so it does not identify which individual clip or frame produced the maximum; that requires the detailed error table.

### 3.4 Unfiltered 8 kHz signed board-minus-laptop heat map

[View `feature_difference_int16_s1_8k_unfiltered.png`](plots/feature_difference_int16_s1_8k_unfiltered.png)

This map is strongly positive across classes, with a pronounced rise around mel bands 14–15, especially for `_silence`. Mean absolute difference is 8.019621 dB and the worst difference is 53.561256 dB. The affected bands locate where the unfiltered 8 kHz condition diverges most clearly from the filtered 16 kHz baseline.

The localized pattern is consistent with the high-frequency whine folding into the sampled spectrum when the antialias filter is omitted. The board-versus-NumPy residual on identical samples is only 0.000136 dB, so the large shift is associated with the changed input and sampling condition rather than the firmware math. This map supports that interpretation but does not by itself isolate filtering from the other setting changes.

### 3.5 Held-out classifier accuracy

[View `classifier_accuracy.png`](plots/classifier_accuracy.png)

Laptop accuracy is 75.0% for all four feature conditions. Board accuracy is 75.0% for the int16 baseline, 68.8% for int8 S=1.0, 70.8% for int8 S=0.5, and 18.8% for unfiltered 8 kHz. Each score is calculated from the same 48 held-out clips, making the comparison paired across settings.

The two int8 board conditions retain much of the baseline score on this split, while unfiltered 8 kHz produces a severe decline. The latter is consistent with the feature shifts visible in its error plots, but the chart evaluates one fixed nearest-centroid classifier trained on laptop baseline features. It should not be read as a general speech-recognition benchmark or as an estimate of field performance.

### 3.6 Aggregate difference components

[View `difference_components.png`](plots/difference_components.png)

The first panel compares board output with original-float laptop features. The second compares NumPy features computed from the same quantized samples with that laptop reference. Their averages are nearly identical in each setting. The third panel isolates the board-minus-same-quantized NumPy maximum error: 0.000235, 0.000161, 0.000155, and 0.000136 dB across the four conditions.

This decomposition indicates that the board implementation contributes very little to the larger laptop-to-board differences for these captured arrays. Most of the gap follows the changed quantization, sampling, or filtering condition. Because the third panel's values are orders of magnitude smaller, it uses a separate scale; compare the labels and units before comparing bar heights across panels.

### 3.7 Board feature profiles by class and setting

[View `board_feature_profiles.png`](plots/board_feature_profiles.png)

The four panels show the mean board log-mel profile for each class across the 40 bands. `_silence` remains lower than speech classes through most middle bands. In the unfiltered 8 kHz panel, energy rises conspicuously around bands 14–15 across several classes. The two 16 kHz int8 settings retain much of the broad spectral shape while shifting some levels.

These profiles help explain the signed difference maps by showing where each class's average feature energy sits. However, a class mean hides the range of individual clips, and the unfiltered comparison changes more than one input condition. The elevated band region is a useful diagnostic location, not a standalone proof of a single cause.

### 3.8 Per-clip feature distributions

[View `per_clip_feature_distribution.png`](plots/per_clip_feature_distribution.png)

Each box summarizes one value per clip: the mean across all 40 mel bands. The distributions are separated by class and setting. `_silence` has the lowest values throughout, while `_unknown` and several spoken classes show higher medians and broader clip-to-clip ranges. Using one summary per clip avoids treating its overlapping frames as independent samples.

This compact view describes overall feature level and variation between recordings. Because it averages across all bands, it can dilute a localized effect such as the 8 kHz alias peak around bands 14–15. Read it alongside band-specific maps and error plots rather than as a complete summary of spectral shape.

### 3.9 Feature trajectory through each clip

[View `feature_trajectory_by_class.png`](plots/feature_trajectory_by_class.png)

The lines show the mean across all 40 mel bands at each time step through a one-second clip. Shading represents ±1 standard error across clips. The spoken classes rise from a quieter start, peak at different portions of the clip, and then move back toward the floor, while `_silence` remains comparatively flat.

The broad trajectories are similar across settings, although the unfiltered 8 kHz condition changes the level and detail. These curves summarize an average temporal shape; they do not mark word boundaries or guarantee that an individual clip follows the mean. The shaded standard error describes variation in the estimated mean, not the full range of clip trajectories.

### 3.10 Within-clip temporal variability

[View `within_clip_feature_variability.png`](plots/within_clip_feature_variability.png)

Color represents the average frame-to-frame standard deviation for each class and mel band. Speech clips vary more over time than `_silence`, especially in lower and middle bands. The unfiltered 8 kHz panel has a changed pattern around the bands affected by the aliased energy.

This view describes temporal activity within a clip, complementing the boxplots that summarize differences between clips. High variability is not automatically useful or harmful to classification. Determining a band's predictive value would require an ablation evaluated on held-out clips.

### 3.11 Correlation among mel-band means

[View `feature_band_correlations.png`](plots/feature_band_correlations.png)

Each matrix shows Pearson correlations across 144 per-clip vectors, with one mean value per mel band for each clip. Nearby bands and broader spectral regions often move together. The overall pattern is similar for the two 16 kHz int8 settings and changes under unfiltered 8 kHz.

All six classes are pooled, so correlations may arise because two bands both distinguish speech from `_silence`, even if they are not strongly related within each class. This is a descriptive view of co-movement, not evidence of causation or a test that one predictive feature can replace another.

### 3.12 Correlation among the 80 classifier inputs

[View `classifier_feature_correlations.png`](plots/classifier_feature_correlations.png)

Each matrix covers the 80 classifier inputs across the 144 clips: 40 per-clip band means and 40 within-clip standard deviations. The upper-left block shows relationships among band means; the lower-right block shows relationships among spreads; and the off-diagonal blocks compare means with temporal variability. Positive structure appears in every setting, while the unfiltered 8 kHz matrix changes visibly.

The plot describes dependence among the values supplied to the model. Since classes are pooled and the corpus is modest, some structure may reflect class composition rather than an intrinsic relationship between features. Correlation alone does not measure feature importance or show which inputs can be removed safely.

### 3.13 Signed board-minus-same-quantized-NumPy map

[View `signed_difference_board_vs_same_quantized_numpy.png`](plots/signed_difference_board_vs_same_quantized_numpy.png)

All four panels are centered near zero, with color differences on the order of 10^-6 dB. This is the direct residual between the board and NumPy after both implementations receive the same decoded quantized samples. The near-neutral maps indicate that no substantial class- or band-wide bias is visible in these captures.

The residual is far smaller than the laptop-to-board differences in the first four plots, supporting the conclusion that firmware math is not the main source of those shifts. This evidence applies to the arrays and configurations tested; it does not cover every possible input or numerical boundary.

### 3.14 Signed same-quantized-NumPy-minus-laptop map

[View `signed_difference_same_quantized_numpy_vs_laptop.png`](plots/signed_difference_same_quantized_numpy_vs_laptop.png)

The baseline and both 16 kHz int8 panels appear close to zero on the shared scale, while unfiltered 8 kHz shows a strong positive pattern, especially near bands 14–15. This figure compares NumPy features from each condition's same quantized samples with the original-float laptop reference, so it shows how the input representation and processing condition affect the features before board implementation is involved.

The large 8 kHz pattern mirrors the board-minus-laptop map, which supports input-domain change as the main explanation for the shift. The shared scale is dominated by that larger difference, so the near-zero appearance of the other panels should not be taken to mean there is no int8 effect; use their dedicated maps and summary values for that comparison.

### 3.15 Absolute feature error by band

[View `feature_error_by_band.png`](plots/feature_error_by_band.png)

The upper row shows mean and maximum absolute error over classes for board-minus-laptop comparisons. The lower row shows the corresponding same-quantized NumPy-to-board residual and NumPy-to-laptop input-condition difference. Logarithmic axes allow these values, which span several orders of magnitude, to appear together. The unfiltered 8 kHz error rises around the same middle bands highlighted by its signed map; int8 falls between that condition and the baseline, while the firmware residual stays near the micro-dB range.

The maximum-over-class trace reveals localized extremes that an average can smooth away. It is the worst class at each individual band, however, and that class may change from one band to another. Use it to locate where the error is concentrated, then consult clip-level records to find the samples behind a peak.

### 3.16 Absolute feature error by class

[View `feature_error_by_class.png`](plots/feature_error_by_class.png)

The three heat maps summarize mean absolute error across all bands for each class and setting. Board-versus-laptop values are about 0.005–0.008 dB at baseline, 1.6–2.2 dB for int8 S=1, 0.81–1.0 dB for S=0.5, and 7.5–9.9 dB for unfiltered 8 kHz. Board-versus-same-quantized NumPy remains around 2×10^-6 dB.

The `_silence` class has the largest class-average errors in the laptop comparisons. A small absolute disturbance can be conspicuous relative to a low-energy signal, and the alias component is especially visible against silence. These are class averages over bands; they should be considered alongside the separate worst-case values, which can be much larger.

### 3.17 Confusion matrices

[View `classifier_confusion_matrices.png`](plots/classifier_confusion_matrices.png)

Rows are true classes and columns are predictions, with eight held-out clips per class. The baseline laptop and board matrices match exactly and each yields 75.0% accuracy. Under int8, several `on`, `go`, and `_unknown` clips move to different predicted classes, while `stop` improves in some settings. At unfiltered 8 kHz, the laptop predicts every clip as `_silence` (16.7% accuracy); the board also favors `_silence`, with 9 of 48 clips correct (18.8%).

The cells show the specific class confusions behind the summary scores. In particular, a high number of `_silence` predictions is not evidence of broad success when the true class is speech. The matrix is more informative than accuracy alone for locating those failures, but its counts still come from one fixed split and one classifier.

### 3.18 Per-class held-out accuracy

[View `classifier_per_class_accuracy.png`](plots/classifier_per_class_accuracy.png)

Each class contributes eight clips, so one additional correct or incorrect prediction moves that class's score by 12.5 percentage points. Laptop and board match class by class at baseline. With int8, the board's results vary: S=1 retains 100% on `stop` but falls to 37.5% on `on` and 25% on `go`; S=0.5 raises `on` to 50% and `_unknown` to 75%, with different results in the remaining classes.

The 8 kHz panel shows why per-class reporting matters: `_silence` can be recognized perfectly while speech-class performance is near zero. An aggregate score can conceal this imbalance. With only eight examples in each class, these values describe this split and should not be treated as stable class error probabilities.

### 3.19 Laptop-versus-board prediction agreement

[View `laptop_board_prediction_agreement.png`](plots/laptop_board_prediction_agreement.png)

The cross-tabs compare laptop and board predictions for the same held-out clips; they do not compare either prediction with the true label. Agreement is 48/48 at baseline, 34/48 (70.8%) for int8 S=1, 42/48 (87.5%) for int8 S=0.5, and 41/48 (85.4%) for unfiltered 8 kHz.

The 8 kHz agreement is misleading if read alone: much of it comes from both systems assigning the wrong `_silence` label to speech clips. Agreement measures consistency between two outputs, not accuracy. Ground-truth confusion matrices and paired correctness counts are needed to judge whether the shared predictions are right.

### 3.20 Paired classification outcomes

[View `paired_classification_outcomes.png`](plots/paired_classification_outcomes.png)

Each horizontal bar partitions the same 48 held-out clips into four outcomes: both models correct, only the laptop correct, only the board correct, or both wrong. Baseline yields 36 both-correct and 12 both-wrong clips. The counts for S=1 are 28/8/5/7; for S=0.5, 32/4/2/10; and for unfiltered 8 kHz, 8/0/1/39.

This paired view explains where the accuracy differences come from because both systems are evaluated on identical examples. It also shows that the apparently high 8 kHz agreement is mostly shared failure. The counts are still conditional on one fixed test split and do not estimate how a model retrained for each input condition would perform.

### 3.21 Alternate-setting capture integrity

[View `capture_integrity.png`](plots/capture_integrity.png)

Each of the three COM6 alternate settings shows 144 of 144 clean clips. The displayed packet, frame, sequence, and CRC issue counts are all zero, indicating that no recorded transport-integrity failure explains the feature comparisons in those captures.

This audit covers the alternate settings captured on COM6. It does not include the reused COM7 baseline integrity record from Mission 4, so the figure is not a port-to-port reliability comparison. A complete finite capture supports the validity of these samples but does not establish a long-term failure probability.

### 3.22 Input precision and transport trade-offs

[View `input_quality_tradeoffs.png`](plots/input_quality_tradeoffs.png)

The panels compare three different input properties: raw payload rate, quantization SQNR, and clipping. Filtered 16 kHz int16 uses 32,000 B/s, with 76.88 dB SQNR and no clipping. The int8 settings and unfiltered 8 kHz int16 each use 16,000 B/s. Int8 S=1 measures 28.66 dB SQNR without clipping; S=0.5 measures 28.20 dB and clips 2,203 samples (0.0956%); unfiltered 8 kHz int16 measures 77.54 dB SQNR without clipping.

The 8 kHz condition shows why quantization quality and spectral fidelity must be distinguished. SQNR is measured relative to the sampled input, so a high value does not reveal that high-frequency content aliased because filtering was omitted. Likewise, a small clipping percentage at S=0.5 does not rule out a meaningful worst-case feature error. The panels describe separate trade-offs, not a single quality score.

### 3.23 Board accuracy versus input payload

[View `board_accuracy_vs_payload.png`](plots/board_accuracy_vs_payload.png)

The filtered 16 kHz int16 baseline uses 32,000 B/s and reaches 75.0% board accuracy. Three alternate settings use 16,000 B/s, but their accuracies differ: 68.8%, 70.8%, and 18.8%. Their shared x-coordinate represents distinct settings; it is not an averaged point.

With only four settings and three unique payload rates, the figure cannot support a fitted bandwidth-accuracy relationship. It does show directly that halving raw input bytes does not determine the classification result. Quantizer, sample rate, and filtering condition also change and must be considered when comparing these options.

## 4. Prediction → measurement → gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| Frames per clip | 49 at each setting; 7,056 per corpus | 7,056 per alternate setting; all 432 clip-setting audit rows loss-free | Exact frame count and clean capture for the alternate measurements. |
| Board versus same-quantized NumPy | Within 0.05 dB | Worst residual 0.000235 dB baseline and no more than 0.000161 dB in alternates | All results remain far below tolerance; firmware math is not the main source of domain shift. |
| Int16 board versus laptop | Small difference expected | 0.005956 dB mean absolute; 0.156440 dB worst | Small mean with isolated larger extrema; implementation residual is only 0.000235 dB. |
| Int8 S=1 | Lower precision may raise feature error | 1.754031 dB mean, 18.719360 dB worst; no samples clipped | Larger input quantization effect with no observed clipping in this corpus. |
| Int8 S=.5 | Smaller quantization step may help; clipping may increase | 0.879316 dB mean, 24.735463 dB worst; 2,203 samples clipped | Mean improves over S=1, but the worst-case error rises with rare clipping. |
| Unfiltered 8 kHz | Whine above Nyquist may alias into feature bands | 8.019621 dB mean, 53.561256 dB worst; classifier 9/48 | Large feature shift and poor speech classification; unfiltered sampling is the main condition change. |
| Held-out classifier | Same 48 clips across settings | Board: 36/48 baseline, 33/48 S=1, 34/48 S=.5, 9/48 unfiltered 8 kHz | Quantization costs 2–3 correct clips; unfiltered 8 kHz costs 27 versus baseline. |

## 5. Measurer's finding

The feature math on the board agrees closely with NumPy when both receive the same samples. Most laptop-to-board difference is explained by the input representation and filtering/sampling condition. Int8 S=0.5 reduces mean error relative to S=1 but worsens the worst case and clips a small fraction of samples. Unfiltered 8 kHz saves payload but aliases the whine into the features and severely reduces held-out speech classification.

## 6. Measurement limitations

The test set contains 48 synthetic held-out clips, eight per class, and all metrics are conditional on one deterministic split and a nearest-centroid model trained on laptop baseline features. Correlations pool classes. Some plot values are means over bands or clips and can hide outliers; the CSV tables retain signed, mean absolute, and worst absolute comparisons. See [mission5_report.md](mission5_report.md), the [Mission 5 data](data/), and [audit log](audit/audit_log.md).
