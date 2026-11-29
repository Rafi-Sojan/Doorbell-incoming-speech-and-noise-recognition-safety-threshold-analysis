# Mission 1 — Skeptic's Plot Report

Module 2: The Doorbell's Ears  
Role: Skeptic — Ram Charan

## 1. Aim

Test what the Mission 1 plots establish, what alternative explanations remain, and which conclusions need another measurement. A plotted trend is evidence for the stated configuration; it is not automatically a universal hardware limit.

## 2. Scope of the evidence

The figures use a small number of port and setting combinations. COM6 means the CH343 USB-to-UART bridge; COM7 means native USB CDC. The Mission 1 report and CSVs are the source of the plotted points. Derived estimates, categorical pass/fail outcomes, and observed byte rates have different evidential status and are kept separate below.

## 3. Plot-by-plot skeptical review

### 3.1 Throughput versus baud

[View `throughput_vs_baud.png`](plots/throughput_vs_baud.png)

Only three COM6 baud settings are shown, and the figure gives no spread across repeated runs. That is enough to establish that throughput rose with the configured UART rate in these trials, but not enough to locate a stable saturation boundary or quantify run-to-run variability. The small values above ideal 8N1 ceilings are consistent with whole-millisecond timing resolution; treating them as evidence that UART exceeded its bit rate would be an error in interpretation.

COM7 is a different transport. Its horizontal placement is only a visual aid and has no meaningful baud interpretation for native USB CDC. A reader could otherwise mistake it for another UART point or infer USB was measured at every x-axis setting. Longer repeated captures with finer timing resolution would be needed before stating a maximum sustained rate.

### 3.2 Host write time versus board receive time

[View `host_write_vs_board_receive.png`](plots/host_write_vs_board_receive.png)

COM7's shorter host write duration is consistent with buffering, but the figure cannot locate that buffer. The queued data could remain in the Python serial layer, the operating-system driver, a USB controller, or another part of the host-to-board path. The board's receive duration also does not timestamp the first and last byte at the physical interface.

The plot is useful for showing that the host API's return and board receipt are different events. It does not by itself establish an end-to-end byte rate or identify which component caused the gap. To make either claim, compare receiver-side byte counts over a defined interval and use additional timing evidence if the location of buffering matters.

### 3.3 Real-time capacity by port

[View `realtime_capacity_by_port.png`](plots/realtime_capacity_by_port.png)

The pass labels summarize the duration and integrity criteria for the runs shown. They do not estimate the chance of an intermittent stall: a short run can pass even when a longer run would expose a rare delay. Conversely, a late result does not identify whether the host, transport, or board processing caused the excess time.

The matrix also omits how much timing headroom each passing format has. If the COM6 115,200 boundary is important to the design, repeat longer captures around that setting, report the range of completion times, and retain packet and CRC counts. This would separate a robust margin from one successful short trial.

### 3.4 Packet-size effect

[View `packet_size_effect.png`](plots/packet_size_effect.png)

The decline in framing share follows from distributing a fixed 13-byte cost across more samples. That expected arithmetic explains the trend, but it should not be mistaken for evidence that every aspect of transport improves with packet size. The sweep also uses a single baud configuration, and rounded timing can obscure small throughput differences among the larger packet sizes.

Larger packets may increase time to assemble a packet, buffer requirements, and the amount of audio affected by a damaged frame. These costs are not plotted. The graph supports an efficiency trade-off between payload and framing; it does not justify a general rule to select the largest packet.

### 3.5 Feature return rate

[View `feature_return_rate.png`](plots/feature_return_rate.png)

This is a protocol accounting diagram, not a measurement. The 9,050 B/s estimate depends on the selected feature dimension, output cadence, metadata fields, and framing rules; changing any of those settings changes the total. Its stacked components help audit the arithmetic, but do not show physical bytes counted at the receiver.

The figure cannot establish whether the board returns features at that rate or meets timing deadlines while computing them. Capture a feature-enabled stream, compare returned bytes and duration with this estimate, and include integrity counters. Until then, the number remains a planning estimate rather than a demonstrated operating rate.

## 4. Prediction → measurement → gap

| Claim | Prediction or claim | Evidence | Skeptical assessment of the gap |
|---|---|---|---|
| UART byte rate | 8N1 gives baud/10 payload-byte ceiling | COM6 values are close to 11,520 / 92,160 / 200,000 B/s | Small apparent overages are compatible with rounded duration; do not treat them as real over-ceiling transmission. |
| USB is faster in this run | COM7's observed 222,222 B/s exceeds the COM6 result at each tested setting | One USB result versus three UART rates | It supports this specific comparison only; USB is not governed by the plotted baud values, and repeat count/variance is limited. |
| Packet size improves efficiency | Header cost per sample falls as samples per packet grows | Overhead drops 44.84% → 0.69% across tested sizes | That is an efficiency result; latency and buffer effects were not measured here. |
| Features need 9,050 B/s | Protocol calculation | No Mission 1 feature-on byte-rate observation | No observed gap can be computed; the chart is a prediction awaiting a stream measurement. |

## 5. Skeptic's finding

The observed COM6 and COM7 rates are internally plausible, but this data set is not a rigorous maximum-throughput study. Rounded time, few repeats, differences between the host API and board counters, and non-equivalent x-axis meanings all matter. The strongest direct conclusions are the measured rates under the exact settings and the arithmetic reduction in framing fraction with larger packets.

## 6. Unresolved checks

For a stronger capacity claim, collect repeated longer trials with an explicit timing resolution and report spread. For real-time claims, include margin to the deadline and repeat the boundary cases. For features, compare predicted bytes per second with a captured feature-on stream. These checks would resolve uncertainties visible in the current figures without changing their recorded observations.
