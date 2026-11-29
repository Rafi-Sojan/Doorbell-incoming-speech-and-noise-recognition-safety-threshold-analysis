# Mission 2 — Skeptic's Plot Report

Module 2: The Doorbell's Ears  
Role: Skeptic — Ram Charan

## 1. Aim

Challenge the Mission 2 interpretations plot by plot: look for aliasing assumptions, sample-selection effects, scale/clipping trade-offs, and differences between allocatable memory and persistent storage. Conclusions are limited to the recorded clips and board configuration.

## 2. Scope of the evidence

The source spectrum is a single synthetic silence clip containing a conspicuous 7,217 Hz tone. The all-clip 8 kHz SQNR distribution covers 144 clips; the selected 16 kHz SQNR comparison covers only two. Memory bars mix allocation tests and filesystem capacity by design, and should not be read as one common resource measure.

## 3. Plot-by-plot skeptical review

### 3.1 Silence spectra and aliasing

[View `silence_spectra.png`](plots/silence_spectra.png)

The 7,217-to-783 Hz fold agrees with the sampling formula and is compelling for this clip, but the source is one synthetic silence recording. It cannot establish the spectrum of a real room, the board's full noise floor, or how the peak changes with microphone and power conditions. The plotted FFT also depends on window length, leakage, and frequency-bin spacing, all of which influence the apparent peak width and height.

The filtered panel shows attenuation at the observed high frequency, but it does not quantify the full stop-band rejection or prove that the passband is otherwise unchanged. To generalize the result, compare several source clips and plot the filter response independently. The present chart establishes the mechanism in this example, not a universal noise specification.

### 3.2 SQNR by format and scale

[View `format_selection_sqnr.png`](plots/format_selection_sqnr.png)

The boxplot pools six classes whose signal levels differ substantially, so the overall median can hide a poor result for quieter inputs. In this data, the difference between group medians is 2.202 dB, whereas the reported median of the paired per-clip gains is 2.215 dB. Both calculations can be correct, but they answer different questions and should be labeled distinctly in summaries.

The quiet `_silence` clips have lower SQNR than the pooled median suggests. Zero clipped samples at these two scales are evidence for this corpus only; a louder future clip could exceed the chosen range. The plot therefore cannot identify a universally best int8 scale. A scale choice should account for class-level SQNR and peak headroom, not only the overall median.

### 3.3 SQNR comparison for selected clips

[View `sqnr_comparison.png`](plots/sqnr_comparison.png)

Two clips cannot estimate class-wide performance or run-to-run variability. The larger int8 penalty on the quiet example is expected when quantization error is compared with a low-energy signal, but the chosen clips may not represent the full level range. The plot is an illustration of mechanism, not a representative sample.

This is also a 16 kHz filtered comparison, while the format-selection boxplot is the 8 kHz filtered 144-clip experiment. Combining their bars into one distribution would confound sampling settings and clip selection. Use the class-stratified 144-clip measurements for a scale decision and treat this figure as a pair of worked examples.

### 3.4 Storage capacity

[View `storage_capacity.png`](plots/storage_capacity.png)

The logarithmic axis compresses large differences in size and makes the four bars readable, but it also encourages a false comparison of unlike quantities. A maximum contiguous allocation is not total free memory. It depends on fragmentation, reserved buffers, allocation order, and current runtime state; a later workload may have a smaller available block.

Likewise, LittleFS partition capacity is not the full flash-chip size, and the raw dataset payload is not its complete stored footprint. The measured 8,257,524-byte PSRAM allocation documents what this test obtained, not a guaranteed contiguous block for every future workload. Any design estimate should use free-space and allocation measurements taken under the same active configuration.

### 3.5 Flash utilization and persistence

[View `flash_utilization.png`](plots/flash_utilization.png)

The matching CRC after a full power cycle is strong evidence that the particular saved dataset survived the reconnect without changing its bytes. It is a direct persistence check, stronger than merely observing that the file still exists.

It is still one write and one power-cycle sequence. The plot does not test interrupted writes, flash endurance, filesystem recovery, or files larger than the selected dataset. The free-space remainder is also configuration-specific and can be reduced by metadata or later files. The proper conclusion is that this dataset passed one persistence check, not that every future write is guaranteed durable.

## 4. Prediction → measurement → gap

| Claim | Prediction or claim | Evidence | Skeptical assessment of the gap |
|---|---|---|---|
| Aliasing location | 7,217 Hz folds to 783 Hz at 8 kHz | Matching visible peak in the unfiltered sampled spectrum | Mechanism is supported for this clip; source spectral detail and filter rejection need broader measurements. |
| Smaller int8 scale improves SQNR | Smaller quantization step raises SQNR absent clipping | 144-clip median improves by about 2.2 dB from S=1 to S=.75 | Pooled medians hide class/level effects; other peak amplitudes may clip. |
| 16 kHz selected clips improve at S=.5 | Smaller step helps where headroom remains | Both plotted clips show higher SQNR at S=.5 | n=2; not enough to choose a general scale. |
| Flash dataset persists | Saved data should match after reconnect | CRC `a640f03c` matches after full power cycle | Confirms this file and cycle only; interrupted writes/endurance are untested. |

## 5. Skeptic's finding

The alias calculation is physically coherent and visibly demonstrated, but only for one injected/noise clip. Quantization figures show a real trade-off while leaving input-level robustness unresolved. Storage figures correctly need two interpretations—RAM allocation versus filesystem use—and should not be condensed into one “memory available” number.

## 6. Unresolved checks

Broaden the spectral check across source clips and document filter response. For scale choice, report clipping and class-wise SQNR across varied peak levels. For memory, record free and largest contiguous blocks under the same workload. For persistence, add interrupted-write and repeated-cycle checks only if those properties are required by the use case.
