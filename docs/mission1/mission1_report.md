# Mission 1 - The Pipe

Module 2: The Doorbell's Ears

## 1. Aim

Measure the ESP32-S3 audio data pipe and answer the Mission 1 questions: predict sample-format bandwidth, measure the COM and native USB links, check real-time capacity, quantify packet-size overhead, and calculate the board's feature return rate.

## 2. Background

The board was operated in receive-only mode with features disabled and storage set to none. This isolates the incoming data pipe. A mono PCM stream has a payload rate of sample_rate x bytes_per_sample. A UART uses 10 transmitted bits per byte in 8N1 framing, so its ideal ceiling is baud / 10 before packet overhead.

The COM connection passes through the board's CH343 USB-to-UART bridge. The other connection is the ESP32-S3 native USB CDC port. USB CDC is not clocked by the UART baud value shown by a serial program. The starter protocol adds 13 bytes of header and CRC to every frame, including the empty end-of-stream frame. The default feature result is 40 float32 log-mel values plus two 32-bit metadata values per frame.

| Port | Interface | Physical connector | Baud interpretation |
|---|---|---|---|
| COM6 | CH343 USB-to-UART bridge | COM/UART USB-C | UART baud applies |
| COM7 | ESP32-S3 native USB CDC | USB USB-C | Not baud-clocked; baud is N/A |

## 3. Prediction

| Audio format | Payload calculation | Predicted payload rate |
|---|---:|---:|
| 16 kHz float32 | 16,000 x 4 bytes | 64,000 B/s |
| 16 kHz int16 | 16,000 x 2 bytes | 32,000 B/s |
| 16 kHz int8 | 16,000 x 1 byte | 16,000 B/s |
| 8 kHz int16 | 8,000 x 2 bytes | 16,000 B/s |
| 8 kHz int8 | 8,000 x 1 byte | 8,000 B/s |

The 8N1 UART ceilings are 11,520 B/s at 115,200 baud, 92,160 B/s at 921,600 baud, and 200,000 B/s at 2,000,000 baud. Framing lowers the available payload rate. Therefore, 8 kHz int8 is expected to fit at 115,200 baud, while the other listed rates exceed its ideal byte ceiling.

For the default feature settings, the predicted steady-state return rate is 50 frames/s x (40 x 4 feature bytes + 8 metadata bytes + 13 frame bytes) = 9,050 B/s on the wire.

## 4. Method

The board was the ESP32-S3-DevKitC-1 N16R8. COM6 was identified as the CH343 UART bridge and COM7 as native USB CDC. The tests used feat=False and store=none. Payloads were zero-filled, with the requested sample formats and byte counts. Their contents do not affect a receive-only transport measurement.

For speed=0, a 32,000-byte int16 payload representing one second at 16 kHz was sent over COM6 at all three baud rates and over COM7. The primary comparison used samples_per_packet=1,024 and three trials per port. An initial COM6 baseline used 320 samples per packet. The COM7 speed=0 attempt at 320 samples per packet timed out without data frames and is recorded separately rather than treated as a throughput result.

The packet-size sweep used the same payload on COM6 at 921,600 baud with samples_per_packet set to 8, 64, 320, and 1,024. Real-time tests used speed=1 and samples_per_packet=320. All five requested formats were tested on COM6 at 921,600 and 2,000,000 baud and on COM7 for two seconds; COM6 at 115,200 baud was checked for one second, with five-second boundary checks for 8 kHz int8 and 16 kHz int8.

Throughput is payload bytes divided by the board's elapsed milliseconds. The board reports whole milliseconds, so small differences around a theoretical UART ceiling are limited by timer resolution. A real-time pass means the expected sample count arrived with no reported CRC errors, sequence gaps, or UART errors and the stream completed within the audio duration. Late means the data arrived intact but took longer than real time.

### Mission 1 role actions

| Role | Work carried out |
|---|---|
| Builder | Prepared the receive-only test setup with feat=False and store=none, then ran the packet-size sweep without changing the board sketch. |
| Measurer | Recorded the board-reported elapsed time, samples, frames, CRC errors, sequence gaps, and UART errors for each run. |
| Skeptic | Checked rates against the baud/10 limits, treated pyserial write time cautiously, separated USB prediction from observation, and recorded the USB small-packet timeout. |
| Scribe | Organized the prediction, measurements, gap analysis, plot, and supporting CSV data in this mission record. |

These entries record the role actions performed during Mission 1. The project files do not identify which student held each team role; add the member names and role rotation to the team reflection before submission.

## 5. Observations

### Speed=0 throughput

The repeated comparison used a 32,000-byte payload and 1,024 samples per packet. COM results show the mean and range of three trials.

