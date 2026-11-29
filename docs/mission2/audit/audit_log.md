# Mission 2 Audit Log

| Status | Issue or observation | Fix or disposition | Evidence |
|---|---|---|---|
| Resolved plot issue | The narrow regulator-whine peak was difficult to inspect in the full-spectrum plot. | Split the figure into full 48 kHz spectrum, whine-band detail, unfiltered 8 kHz, and filtered 8 kHz panels. | 7,217 Hz source peak and 783 Hz unfiltered alias are visible in the [spectrum plot](../plots/silence_spectra.png). |
| Resolved plot issue | A “3 clipped” annotation on the plot was misleading. | Removed the annotation; clipping counts remain in the CSV and report, which show zero clipped samples for the selected formats. | [Format results](../data/format_selection_results.csv). |
| Resolved code documentation issue | Mission 2 code comments had been removed. | Restored comments explaining quantisation, packing, unpacking, and analysis. | [Mission 2 analysis code](../../../tests/test_audio_analysis.py). |
| Resolved data-integrity risk | A flash save resumed after a 16-clip prefix had already been stored. | Verified the existing prefix byte-for-byte against expected audio before appending the remaining 128 clips. | Final 144-clip flash dump matched expected bytes and CRC before and after power cycling; see [flash results](../data/flash_results.csv). |
| Expected behavior, not a defect | A seeded PSRAM record was no longer available after reset or power loss, while PSRAM was detected again at 8 MiB. | Recorded PSRAM as volatile and distinguished it from LittleFS flash, which persisted. | [PSRAM power-cycle results](../data/psram_power_cycle_results.csv). |
| Resolved organization issue | CSVs and plots were stored beside the report. | Moved CSVs to [`../data/`](../data/) and plots to [`../plots/`](../plots/); updated code and report references. | Shared plot generation completed successfully. |
