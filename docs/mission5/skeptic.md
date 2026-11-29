# Mission 5 — Skeptic's Plot Report

Module 2: The Doorbell's Ears  
Role: Skeptic — Ram Charan

## 1. Aim

Challenge every Mission 5 plot's interpretation. Separate firmware agreement from input-domain shift, inspect sampling and quantization trade-offs, and test whether classifier scores support a broader claim than this small held-out set can carry.

## 2. Scope and comparison cautions

The classifier has 96 training clips and 48 held-out clips, with eight held-out clips per class. Its centroids and standardization were learned from laptop baseline features, and the same test clips are reused across board settings. COM7 is native USB CDC; COM6 is the CH343 USB-UART bridge. The baseline was reused from Mission 4 on COM7 while alternate settings were captured on COM6. All alternate captures passed their recorded integrity checks, but interface and input setting were not crossed in a full factorial design. The same-quantized NumPy comparison is therefore especially important for separating feature math from input changes.

## 3. Plot-by-plot skeptical review

### 3.1 Baseline signed board-minus-laptop heat map

[View `feature_difference_int16_s1_16k_filtered.png`](plots/feature_difference_int16_s1_16k_filtered.png)

The nearly neutral colors support close agreement on average, but each cell is an average signed difference. Positive and negative frame-level errors can cancel as they are averaged, making a cell look close to zero even when some individual errors are larger. The maximum absolute difference is 0.156440 dB.

The COM7 title identifies the baseline path, but the heat map does not display per-clip spread or the frame behind the worst case. It supports a conclusion about small average bias, not a claim that every board output is identical. The signed and absolute CSV summaries are needed to describe the tails.

### 3.2 Int8 S=1 signed board-minus-laptop heat map

[View `feature_difference_int8_s1_16k_filtered.png`](plots/feature_difference_int8_s1_16k_filtered.png)

Positive cells show that the board values tend to be higher than the laptop reference under the signed convention. They describe the average direction, not the spread or cause of individual errors. Quantization interacting with low-energy bands is one plausible mechanism, but this heat map alone cannot distinguish it from scale calibration, filter differences, or capture effects.

No clipping was recorded in this setting, and NumPy closely matches the board when both receive the same quantized samples. That evidence makes quantization a leading explanation for the measured shift. It does not remove the need for a broader range of input levels before extending the conclusion beyond these clips.

### 3.3 Int8 S=0.5 signed board-minus-laptop heat map

[View `feature_difference_int8_s0p5_16k_filtered.png`](plots/feature_difference_int8_s0p5_16k_filtered.png)

S=0.5 has a lower mean absolute error than S=1, but it is not uniformly better. Its worst absolute error rises to 24.735463 dB and 2,203 samples clip. A small number of extreme cases can increase the maximum substantially while contributing little to the mean, which is why both summaries matter.

The class-and-band averages cannot identify which clip or frame produced the worst value. Before choosing a scale or setting a safety margin, inspect the error tails at clip and frame level and determine whether the extreme case coincides with saturation.

### 3.4 Unfiltered 8 kHz signed board-minus-laptop heat map

[View `feature_difference_int16_s1_8k_unfiltered.png`](plots/feature_difference_int16_s1_8k_unfiltered.png)

The strong positive pattern near bands 14–15 is consistent with the whine aliasing into the lower sampled spectrum. However, the comparison pairs unfiltered board input with a filtered 8 kHz laptop reference and also changes the capture path. Sampling, filtering, and port are therefore not independently controlled in this figure, so it cannot attribute the full difference to sample rate alone.

The same-quantized NumPy comparison and Mission 2 source spectrum both support the aliasing interpretation. A direct filtered-versus-unfiltered board comparison on the same port, with the same source clips, would isolate the filtering choice more cleanly.

### 3.5 Held-out classifier accuracy

[View `classifier_accuracy.png`](plots/classifier_accuracy.png)

Each score is based on 48 held-out clips, so one clip changes aggregate accuracy by about 2.08 percentage points. A difference of two or three clips between int8 settings is modest and may depend on which eight examples per class were selected for the holdout. Laptop accuracy stays at 75% because it is the fixed reference representation; the board score measures transfer through a classifier trained on laptop baseline features.

