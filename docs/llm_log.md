# LLM Log

## USB Throughput Assessment

- **Query:** Estimate the sustained USB data throughput to an ESP32-S3, in bytes per second.
- **Estimate:** The ESP32-S3 USB connection operates at Full-Speed, with a raw bus rate of 12 Mbit/s. Dividing by 8 gives a theoretical ceiling of 1,500,000 bytes/s before USB framing and other overhead. For sustained CDC application data, the estimate was approximately **750,000 bytes/s**, with a plausible range of 500,000–1,000,000 bytes/s. The actual rate depends on the USB mode, host, buffers, and board code; CDC throughput is not determined by a UART baud setting.
- **Measurement:** On the project board, a 32,000-byte int16 payload sent over native USB at `speed=0` with 1,024 samples per packet was received in 144 ms, or approximately **222,222 payload bytes/s**. All 16 data packets arrived without CRC errors or sequence gaps. A 320-sample packet burst timed out without data frames; at `speed=1`, all tested formats passed.
- **Prediction-to-measurement result:** The measured native USB application rate was below the estimate by approximately 527,778 B/s (70.4%). The 750,000 B/s figure was a prediction, not a measurement or throughput guarantee; the measured value applies to this board, host, packet size, and test code.
- **Scope:** Mission 2 SRAM, PSRAM, and flash results were measured directly and are not inferred from this USB estimate. The measured storage and power-cycle results are recorded in [mission2_report.md](mission2/mission2_report.md).
- **References:** [Espressif USB-OTG transfer-rate notes](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_otg.html); [Espressif ESP32-S3 USB CDC documentation](https://docs.espressif.com/projects/esp-usb/en/latest/esp32s3/usb_device.html).


\n