| Port and interface | Baud | Board time | Payload rate | Trial range | Integrity |
|---|---:|---:|---:|---:|---|
| COM6 - CH343 USB-UART | 115,200 | 2,768.3 ms mean | 11,560 B/s mean | 11,557-11,561 B/s | 16 data packets and 16,000 samples per trial; no CRC errors or gaps |
| COM6 - CH343 USB-UART | 921,600 | 346 ms mean | 92,486 B/s mean | 92,486 B/s | 16 data packets and 16,000 samples per trial; no CRC errors or gaps |
| COM6 - CH343 USB-UART | 2,000,000 | 160.3 ms mean | 199,586 B/s mean | 198,758-200,000 B/s | 16 data packets and 16,000 samples per trial; no CRC errors or gaps |
| COM7 - ESP32-S3 native USB CDC | N/A | 144 ms mean | 222,222 B/s mean | 222,222 B/s | 16 data packets and 16,000 samples per trial; no CRC errors or gaps |

![Payload throughput against COM baud, with COM6 and COM7 explicitly identified.](throughput_vs_baud.png)

![Host serial write duration compared with board-reported receive duration for COM6 and COM7.](host_write_vs_board_receive.png)

COM6 host-write and board-receive times are close. On COM7, the host write returned in about 64 ms while the board reported 144 ms to receive the payload. This confirms that host write duration alone understates the USB receive time in this run.

### Real-time capacity at speed=1

| Audio format | Payload rate | COM6 / CH343 at 115,200 | COM6 / CH343 at 921,600 | COM6 / CH343 at 2,000,000 | COM7 / native USB CDC |
|---|---:|---|---|---|---|
| 16 kHz float32 | 64,000 B/s | Late | Pass | Pass | Pass |
| 16 kHz int16 | 32,000 B/s | Late | Pass | Pass | Pass |
| 16 kHz int8 | 16,000 B/s | Late | Pass | Pass | Pass |
| 8 kHz int16 | 16,000 B/s | Late | Pass | Pass | Pass |
| 8 kHz int8 | 8,000 B/s | Pass | Pass | Pass | Pass |

![Real-time pass and late outcomes by audio format for COM6 and COM7.](realtime_capacity_by_port.png)

The five-second COM6 boundary check for 8 kHz int8 sent 40,000 samples in 5.028 s host time and 4,980 ms board time, with no reported errors. The five-second 16 kHz int8 check sent 80,000 samples in 7.196 s host time and 7,167 ms board time, with no reported errors, but was late. All two-second checks on COM6 at 921,600 and 2,000,000 baud and on COM7 passed with exact sample counts and no reported packet or UART errors.

The retained COM 2,000,000-baud notes preserve only aggregate timing ranges for the five formats: 2.002-2.007 s host send time and 1,962-1,986 ms board time. Individual per-format times are not claimed.

### Packet-size effect at COM6 - CH343 USB-UART, 921,600 baud

| Samples per packet | Data packets plus end frame | Wire bytes | Framing overhead | Board time | Payload rate | Wire rate |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 2,000 + 1 | 58,013 | 44.84% | 624 ms | 51,282 B/s | 92,970 B/s |
| 64 | 250 + 1 | 35,263 | 9.25% | 379 ms | 84,433 B/s | 93,042 B/s |
| 320 | 50 + 1 | 32,663 | 2.03% | 351 ms | 91,168 B/s | 93,057 B/s |
| 1,024 | 16 + 1 | 32,221 | 0.69% | 346 ms | 92,486 B/s | 93,124 B/s |

![Useful payload rate, total wire rate, and framing overhead as packet size changes on COM6.](packet_size_effect.png)

### Feature return bandwidth

At 16 kHz with hop=320, the steady feature rate is 16,000 / 320 = 50 frames/s. With 40 float32 feature values, each board-to-host feature frame contains:

- 160 bytes of feature values: 40 x 4
- 8 bytes of metadata: first_sample and compute_us
- 13 bytes of header and CRC
- Total: 181 bytes per feature frame

Feature values alone use 50 x 160 = 8,000 B/s. Including metadata and framing, the steady-state return rate is 50 x 181 = 9,050 B/s. A one-second clip contains 49 complete windows for win=480 and hop=320, yielding 7,840 feature bytes and 8,869 framed feature bytes, plus a variable-length stream summary.

![Calculated feature-return rate breakdown for a stream using COM6 or COM7.](feature_return_rate.png)

This rate is port-independent at the protocol level. COM6 and COM7 identify the possible active board-to-host links; the rate is calculated, not measured on either port with features enabled.

### Supporting data