The 18.8% unfiltered 8 kHz result is a clear failure on this split, but it is not a field-performance estimate. The test contains synthetic clips and one fixed classifier. It does not establish performance on real microphones, different speakers or rooms, or an independently collected test set.

### 3.6 Aggregate difference components

[View `difference_components.png`](plots/difference_components.png)

The first two panels nearly coincide because the firmware residual is very small relative to the laptop comparison. That is a useful decomposition: it points toward the input condition as the larger source of difference. Each panel uses its own scale, however; the residual in the third panel is around 10^-4 dB while the first two reach multiple dB. Comparing their bar heights without reading the axes would overstate or understate the gap.

The decomposition groups input-representation effects together. It does not independently quantify quantizer noise, decimation, antialias filtering, or interface effects. Those causes require controlled comparisons in which one condition changes at a time.

### 3.7 Board feature profiles by class and setting

[View `board_feature_profiles.png`](plots/board_feature_profiles.png)

The profile maps show average band levels for each class and setting. They make the low `_silence` levels visible and highlight the 8 kHz rise near bands 14–15. Because the same scale spans all settings and classes, smaller differences can be difficult to see beside larger overall level changes.

Class means also conceal clip-to-clip variation and rare clipping events. The figure is best used to locate bands that deserve closer inspection. Signed-difference plots and clip-level distributions are needed to determine how consistent the pattern is and how large individual deviations become.

### 3.8 Per-clip feature distributions

[View `per_clip_feature_distribution.png`](plots/per_clip_feature_distribution.png)

Reducing the 40 bands to one mean per clip keeps the recording as the unit of analysis, which is preferable to counting overlapping frames as independent. The reduction discards spectral shape: an alias peak in one band can be diluted by the other 39, and different spectra can produce the same overall mean.

The same class labels are compared across settings, but each class has only 24 synthetic clips in this corpus. The distributions are useful for comparing broad levels, not for identifying which bands changed or generalizing to new recordings. Read them alongside the band-specific figures.

### 3.9 Feature trajectory through each clip

[View `feature_trajectory_by_class.png`](plots/feature_trajectory_by_class.png)

The average across all bands and the ±1 standard-error shading smooth over individual clip differences. A gradual rise or peak therefore does not establish the exact onset, duration, or alignment of a spoken word. Timing and loudness may also reflect how the synthetic clips were generated or cropped.

The settings use the same class labels, but filtering and temporal resampling can alter the curves. These are descriptive averages, not alignment traces. Inspect individual clips and audio annotations before using the figure to support a timing claim.

### 3.10 Within-clip temporal variability

[View `within_clip_feature_variability.png`](plots/within_clip_feature_variability.png)

Framewise standard deviation summarizes how much each band changes within a one-second clip, but it combines several sources: phonetic transitions, background noise, and possible processing artifacts. The changed unfiltered 8 kHz pattern is consistent with aliased energy, though clip composition and the filter difference could contribute as well.

The average standard deviation across clips is not a confidence interval and does not show the range of individual variability. Nor does high variability mean that a feature helps or harms classification. That question needs a held-out ablation that measures model performance with and without the feature.

### 3.11 Correlation among mel-band means

[View `feature_band_correlations.png`](plots/feature_band_correlations.png)

The matrix pools all six classes. Two bands can therefore correlate because both distinguish `_silence` from speech, even if they are not strongly related within any one class. Correlation is also sensitive to which 144 clips were selected and does not imply that one band causes changes in another.

Similar-looking matrices do not prove the settings preserve identical predictive information, and the 8 kHz differences do not quantify their effect on classification. Class-conditional analysis, clip-level resampling, and model ablation would be needed before making a feature-selection claim.

### 3.12 Correlation among the 80 classifier inputs

[View `classifier_feature_correlations.png`](plots/classifier_feature_correlations.png)

The 80 inputs combine 40 mean values with 40 within-clip spreads, and their correlations are estimated from only 144 clips. Since classes are pooled, the visible blocks can reflect class structure as well as dependence between features. The matrix describes association; it does not rank model importance.

High correlation may be harmless to this nearest-centroid model, while a weakly correlated feature may still carry little useful information. Feature removal should be tested by refitting and evaluating on a clip-disjoint split rather than inferred from this matrix alone.

### 3.13 Signed board-minus-same-quantized-NumPy map

[View `signed_difference_board_vs_same_quantized_numpy.png`](plots/signed_difference_board_vs_same_quantized_numpy.png)

