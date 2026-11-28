# Client Commitment Memo — The Doorbell's Ears

**To:** Client
**Subject:** Audio acquisition, board transfer, and recording-storage configuration
**Status:** Mission 2 flash and PSRAM storage behavior verified; feature performance and classifier validation remain open

This memo separates measured capabilities from proposed operating choices.
Mission 2 verified the audio representation and storage path for the supplied
144-clip dataset. Final deployment approval remains dependent on the feature,
loss-accounting, and laptop-versus-board evaluations in Missions 3–5.

### Audio acquisition and quantisation

For the current dataset, use mono 8 kHz audio with antialias filtering before
decimation, quantised as int8 with scale `S=0.75`. Across all 144 clips, this
setting produced no clipped samples and a median SQNR of 30.168 dB. The
`_silence` class median was 12.538 dB, so quiet-class feature quality must be
checked before treating this as a production classifier setting. Scale is
fixed for the recording; it is not selected by listening to each clip or
adapted after speech begins.

At the same 8 kHz sample rate, int16 produced a 75.993 dB median SQNR, but its
2,304,000-byte raw dataset does not fit in the current LittleFS partition.
Int8 `S=0.75` is therefore the verified storage choice for this dataset, not a
claim that it is the final model-optimal or shipped audio format.

### Port, speed, and real-time margin

Use **COM6**, the CH343 USB-to-UART bridge, at 921,600 baud, `speed=1`, and 320
samples per packet for real-time input. At 16 kHz int16, audio requires
32,000 B/s; packet framing raises the estimate to about 32,650 B/s. COM6
carried about 93,057 wire B/s in the matching packet-size test, approximately
2.85 times the real-time requirement. The two-second real-time test passed
with the expected sample count and no reported CRC errors, sequence gaps, or
UART errors. COM7 is the ESP32-S3 native USB CDC port and is not clocked by a
UART baud setting.

### Recording and storage

The verified board configuration is ESP32S3 Dev Module, USB CDC On Boot
enabled, OPI PSRAM, 16 MB flash, and the default partition scheme. The board
reported 8,388,608 bytes of PSRAM and a 1,441,792-byte LittleFS partition.
The largest verified recording allocations were 221,172 bytes in SRAM and
8,257,524 bytes in PSRAM. Full-capacity transfers passed byte-count and CRC
checks.

The 144-clip int8 dataset contains 1,152,000 raw bytes. LittleFS used
1,163,264 bytes after saving it, leaving 278,528 bytes free. After physically
unplugging and reconnecting the board, the full flash dump matched the expected
data byte for byte and by CRC32 (`a640f03c`). The recording is verified to
persist through a power loss under this configuration. A separate 64-byte
PSRAM sentinel was byte- and CRC-verified before a physical power cycle; after
reconnect, PSRAM was detected again at 8 MiB but the record length and dump
were zero. The PSRAM record did not survive power loss, as expected for
volatile memory. The before-and-after evidence is in
[psram_power_cycle_results.csv](mission2/psram_power_cycle_results.csv).

### Feature processing and return bandwidth

The proposed feature settings remain `win=480`, `hop=320`, `nfft=512`, and 40
log-mel outputs. The 20 ms hop gives a real-time compute budget of 20,000 us
per frame. The calculated steady feature return is 9,050 B/s on either active
link, COM6 or COM7, including metadata and framing. Board `compute_us` has not
yet been validated with features enabled; Mission 3 must confirm that the
board meets the per-frame budget and the required numerical agreement.

### Data integrity and laptop comparison

Mission 2 verified the saved raw audio bytes and CRC after a full power cycle.
Mission 4 still needs to verify feature-frame accounting and label alignment
across the complete stream. Mission 5 still needs to measure laptop-versus-board
feature differences and their effect on classification. Those results could
change the recommended sample format or feature settings, so no classifier
accuracy or deployment-performance claim is made here.

### Principal risk and next gates

The storage path is verified, but the selected int8 setting has lower SQNR on
the `_silence` class than on word classes. Mission 3 must measure feature
compute and numerical agreement; Mission 4 must complete loss accounting; and
Mission 5 must quantify domain shift and classifier performance before the
configuration is approved for deployment.
