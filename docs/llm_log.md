# LLM Log

## USB Throughput Assessment

- **Query:** Estimate the sustained USB data throughput to an ESP32-S3, in bytes per second.
- **Estimate:** The ESP32-S3 USB connection operates at Full-Speed, with a raw bus rate of 12 Mbit/s. Dividing by 8 gives a theoretical ceiling of 1,500,000 bytes/s before USB framing and other overhead. For sustained CDC application data, the estimated throughput is approximately **750,000 bytes/s**, with a plausible range of 500,000–1,000,000 bytes/s. The actual rate depends on the USB mode, host, buffers, and board code; CDC throughput is not determined by a UART baud setting.
- **Measurement:** On the project board, a 32,000-byte int16 payload sent over native USB at `speed=0` with 1,024 samples per packet was received in 144 ms, or approximately **222,000 payload bytes/s**. All 16 data packets arrived without CRC errors or sequence gaps. A 320-sample packet burst timed out without data frames; at `speed=1`, all tested formats passed.
- **Validation:** The measured native USB application rate was below the estimate. The 750,000 bytes/s value was a prediction, not a measurement; the board result was about 222,000 bytes/s under the stated test settings.
- **References:** [Espressif USB-OTG transfer-rate notes](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_otg.html); [Espressif ESP32-S3 USB CDC documentation](https://docs.espressif.com/projects/esp-usb/en/latest/esp32s3/usb_device.html).

## Mission 1 Measurement Analysis

- **Assistance:** The assistant organized the board measurements into the Mission 1 report and calculated payload throughput, UART ceilings, packet framing overhead, real-time classifications, and feature return bandwidth.
- **Evidence:** Throughput and integrity values were taken from the ESP32-S3 stream summaries and the host-side `board_link.py` run results. The calculations are documented with their formulas and assumptions in `docs/mission1/mission1_report.md`; the per-trial values are retained in its CSV files. No board measurement values were inferred from the earlier USB estimate.