The individual trials and calculations are retained in [throughput_trials.csv](throughput_trials.csv), [packet_size_effect.csv](packet_size_effect.csv), [realtime_capacity.csv](realtime_capacity.csv), and [feature_return_rate.csv](feature_return_rate.csv). Port-bearing measurement files identify COM6/COM7 and the corresponding interface; the feature-rate file records both applicable ports and labels the values as calculated. [test_plot.py](../../tests/test_plot.py) regenerates all five Matplotlib figures in this folder from those CSV files.

## 6. Analysis

### Prediction -> measurement -> gap

| Check | Numerical prediction | Measurement and gap explanation |
|---|---|---|
| COM6 at 115,200 baud | 11,520 B/s ideal 8N1 ceiling | 11,560 B/s mean payload rate. The board-derived value is 40 B/s (0.35%) above the ideal ceiling; whole-millisecond timing resolution explains this apparent excess. |
| COM6 at 921,600 baud | 92,160 B/s ideal 8N1 ceiling | 92,486 B/s mean payload rate. The 326 B/s (0.35%) apparent excess is within the same timer-resolution limit; host write times also sit close to the theoretical ceiling. |
| COM6 at 2,000,000 baud | 200,000 B/s ideal 8N1 ceiling | 199,586 B/s mean payload rate, 414 B/s (0.21%) below the ceiling, consistent with measurement resolution and framing. |
| COM7 native USB CDC | LLM estimate: 750,000 B/s useful payload | 222,222 B/s measured, 527,778 B/s (70.4%) below the estimate. The estimate was high for this board, host, packet size, and test code; it was not a USB guarantee. |
| Real-time capacity | At COM6 115,200 baud, only 8 kHz int8 (8,000 B/s) is below the 11,520 B/s ideal ceiling; all five formats fit the measured faster links. | Observed result matched the prediction: only 8 kHz int8 passed at COM6 115,200 baud; all five passed on COM6 at 921,600 and 2,000,000 baud and on COM7. Completed runs had exact sample counts and no reported CRC errors, gaps, or UART errors. |

For the packet-size prediction, framing bytes are 13 x (ceil(16,000 / samples_per_packet) + 1), including the end frame. The predicted overhead counts were 26,013, 3,263, 663, and 221 bytes for packet sizes 8, 64, 320, and 1,024. The measured wire-byte counts match those values, so the byte-count gap is zero. As packet size rises from 8 to 1,024 samples, useful payload throughput increases from 51.3 to 92.5 kB/s, about an 80% gain, while framing overhead falls from 44.84% to 0.69%. Total wire rate stays near 93 kB/s. The slight apparent excess over the 92,160 B/s UART ceiling is within whole-millisecond board timing resolution.

The feature return result is a protocol calculation, as requested by Mission 1. Features were disabled during the receive-only throughput tests, so 9,050 B/s is not reported as an independently measured feature-on rate.

The COM7 speed=0 timeout with 320-sample packets shows that the burst result depends on packetization and receiver behavior. It is not presented as a usable throughput figure. With 1,024-sample packets, three trials completed consistently, and COM7 carried all five tested formats at speed=1 with 320-sample packets.

## 7. What we learnt

- Sample format determines required bandwidth directly: float32 uses four times the bytes of int8 at the same sample rate.
- A 115,200-baud UART cannot keep up with any tested stream above 8 kHz int8.
- Larger packets improve useful throughput by amortizing the 13-byte frame overhead.
- Native USB CDC is not meaningfully described by a UART baud value; the board measured about 222 kB/s on the tested burst.
- The default 40-value float32 feature stream needs about 9.05 kB/s of steady-state return bandwidth.

## 8. LLM log

The LLM was asked to estimate sustained USB data throughput to the ESP32-S3. Its estimate was approximately 750,000 B/s of useful CDC payload, with a plausible range of 500,000-1,000,000 B/s, based on the 12 Mbit/s Full-Speed USB raw bus rate and expected protocol overhead. This was a prediction, not a measurement.

The board measured 222,222 payload B/s on native USB using a 32,000-byte int16 payload, speed=0, and 1,024 samples per packet. All 16 data packets arrived without CRC errors or sequence gaps. The prediction was therefore higher than the measured application throughput for this test configuration.

The assistant helped organize the observed board results and calculate the UART ceilings, framing percentages, real-time table, and feature return rate. The board's stream summaries and host-side run results are the measurement evidence. The earlier USB estimate was not substituted for a board measurement.

At the user's request, the assistant also drafted tests/test_plot.py to regenerate five Mission 1 PNG plots from the saved CSVs. The attached README says not to use an LLM for finished code, so this requested plotting helper is disclosed here and in docs/llm_log.md; the team must review and understand it before deciding whether it belongs in the submitted work.

References used for the estimate: [Espressif USB-OTG transfer-rate notes](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_otg.html) and [ESP32-S3 USB CDC documentation](https://docs.espressif.com/projects/esp-usb/en/latest/esp32s3/usb_device.html).