The color scale is around 10^-6 dB, so tiny visible color changes should not be interpreted as a meaningful systematic bias. The board and NumPy process identical decoded arrays here, making this the most direct comparison of firmware feature math with the reference implementation.

The near-zero residual is strong evidence of agreement for these clips and settings. The arrays come from a finite corpus and do not cover every FFT length, malformed packet, numerical-floor boundary, or extreme input. Keep the broader Mission 3 validation vectors and stated tolerance in view when describing the scope of the result.

### 3.14 Signed same-quantized-NumPy-minus-laptop map

[View `signed_difference_same_quantized_numpy_vs_laptop.png`](plots/signed_difference_same_quantized_numpy_vs_laptop.png)

The shared color scale is dominated by the larger unfiltered 8 kHz difference. As a result, the baseline and int8 panels look almost blank even though their dedicated comparisons show smaller shifts. Their apparent neutrality is a scale effect, not evidence that all values are exactly zero.

This plot compares input conditions before considering board implementation. Some rows change representation, sampling, and filtering together, so the result should be described as an input-condition effect rather than a pure quantization measurement. Use the setting-specific int8 maps and numerical tables to isolate the smaller differences.

### 3.15 Absolute feature error by band

[View `feature_error_by_band.png`](plots/feature_error_by_band.png)

The logarithmic axes allow the tiny firmware residuals and errors of tens of dB to appear on one figure. Distances on this scale are not linear, so the labeled values matter more than visually comparing bar lengths. The maximum-over-class curve reports the worst class at each band; the class producing that maximum can change across bands.

Band summaries also hide individual clips and frames. The rise around bands 14–15 is a useful clue consistent with aliasing, but a controlled filtering comparison is needed to establish that cause independently.

### 3.16 Absolute feature error by class

[View `feature_error_by_class.png`](plots/feature_error_by_class.png)

The board-versus-laptop and same-quantized NumPy-versus-laptop panels look similar, reinforcing that the firmware residual is small. The shared scale is set by the larger input-condition differences, however, so micro-dB residuals are difficult to distinguish visually. A separate scale is needed to inspect those small values directly.

The `_silence` row has the largest average absolute error in several settings, which is plausible when a small disturbance is compared with a low-energy signal. These cells average across bands and clips; they are not maximum errors. Report worst-case values separately rather than relying on the color map alone.

### 3.17 Confusion matrices

[View `classifier_confusion_matrices.png`](plots/classifier_confusion_matrices.png)

Each class has eight test clips, so a one-cell change is substantial. The 8 kHz board matrix is mostly a `_silence` prediction, which can appear deceptively acceptable because `_silence` is classified correctly while speech classes fail. The confusion counts expose that imbalance.

These matrices still reflect one fixed split and one model. The fact that baseline laptop and board matrices match does not establish broad domain equivalence beyond those 48 clips or across new speakers and recording conditions.

### 3.18 Per-class held-out accuracy

[View `classifier_per_class_accuracy.png`](plots/classifier_per_class_accuracy.png)

At eight examples per class, each bar changes in 12.5-point steps and should not be read as a precise class error probability. The int8 S=0.5 gains are mixed: some categories improve while others decline. The 8 kHz panel's all-correct `_silence` class can mask the near-total speech collapse in aggregate.

More independent clips and uncertainty intervals are needed before claiming a robust per-class advantage for either int8 scale. These values are useful for locating which classes changed in this split, but the sample is too small for a stable probability estimate.

### 3.19 Laptop-versus-board prediction agreement

[View `laptop_board_prediction_agreement.png`](plots/laptop_board_prediction_agreement.png)

Agreement is not a correctness score. The 8 kHz condition reaches 85.4% agreement, mostly because both sources predict `_silence` for many wrong speech clips; the paired-outcome plot shows 39 of 48 are wrong for both. Even 100% baseline agreement includes 12 clips where both sources are wrong.

Use ground-truth confusion matrices and paired correctness outcomes when discussing model quality. Agreement is useful for comparing consistency between two feature paths, but it cannot replace accuracy against known labels.

### 3.20 Paired classification outcomes

[View `paired_classification_outcomes.png`](plots/paired_classification_outcomes.png)

