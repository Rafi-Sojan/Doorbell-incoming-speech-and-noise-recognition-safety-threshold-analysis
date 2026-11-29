# The Doorbell's Ears

Your laptop plays the doorbell's microphone. You stream your team's audio from
Python to the ESP32-S3. The board keeps the recording, turns it into features
as the sound arrives, and sends those features back. You prove that nothing was
lost, build a labelled dataset, and measure how different the board's features
are from the laptop's.

---

## Project Structure

| File | What it is | May you edit it? |
|---|---|---|
| `team_audio.py` | Your team's audio: 144 one-second clips (24 each of `on`, `off`, `stop`, `go`, `_unknown`, `_silence`). | **No** |
| `speech_pool.npz` | The recorded words `team_audio.py` uses (780 recordings, many voices). Keep it in the same folder | **No** |
| `board_link.py` | Talks to the board: `info()`, `stream()`, `save()`, `dump()`, `crc()`. | Yes, you may extend it |
| `doorbell_board_starter/doorbell_board_starter.ino` | The board sketch. Receives, stores in SRAM or PSRAM, computes features, sends them back. | Yes (Mission 2) |
| `doorbell_board_starter/features.h` | The board's feature maths. Correct, but slow. | Yes (Mission 3) |

You write everything else yourself: the quantiser and packer, the NumPy feature
pipeline, the loss accounting, the labelling, the dataset file and the comparison.

---

## Set up

1. Install Python 3.10 or newer, then:
   ```
   pip install numpy pyserial matplotlib
   ```
2. Install the **Arduino IDE** and the board package **esp32 by Espressif Systems, version 3.x**
   (Boards Manager).
3. Open `doorbell_board_starter/doorbell_board_starter.ino`. In **Tools**, set:
   - Board: **ESP32S3 Dev Module**
   - USB CDC On Boot: **Enabled**
   - Leave everything else alone for now. Some of these settings will matter later;
     working out which ones is part of the assignment.
4. Upload. The board has two USB-C ports, marked **USB** and **COM** (or UART). The sketch
   listens on both at once. Plug in both and list them:
   ```
   python board_link.py ports
   ```
5. Check the board answers, on each port:
   ```
   python board_link.py --port <PORT> info
   ```
   A line of memory numbers means you are ready.
6. Check your audio:
   ```
   python team_audio.py <TEAM_NUMBER>
   ```
   It writes `team_NN_preview.wav` with one clip of each class. Listen to it.

---

## Targets

### Mission 1: The pipe (data rate and data type)

Stream with `feat=False, store="none"` so the board only receives.

- [X] Predict the bytes per second of 16 kHz audio as float32, int16 and int8, and what a 115,200 baud UART can carry.
- [X] Measure the speed with `speed=0` on the **COM** port at 115,200, 921,600 and 2,000,000 baud, and on the **USB** port.
- [X] Plot speed against baud for each port and explain the difference between the two ports.
- [X] Fill in the real-time table: for 16 kHz f32/i16/i8 and 8 kHz i16/i8, can each port carry it at `speed=1`?
- [X] Measure the effect of `samples_per_packet` = 8, 64, 320 and 1,024 (each frame carries 13 bytes of header and CRC).
- [X] Work out the bytes per second the board sends back as features.

> **Clues.** A UART sends 10 bits per byte (start, 8 data, stop). One port goes through a USB-to-UART bridge chip; the other is USB built into the ESP32-S3. Look up "USB CDC" and ask what a baud rate means to it. pyserial's `write()` can return before the bytes have left your laptop. The first run of anything is often slower.

### Mission 2: What to send, and where to keep it (sampling, quantisation, storage)

- [X] Write `quantise()` and `pack()` / `unpack()` in NumPy for int16 and int8 with a scale S.
- [X] Plot spectra of a silence clip at 48 kHz and at 8 kHz without the filter. Find where the extra peak comes from and calculate its true frequency.
- [X] Repeat at 8 kHz with `antialias=True`, and explain why the filter must come before sampling.
- [X] Measure SQNR for int16 and int8, on a word clip and on a silence clip. Try a smaller S for int8.
- [X] Choose your sampling rate, format and scale, and justify them.
- [X] Find the longest recording that fits with `store="sram"`, then use `store="psram"`. If PSRAM refuses, find out why first.
- [X] **Code:** finish `cmdSave()` in the sketch so `SAVE` writes the recording to flash with LittleFS.
- [X] Make all 144 clips fit in flash (check `fs_total` in `info()`; find the Tools settings that decide it).
- [X] Unplug, replug, `dump("flash")` and check the CRC against what you sent. The flash dump matched the expected bytes after a full power cycle with CRC `a640f03c`.
- [X] Seed a nonempty PSRAM recording, unplug and replug, then check whether the PSRAM copy survived. The 64-byte sentinel (CRC `ffbae609`) was verified before unplugging and was no longer addressable after reconnect; the board detected PSRAM again.

