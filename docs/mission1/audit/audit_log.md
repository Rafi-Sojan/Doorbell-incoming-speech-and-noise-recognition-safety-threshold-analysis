# Mission 1 Audit Log

| Status | Issue or observation | Fix or disposition | Evidence |
|---|---|---|---|
| Resolved setup | USB CDC and COM/UART connectors were confused during setup; firmware upload also required bootloader mode. | Clarified the BOOT/RST sequence and connector roles. COM6 is CH343 USB-to-UART; COM7 is native USB CDC. | Board information and stream probes succeeded on the intended ports. |
| Measured limitation | COM7 timed out at `speed=0` with 320-sample packets and returned no data frames. | Used 1,024-sample packets for the repeated burst comparison; all 16 packets of the 32,000-byte payload arrived in 144 ms. Paced `speed=1` was used for format comparisons. Root cause was not isolated. | [Mission 1 report](../mission1_report.md); [throughput trials](../data/throughput_trials.csv). |
| Resolved presentation issue | The throughput plot did not identify the COM port numbers. | Added COM6 and COM7 plus interface names to the plot and report. | [Mission 1 plots](../plots/). |
| Documented measurement caveat | Some COM rates appear about 0.35% above the theoretical 8N1 payload ceiling. | Kept measured values and explained whole-millisecond board timer resolution as the likely source of the small apparent excess. | [Mission 1 analysis](../mission1_report.md). |
| Resolved documentation issue | The log had a preliminary “before Mission 1” heading and a date. | Removed both and formalized the document as a Mission 1 report. | [Mission 1 report](../mission1_report.md). |
| Resolved organization issue | CSVs and plots were stored beside the report. | Moved CSVs to [`../data/`](../data/) and plots to [`../plots/`](../plots/); updated references and regenerated the plots. | Shared plot generation completed successfully. |