The paired bars are more informative than separate accuracy scores because the same clips are compared. They show whether only one system classified a clip correctly or whether both systems shared the result. S=1 has eight laptop-only correct clips and five board-only correct clips; S=0.5 has four and two, respectively.

These counts depend on the chosen test split and on the classifier trained with laptop baseline features. They do not estimate how a classifier newly trained for board-domain features would perform. Do not interpret the few disagreements as a statistically significant ranking without repeated splits or more independent clips.

### 3.21 Alternate-setting capture integrity

[View `capture_integrity.png`](plots/capture_integrity.png)

All 432 alternate-setting clip captures are marked clean, which is useful evidence that the measured feature differences are not explained by recorded packet or frame loss in these captures. The baseline COM7 capture is excluded and is documented in the Mission 4 audit, so this figure cannot compare interface reliability directly.

Zero failures in a finite set do not establish zero failure probability over longer or repeated sessions. The integrity flags also do not independently establish semantic correctness of each feature; that question is addressed by the paired numerical comparisons.

### 3.22 Input precision and transport trade-offs

[View `input_quality_tradeoffs.png`](plots/input_quality_tradeoffs.png)

The three panels report different quantities and units. High SQNR cannot compensate for aliasing: SQNR measures quantization error relative to the sampled input, not whether that input preserved the original spectrum. The unfiltered 8 kHz condition therefore has high int16 SQNR while still producing large feature and classification errors.

S=0.5 clips a small percentage of samples, but its large worst feature error shows that rare events can matter. Before selecting a production scale, inspect representative peak levels and the clips behind the largest errors rather than relying on the percentage alone.

### 3.23 Board accuracy versus input payload

[View `board_accuracy_vs_payload.png`](plots/board_accuracy_vs_payload.png)

There are only four settings and three distinct x positions; three settings share 16,000 B/s. The figure cannot support a fitted performance-versus-bandwidth relationship. The duplicate x-values instead show that equal payload rate can yield very different accuracy.

Port, quantizer, sample rate, and filtering change together across some points. Treat the plot as a comparison of these four tested choices, not evidence that lower bandwidth itself causes lower accuracy. To isolate the cause, one input factor would need to change at a time.

## 4. Prediction → measurement → gap

| Claim | Prediction or claim | Evidence | Skeptical assessment of the gap |
|---|---|---|---|
| Board feature math matches NumPy | Same-sample residual below 0.05 dB | Worst residual 0.000235 dB across the settings | Strong for the measured arrays, not an exhaustive software correctness proof. |
| Int8 S=.5 is better than S=1 | Smaller scale may reduce average quantization error | Mean error 0.879 dB vs 1.754 dB; worst is 24.735 vs 18.719 dB; 2,203 clips of input samples saturate | Improvement is metric-dependent: mean improves, maximum and clipping worsen. |
| Unfiltered 8 kHz saves transport without major quality loss | Half the raw payload of 16 kHz int16 | 16,000 B/s, but 8.02 dB mean / 53.56 dB worst feature shift and 9/48 classifier wins | Payload reduction is real; quality loss is large for this input/reference pair. Filtering and sampling are bundled. |
| Classifier transfers across conditions | Board scores should track laptop baseline | 36/48 baseline, 33/48 S=1, 34/48 S=.5, 9/48 unfiltered | The held-out split supports a setting comparison only; it is too small and synthetic for field claims. |
| Agreement indicates accuracy | High prediction agreement | 41/48 agreement at unfiltered 8 kHz, but 39/48 both wrong | The measurement directly rejects agreement as a correctness substitute. |

## 5. Skeptic's finding

The strongest causal separation comes from comparing board output with NumPy on identical quantized samples: that residual is tiny. Input quantization and, especially, the unfiltered 8 kHz condition explain the large laptop-to-board feature shifts. The int8 scale comparison is a genuine trade-off rather than a single winner. Classifier accuracy is useful coursework evidence, but eight test clips per class are too few to support deployment-level claims or significance claims.

## 6. Unresolved checks

Cross each input setting over both COM6 and COM7 to separate interface from representation. Run multiple clip-disjoint stratified splits or collect a larger independent corpus. Inspect worst-error clips and frames, especially for S=0.5. Compare filtered and unfiltered 8 kHz on the same board port, and evaluate whether the band-14/15 alias pattern tracks the injected source tone. Keep agreement, accuracy, clipping, feature error, and capture integrity as separate outcomes.