> **Clues.** A tone at f, sampled at fs, shows up at its distance from the nearest whole multiple of fs. `np.fft.rfft` and `np.fft.rfftfreq` give a spectrum; plot it in dB. SQNR = 10·log10(signal power / error power). Your module is an **N16R8**: look up what the letters mean, and what "OPI" has to do with PSRAM. The Arduino default for this board assumes a 4 MB flash chip.

### Mission 3: Features on the board (windowing, log-mel/MFCC, speed of compute)

**Before Mission 3:** ask an LLM how long a 512-point FFT takes on an ESP32-S3. Log its answer.

- [X] Write `features(x, fs, win, hop, nfft, mels, mfcc)` in NumPy, following the recipe in section 5.
- [X] Plot the log-mel features of one clip of each class.
- [X] Stream 10 s at `speed=1` with features on, using the starter. Read `compute_us` and `lag_s`. Is the board keeping up? Compare what happens on the USB port and on the COM port.
- [X] **Code:** make `features.h` fast enough. Every output must stay within **0.05 dB** of your NumPy version. Record the time per frame before and after.
- [X] Find the fastest `speed` with features off and with features on. Which is the bottleneck: the pipe or the compute?
- [X] Try win 25 ms / hop 10 ms, and 13 MFCCs instead of 40 log-mel values. Report the compute time and the bytes sent back.

> **Clues.** Count how many times the starter calls `cosf` and `sinf` per frame. Look up "twiddle factor table" and "radix-2 FFT". Espressif ships a DSP library for this chip (ESP-DSP); you may use it if you can explain what it does. Compare the board and NumPy on the **same quantised** samples.

### Mission 4: Nothing lost (loss accounting, labelled dataset, data card)

- [X] Predict how many packets, samples and feature frames there will be for all 144 clips.
- [X] Stream all 144 clips at `speed=1`. Check every count: `packets_sent`, `board["frames_ok"]`, `seq_gaps`, `bad_crc`, `samples`, `expected_features` vs received.
- [X] Run again with `skip=(10, 11, 200)`. Show that your accounting finds exactly those three packets, and explain what happens to `first_sample` after the gap.
- [X] **Code:** make sure a lost packet cannot shift the labels of everything after it.
- [X] On the COM port, raise `speed` until data goes missing. Find the fastest zero-loss setting on each port. COM7 lost data at `speed=8`; COM6 stayed loss-free through the tested `speed=32` and unpaced mode, where its UART saturated near 2.84x effective audio speed.
- [X] Label every feature frame using `first_sample` and `clip_list()`. Decide, and explain, what to do with frames that straddle two clips.
- [X] Save the dataset (`.npz` or `.csv`): features, label, clip id and `first_sample` for every frame.
- [X] Write the **data card** (half a page): source, stream settings, frames per class, what was lost and how you know, known problems, and what the data should not be used for.

Mission 4 measurements, evidence, and the data card are in [docs/mission4/mission4_report.md](docs/mission4/mission4_report.md).

> **Clues.** A sequence number tells you a packet is missing; a CRC tells you a packet is damaged. They catch different failures. Think about what happens when the board's receive buffer fills faster than it reads.

### Mission 5: Laptop vs board (domain shift)

- [ ] Compute laptop features from the **original** float32 clips (16 kHz, filter on) and compare them frame by frame with the board's. Report the mean and worst difference in dB, per band and per class.
- [ ] Separate the causes: compare the board with NumPy run on the **same quantised** samples.
- [ ] Repeat for at least two more settings: int8 with S = 1, int8 with a smaller S, and 8 kHz without the filter (compare that one against 8 kHz laptop features from the filtered clips). Show each as a heat map of the difference.
- [ ] Train a nearest-centroid classifier on laptop features (per-clip mean and standard deviation of each band) using two thirds of the clips. Test it on the other third with laptop features, then with board features, for each setting.
- [ ] Choose the setting you would ship, and defend it with your numbers.


> **Clues.** Nearest centroid: average the training vectors of each class, then label each test vector by the closest average. Standardise each dimension with the training set's mean and spread first. Quantisation noise sets a floor under the quietest bands; clipping moves the loudest.

