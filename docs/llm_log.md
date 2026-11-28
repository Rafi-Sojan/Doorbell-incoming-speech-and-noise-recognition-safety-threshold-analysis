# LLM Log

## USB Throughput Assessment

- **Query:** Estimate the sustained USB data throughput to an ESP32-S3, in bytes per second.
- **Estimate:** The ESP32-S3 USB connection operates at Full-Speed, with a raw bus rate of 12 Mbit/s. Dividing by 8 gives a theoretical ceiling of 1,500,000 bytes/s before USB framing and other overhead. For sustained CDC application data, the estimated throughput is approximately **750,000 bytes/s**, with a plausible range of 500,000–1,000,000 bytes/s. The actual rate depends on the USB mode, host, buffers, and board code; CDC throughput is not determined by a UART baud setting.
- **Validation status:** This is an estimate, not a measurement. Measure on the board with `speed=0`, `feat=False`, and `store="none"` before reporting it as an experimental result.
- **References:** [Espressif USB-OTG transfer-rate notes](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_otg.html); [Espressif ESP32-S3 USB CDC documentation](https://docs.espressif.com/projects/esp-usb/en/latest/esp32s3/usb_device.html).
