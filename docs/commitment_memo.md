# Client Commitment Memo - The Doorbell's Ears

**To:** Client  
**Subject:** Proposed audio acquisition and board-processing configuration  
**Status:** Provisional; Missions 2-5 validation remains outstanding

This memo records the current design proposal using measured Mission 1 evidence. Items dependent on later mission measurements are identified as pending and are not presented as verified commitments.

### Audio acquisition and quantization

The proposed input is mono 16 kHz PCM, antialias filtering enabled, int16 samples, and scale S = 1.0. The scale is fixed before operation from the calibrated microphone and ADC full-scale range. The doorbell will not select it by listening to the current clip or adapt it after speech begins. Mission 2 must verify clipping and SQNR on speech and silence before the scale is finalized.

### Port, speed, and real-time margin

Use **COM6**, the CH343 USB-to-UART bridge, at 921,600 baud, speed=1, and 320 samples per packet. At 16 kHz int16, audio requires 32,000 B/s. Fifty packets per second add about 650 B/s of framing, for about 32,650 B/s total. COM6 carried about 93,057 wire B/s in the matching packet-size test, or 2.85 times the real-time requirement, leaving about 65% of that measured capacity unused. The two-second real-time test passed with the exact sample count and no reported CRC errors, sequence gaps, or UART errors. COM7 is the ESP32-S3 native USB CDC port; it is not baud-clocked.

### Recording and storage

The intended recording location is LittleFS on the board's flash. Current board information reports a 16 MB flash chip, a filesystem allocation of 1,441,792 B, and PSRAM size 0 B. The 144 one-second clips require 4,608,000 B as raw 16 kHz int16 samples, before file overhead. The current allocation is short by 3,166,208 B even before metadata. Current Tools settings are ESP32S3 Dev Module and USB CDC On Boot enabled, with other settings left at setup defaults. Mission 2 must select a larger filesystem partition, verify the final Tools settings and remaining capacity, and complete the starter's SAVE implementation before flash persistence is promised.

### Feature processing and return bandwidth

The proposed settings are win=480, hop=320, nfft=512, and 40 log-mel outputs. The 20 ms hop sets a real-time compute budget of 20,000 us per frame. The calculated steady feature return is 9,050 B/s on either active link, COM6 or COM7, including metadata and framing. Board compute_us has not been measured with features enabled; Mission 3 must confirm that it meets the budget.

### Data integrity and laptop comparison

Mission 1 test streams arrived with exact expected sample counts and no reported CRC errors, sequence gaps, or UART errors. One COM7 speed=0 attempt with 320-sample packets timed out without data frames and is excluded from the throughput result. The all-144-clip loss check is pending Mission 4. Laptop-versus-board feature differences are pending Mission 5; they could affect classifier accuracy, so shipment should wait until their size and impact are measured.

### Principal risk

The current filesystem allocation is too small for the complete recording, and the starter SAVE command is unfinished. Until Mission 2 changes and verifies both, the recording cannot be promised to survive a power cut.
