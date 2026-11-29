# Mission 1 — Measurer's Plot Report

Module 2: The Doorbell's Ears  
Role: Measurer — John Niranjan

## 1. Aim

Read each Mission 1 figure as evidence about audio transport, real-time capacity, packet overhead, or the predicted return stream. Values below come from the recorded runs and calculations in [mission1_report.md](mission1_report.md); a derived estimate is identified explicitly and is not presented as a board measurement.

## 2. Method and measurement basis

COM6 is the CH343 USB-to-UART bridge and was tested at 115,200, 921,600, and 2,000,000 baud. COM7 is the ESP32-S3 native USB CDC interface; baud is not a meaningful capacity control for that path. The packet-size sweep was run on COM6 at 921,600 baud. The real-time matrix records whether each requested audio format completed its short stream check. Feature return volume is calculated from the configured frame and packet fields; Mission 1 did not capture a feature-on return stream.

## 3. Plot-by-plot observations and interpretation

### 3.1 Throughput versus baud

[View `throughput_vs_baud.png`](plots/throughput_vs_baud.png)

The horizontal axis gives the configured baud rate for COM6; the vertical axis gives measured payload throughput. COM6 rose from about 11.56 kB/s at 115,200 baud to 92.49 kB/s at 921,600 and 199.59 kB/s at 2,000,000. This near-proportional rise is consistent with the expected 8N1 relationship between UART bit rate and available payload bytes.

COM7's native USB result was about 222.22 kB/s. It is included as a reference point, but baud does not set the rate of native USB CDC, so its horizontal placement must not be interpreted as part of the UART curve. The two lower COM6 readings sit slightly above the ideal byte ceilings by roughly 0.35%; the board reports elapsed time in whole milliseconds, which is enough to explain this small computed-rate overage. The evidence therefore shows agreement with the serial model within the timer's precision, not a physical violation of that model.

### 3.2 Host write time versus board receive time

[View `host_write_vs_board_receive.png`](plots/host_write_vs_board_receive.png)

The diagonal represents equal elapsed time for the host's write call and the board's receive interval. COM6 observations lie close to that line, so the two timing measures are similar under the tested UART settings. COM7 is visibly below the line: the host call takes about 64 ms, while the board reports roughly 144 ms to receive the data.

This separation is a practical indication that `write()` can return after handing data to a host-side buffer, before the complete stream has arrived at the board. The plot compares two clocks and two different stages of the transfer; it does not measure the interval of every byte on the wire. For throughput conclusions, the board's accepted byte and elapsed-time counters are more informative than the duration of the host API call by itself.

### 3.3 Real-time capacity by port

[View `realtime_capacity_by_port.png`](plots/realtime_capacity_by_port.png)

The matrix places the five requested audio formats against the tested port and rate combinations. At COM6's 115,200 baud setting, only 8 kHz int8 completes within the real-time target. The other formats are marked late there. At the higher tested COM6 baud settings and on COM7, the listed formats pass the short real-time checks.

“Late” is a timing result, not an integrity result: the stream can arrive intact and still take longer than the audio duration. The matrix is categorical, so it does not show how close a passing case is to its deadline or how much headroom remains. It supports decisions for these tested formats, ports, and settings; it does not establish a universal rate limit under longer runs, different packet sizes, or heavier host load.

### 3.4 Packet-size effect

[View `packet_size_effect.png`](plots/packet_size_effect.png)

The horizontal axis increases the samples carried in each packet, from 8 through 64 and 320 to 1,024. Payload throughput rises from about 51.3 kB/s to 84.4, 91.2, and 92.5 kB/s. Total wire throughput stays close to 93 kB/s across the sweep, showing that the link itself is being used at a similar rate while the share available to audio payload changes.

The framing share falls from 44.84% at 8 samples to 9.25%, 2.03%, and 0.69%. This follows from spreading the fixed 13-byte header and CRC across more audio samples per packet. The result explains the efficiency gain, but does not establish that the largest packet is the best operating choice: the plot does not include end-to-end latency, buffering pressure, or recovery cost after an error. Those would need to be considered alongside payload efficiency.

### 3.5 Feature return rate

[View `feature_return_rate.png`](plots/feature_return_rate.png)

The stacked bars divide the predicted return stream into 8,000 B/s of feature values, 400 B/s of metadata, and 650 B/s of framing, for 9,050 B/s total under the selected feature count and frame cadence. The largest share is the feature vector itself; metadata and packet structure add a smaller but explicit cost. This breakdown makes the estimate traceable to the protocol rather than presenting one unexplained total.

Mission 1 did not measure a feature-on return stream, so these bars are a bandwidth estimate, not captured throughput. They do not show whether the board can compute and transmit at this rate without delay or loss. Comparing this prediction with a later measured stream, as in Mission 3, is the appropriate way to assess how closely the protocol calculation represents actual operation.

## 4. Prediction → measurement → gap

| Check | Prediction | Measurement | Gap and explanation |
|---|---:|---:|---|
| 16 kHz input payload | f32 64,000 B/s; i16 32,000 B/s; i8 16,000 B/s | Format sizes are the expected bytes per sample times 16,000 samples/s | Exact arithmetic; framing and link overhead are additional. |
| COM6 UART ceiling | 11,520; 92,160; 200,000 B/s at the three tested baud rates | 11,560; 92,486; 199,586 B/s | Deviations are within about 0.35%; millisecond-rounded board duration is a plausible source of the small overages. |
| COM7 native USB | No baud-derived prediction | 222,222 B/s observed | The USB result is an empirical point; the UART formula does not apply. |
| Feature return | 9,050 B/s under the stated protocol | No feature-on return measurement in Mission 1 | The gap is unmeasured; retain this as a planning estimate until a feature stream is captured. |

## 5. Measurer's finding

The plots show a clear distinction between the baud-limited COM6 path and the measured native USB CDC path, and show that larger packets reduce fixed framing overhead. They also show why the host's write-call duration should not stand in for board receipt time. The supported conclusions are specific to the measured ports, settings, and short trials.

## 6. Measurement limitations

The throughput sweep has only three COM6 baud points and one reported USB result. Rounded timing affects computed rates. The real-time chart is categorical and does not show repeated-run spread. Packet-size data use one link configuration. The feature-return figure is calculated rather than observed. See the [Mission 1 report](mission1_report.md) and [audit log](audit/audit_log.md) for source tables and run notes.
