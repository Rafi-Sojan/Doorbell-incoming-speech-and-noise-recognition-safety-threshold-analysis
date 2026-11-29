# Client Commitment Memo — The Doorbell's Ears

**To:** Client
**Subject:** Audio acquisition, board transfer, recording storage, and feature processing
**Status:** The 144-clip live capture, flash save, and post-power-cycle verification passed; the instructor video remains to be recorded

This memo separates the classifier recommendation from the storage settings
needed for the instructor's video. The mission measurements are documented in
the reports; the continuous video is a new demonstration that must show the
board summary, flash persistence, and dataset counts in one recording.

### Audio acquisition and quantisation

For the instructor's flash-and-feature demonstration, use mono 8 kHz audio
with antialias filtering before decimation, quantised as int8 with scale
`S=0.75`. Across all 144 clips, this storage format produced no clipped
samples and a median SQNR of 30.168 dB. The `_silence` class median was
12.538 dB, so this demonstration setting is not presented as the final
classifier recommendation. Scale is fixed for the recording; it is not
adapted after speech begins.

At the same 8 kHz sample rate, int16 produced a 75.993 dB median SQNR, but its
2,304,000-byte raw dataset does not fit in the current LittleFS partition.
Mission 5's classifier comparison selected filtered 16 kHz int16 for its best
measured board accuracy (36/48) and smallest baseline feature difference. A
144-second 16 kHz int16 recording is 4,608,000 bytes, which exceeds the current
flash partition, so keep the classifier recommendation distinct from the
video storage profile.

### Port, speed, and real-time margin

Use **COM6**, the CH343 USB-to-UART bridge, at 921,600 baud and `speed=1.0`
(real time), with 320 samples per packet. For the demonstration's 8 kHz int8
input, the raw rate is 8,000 B/s; the selected packet size is the same as the
existing transport measurements. COM6 carried about 93,057 wire B/s in the
921,600-baud packet-size test. Mission 3 also completed two 10-second feature
streams at `speed=1` on each port without packet or feature loss. Its measured
mean lag was 21.6 ms on COM6 and 15.7 ms on COM7 for the default 20 ms hop;
these measurements do not guarantee that every frame meets a strict deadline.
COM7 is native USB CDC and is not clocked by a UART baud value.

### Instructor video demonstration profile

Run [stream_and_save.py](../scripts/stream_and_save.py) on COM6 at 921,600
baud. It makes one continuous 144-second stream from the 144 filtered 8 kHz
int8 clips at scale `S=0.75`, `speed=1.0`, and 320 samples per packet. The
board computes 40 log-mel values with `win=240`, `hop=160`, and `nfft=512`, and
holds the 1,152,000-byte input in PSRAM while it streams. The video should show
the initial `INFO` values, the final board counters and average compute time,
then one `SAVE` operation to LittleFS.

The continuous stream produces 7,199 board feature frames. Of these, 143
windows overlap adjacent clips; the script excludes those windows when it
labels the dataset by `first_sample` and `clip_list()`. The resulting clean
dataset contains 7,056 rows, or 1,176 frames per class. The 1,152,000-byte raw
input fits the 1,441,792-byte LittleFS partition with the measured filesystem
overhead and margin.

The capture command below writes `video_demo_features.csv` and
`video_demo_summary.json` under `docs/demo_summary/`, then exits after `SAVE`.
On the same continuous video, unplug and reconnect the board and run the
separate [verify_flash_after_reboot.py](../scripts/verify_flash_after_reboot.py) command. It
prints `INFO`, calls `dump("flash")`, compares every byte and CRC32 with the
original payload, displays the loss counters and frames per class, and can open
the CSV for the final camera view. The capture script requires
`--clear-flash` explicitly if an existing `/rec.bin` would be erased. If packet,
CRC, sequence, or feature loss occurs, capture stops before using compact
`first_sample` offsets as source labels.

```text
python scripts/stream_and_save.py --port COM6 --baud 921600 --team 24 --clear-flash
```

After the physical power cycle:

```text
python scripts/verify_flash_after_reboot.py --port COM6 --baud 921600 --team 24 --open-dataset
```

The live capture completed at `speed=1.0` in 143,971 ms. The board accepted
3,600/3,600 data packets and 1,152,000/1,152,000 samples, reported zero bad
CRCs, sequence gaps, and UART errors, and sent all 7,199 expected continuous-
stream features. Average compute time was 1,616 μs/frame; the maximum was
1,803 μs. `SAVE` appended 1,152,000 bytes with CRC32 `a640f03c`. After excluding
143 clip-crossing windows, the dataset contains 7,056 rows, or 1,176 per class.
After physical reconnection, the verifier dumped all 1,152,000 bytes. The
board and host CRC32 values both matched `a640f03c`, and the dump matched the
original payload byte for byte. All six classes retained 1,176 rows in the
verified CSV. The capture and reboot verification details are in
[video_demo_summary.json](demo_summary/video_demo_summary.json).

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

Mission 2 verified saved raw audio bytes and CRC after a full power cycle.
Mission 4 verified feature-frame accounting, loss detection, and clip-label
alignment. Mission 5 measured laptop-versus-board feature differences and the
held-out classifier result. Those results support the coursework settings
above; they do not establish deployment or safety-critical performance.

### Principal risk and next gates

The int8 demonstration setting has lower SQNR on `_silence` than on the word
classes. High-speed probes also showed that loss-free delivery does not
guarantee low-latency delivery, so the video uses `speed=1.0`. The capture and
post-power-cycle flash check have passed. The remaining task is to record the
full sequence in one video.
