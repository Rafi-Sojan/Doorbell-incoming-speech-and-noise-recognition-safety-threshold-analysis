# Mission 4 Data Card

## Dataset and collection

`data/labeled_features.csv` contains 40-band board-computed log-mel frames from team
24's 144 synthetic one-second clips. Each row stores the serial port, clip id,
class label, frame index, board `first_sample`, clip integrity flag, capture
attempt, and feature values. Clips were filtered and resampled to 16 kHz,
quantized to little-endian int16 at scale 1.0, and sent in 320-sample packets.
The board used a 480-sample Hann window, 320-sample hop, 512-point FFT, and
40 mel bands. Each clip was streamed separately at `speed=1`; the capture loop
uses `clip_list()` metadata to label frames, so windows cannot cross clip
boundaries.

## Coverage and quality

There are 24 clips per class. Each clean clip predicts 49 frames, giving 1,176
per class and 7,056 total. The COM7 dataset contains all 7,056 frames. Its first
pass timed out on clip 25 (`off`); a separately logged retry recovered all 49
frames. The final CSV has 7,007 rows from attempt 1 and 49 from attempt 2. COM6
completed all 144 clips on its first pass. Packet, sample, feature, CRC, gap,
and end-reason evidence is in `data/clip_audit.csv` and `data/clip_retry_audit.csv`.

## Limitations and use

After packet loss, `first_sample` is compacted relative to samples received by
the board; windows around a gap can mix nonadjacent source samples. In the
separate skip diagnostic, a global label derived from that offset would mislabel
8 of 241 eligible frames. That diagnostic is excluded from the CSV. This small
synthetic dataset is suitable for coursework on feature extraction and packet
accounting. It is not a deployment benchmark, representative population sample,
or evidence of safety-critical recognition performance. Exclude any rows whose
`clip_loss_free` value is false from model training.
