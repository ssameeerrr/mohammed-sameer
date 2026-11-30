Mohammed Sameer
mohammed.sameer@mitwpu.edu.in
https://drive.google.com/file/d/1YRdxyvnEZmkE8cl_C7-A6nNawnorx01J/view?usp=drive_link
Run: python checker.py <pack_dir>

# Ridgeline network quality checker

Python 3.10+ and pandas (free); install once with `python -m pip install pandas`. Run the command above from the repository root, replacing the path with the extracted folder containing stations.csv. The checker writes flags.csv in the invoking directory, never modifies source files, and uses no network services.

## Reading the output
Intervals are inclusive, minute-resolution UTC labels. The clock rollback flag is the explicit exception: it identifies original logger labels and the affected suffix in file order, not all records with those labels. Apply clock correction first, then deduplicate, then apply channel exclusions. Metadata exclusions apply to GPS evidence or spatial interpretation, not automatically to weather. Keep flags retain corroborated weather, but do not override exclusions. No measurements are imputed.

## Checks and rationale
- Cadence: declared station interval and median network start/end; identical duplicates can be removed, conflicting duplicates cannot be resolved safely. Missing rain is never zero.
- Bounds: temperature -60 to 60 C, RH 0–100%, station pressure 250–1100 hPa, wind 0–400 km/h, direction 0–360 (equivalent north endpoints), rain 0–200 mm/interval, irradiance 0–1500 W/m². Broad screening limits are not universal physical maxima. Non-numeric values are missing.
- Temperature spikes: >20 C from both neighbors, neighbors within 5 C; six-hour exact plateaus in continuous records are suspect except natural zero wind/light or saturation endpoints. Humidity near-saturation episodes of at least 36 samples with at least six impossible values are withheld as a whole.
- GPS: XOR checksum, RMC status/date/time/coordinates, GGA fix quality; location discrepancy >1 km in at least three fixes; require rollback and at least three matching GPS offsets before correcting an observed clock suffix. Isolated failed fixes do not establish clock failure.
- Solar: approximate solar elevation from metadata and interval midpoint, flag >50 W/m² below -8 degrees; conservative twilight allowance. Compare bright (>500) versus dark (<10) temperature residuals against peers around documented shield work; >1.5 C change and >100 bright samples trigger conservative withholding.
- Peers: at least two other stations within two coordinate degrees and 600 m elevation difference; median reduces influence of individual errors but does not prove truth. Pressure: >4 hPa abrupt jump and >4 hPa sustained peer-relative shift across three-day windows. Wind: seven-day ratio change to <45% of prior ratio, sustained <50%, with peer speed >3 km/h. No guessed calibration constants.
- Rain: >=5 mm/interval with light >300, RH <65 and peer rain <0.4 suggests stored release; preceding zero-rain days with peer median >=3 mm support blockage. Daily totals >=10 mm with peer median >=8 mm are retained as regional wet events.

## Limitations and future work
Thresholds are engineering heuristics, not validated on an independent pack. Peer channels are not iteratively quality-masked; local weather and terrain may differ. Only one supported persistent clock rollback per station is corrected; multiple changes, isolated GPS offsets, off-grid sampling, GPS coverage gaps, GGA altitude and wind direction calibration need additional handling. Maintenance time zones are unspecified; day-based shield screening uses next UTC day. Wind and blockage boundaries are approximate. Solar model is approximate, not an ephemeris. No reconstruction of blocked rainfall or absolute sensor calibration. No claim of complete quality assurance.