---

## Quick reference

### The feature recipe (board and NumPy must match)
1. **Frame:** frame k = samples `k*hop` to `k*hop + win - 1`, whole frames only. Start with win = 30 ms, hop = 20 ms.
2. **Window:** multiply by `np.hanning(win)`.
3. **Spectrum:** zero-pad to `nfft` (a power of 2, at least `win`), FFT, then `P[k] = |X[k]|^2 / nfft` for k = 0 … nfft/2.
4. **Mel bands:** `mels` triangles with edges evenly spaced on mel = 2595·log10(1 + f/700), from 20 Hz to fs/2.
5. **Log:** `10*log10(max(band, 1e-10))`.
6. **MFCC (optional):** orthonormal DCT-II of the log-mel vector, keeping the first `mfcc` values.

### Quantisation
```
q    = clip(round(x / S * (2**(b-1) - 1)), -2**(b-1), 2**(b-1) - 1)
xhat = q * S / (2**(b-1) - 1)
```
int16: `astype("<i2")`, int8: `astype(np.int8)`, float32: `astype("<f4")`, then `.tobytes()`.

### `team_audio.py`
```python
from team_audio import CLASSES, clip_list, get_clip
clips = clip_list(team)                         # [(clip_id, label), ...] 144 entries
x = get_clip(team, clip_id, fs=16000, antialias=True)   # float32, 1 s, values in -1..1
```
Allowed `fs`: 48000, 24000, 16000, 12000, 8000, 6000, 4000.

### `board_link.py`
```python
from board_link import Board
b = Board("COM5", baud=921600)
b.info()                       # memory, PSRAM, flash and file-system sizes
b.set_baud(2000000)            # COM port only
r = b.stream(payload, fs=16000, fmt="i16", scale=1.0,
             win=480, hop=320, nfft=512, mels=40, mfcc=0,
             feat=True, store="psram", max_bytes=0,
             speed=1.0, samples_per_packet=320, skip=())
b.save()                       # needs your SAVE code in the sketch
data = b.dump("psram")         # or "sram" / "flash"
b.crc("flash")
```
What `stream()` returns:

| Key | Meaning |
|---|---|
| `features` | (frames × mels or mfcc) array, computed **on the board** |
| `first_sample` | index of each frame's first sample, as the board counted it |
| `compute_us` | board time per frame, in microseconds |
| `lag_s` | how late each frame arrived after its last sample was due (only when `speed > 0`) |
| `expected_features`, `lost_features` | how many frames should have come back, and how many did not |
| `packets_sent`, `bytes_sent`, `send_seconds` | the laptop's side of the stream |
| `bad_crc_back` | damaged frames on the way back |
| `board` | the board's own summary: `frames_ok`, `bad_crc`, `seq_gaps`, `dup`, `samples`, `stored`, `store_full`, `features`, `max_us`, `avg_us`, `uart_errors`, `ms` |

`speed=1.0` is real time, `4.0` is four times faster, and `0` is as fast as the link allows.
`feat=False` makes the board only receive and store.

### Wire format
```
laptop -> board : A5 5A | type | seq u32 | len u16 | payload | crc32     type 'D' samples, 'E' end
board -> laptop : B5 5B | type | seq u32 | len u16 | payload | crc32     'F' features, 'S' summary
```
Little-endian. The CRC is `zlib.crc32` over type, seq, len and payload. A frame carries at most 4,096 payload bytes.

---

## When things go wrong

| Problem | Try |
|---|---|
| No port appears | The other USB-C port; a different cable (some carry power only) |
| Upload fails: "Failed to connect" | Hold **BOOT** while the IDE says "Connecting..." |
| `info()` times out | Right port? On COM, does your baud match the board's? Press **RST** |
| `stream()` returns no features | Read `r["board"]["why"]`; a stream with no END stops after 3 s of silence |
| `ERR no psram` | Read the clues in Mission 2. Don't change code until you know why |
| `ERR flash full` / `no filesystem` | Check `fs_total` in `info()` and your Tools settings |
| Board restarts in a loop | Read the serial monitor message before changing anything |
| A result looks impossible | Good: that is the Skeptic's job. Find another explanation and test it |

Still stuck? Ask a teammate, then an LLM (and check what it says), then your instructor.

*Predict honestly. Measure carefully. Explain everything.*

---

## Roles

Builder - Rafi Sojan S
Skeptic - Ram charan
Measurer - John Niranjan
Scribe - Shlok Choudhary
