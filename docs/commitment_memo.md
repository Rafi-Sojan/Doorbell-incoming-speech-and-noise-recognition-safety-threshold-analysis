# Client Commitment Memo — The Doorbell's Ears

**To:** Client
**Subject:** Audio acquisition, board transfer, recording storage, and feature processing
**Status:** Mission 2 storage and Mission 3 feature performance verified; dataset loss accounting and classifier validation remain open

This memo separates measured capabilities from proposed operating choices.
Missions 2 and 3 verified the supplied dataset's storage path and the board's
feature pipeline. Final deployment approval remains dependent on the
loss-accounting and laptop-versus-board evaluations in Missions 4 and 5.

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
UART baud setting. In Mission 3, both COM6 and COM7 also completed two 10-second
feature-enabled runs at `speed=1` with no missing input packets, feature
frames, CRC errors, or sequence gaps. The measured average lag was 21.6 ms on
COM6 and 15.7 ms on COM7 for the default 20 ms hop. This supports the tested
loss-free `speed=1` stream, although maximum lag exceeded one hop on both
ports. Strict per-frame deadlines therefore need further timing review; the
data supports no-loss operation at `speed=1`, not a stronger latency guarantee.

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
[psram_power_cycle_results.csv](mission2/data/psram_power_cycle_results.csv).

### Feature processing and return bandwidth

The validated default feature settings are `win=480`, `hop=320`, `nfft=512`,
and 40 log-mel outputs. The 20 ms hop gives a 20,000 μs frame interval. Two
10-second trials on each port measured mean compute times of 1,622.7 μs on
COM7 and 1,627.8 μs on COM6, with every expected feature frame received. The
alternate `win=400`, `hop=160`, 13-MFCC configuration averaged 1,648.6 μs on
COM7 and 1,650.6 μs on COM6, also returning all expected frames within its
10 ms hop interval.

The optimized C++ pipeline stayed within 0.05 of the NumPy implementation in
the host validation suite. On the board, the largest same-quantized-sample
absolute difference was below 0.000108 for both configurations. The finite
10-second default stream returned 90,319 framed feature bytes (9,031.9 B/s);
the MFCC setting returned 72,854 bytes (7,285.4 B/s), excluding the summary
packet. These are verified stream measurements and protocol-derived byte
counts, respectively.

### Data integrity and laptop comparison

Mission 2 verified the saved raw audio bytes and CRC after a full power cycle.
Mission 4 still needs to verify feature-frame accounting and label alignment
across the complete stream. Mission 5 still needs to measure laptop-versus-board
feature differences and their effect on classification. Those results could
change the recommended sample format or feature settings, so no classifier
accuracy or deployment-performance claim is made here.

### Principal risk and next gates

The storage path and tested feature pipeline are verified, but the selected
int8 setting has lower SQNR on the `_silence` class than on word classes.
High-speed probes also showed that loss-free delivery does not guarantee
low-latency delivery: keep `speed=1` for the current configuration. Mission 4
must complete full-dataset loss accounting and labeling; Mission 5 must
quantify domain shift and classifier performance before the configuration is
approved for deployment.
