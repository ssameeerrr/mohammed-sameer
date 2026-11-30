# Audit notes (derived evidence, no source files)

All eight station CSVs and NMEA files inspected. Weather columns have 48,314 rows total and no blank values; expected 48,384. S01–S07 each 6,048 rows; S08 5,978. S06 has 36 duplicated logger labels before clock repair; S08 has 144 identical duplicated labels and 214 missing intervals. All stations span 1 Mar–11 Apr after S06 repair. No deep-night irradiance flags under the conservative solar rule. All weather columns screened for bounds; no additional direction, wind, pressure, rain or irradiance bounds violations.

## Station metadata and maintenance correlation
| ID | Latitude | Longitude | Elevation m | Installed | Evidence |
|---|---:|---:|---:|---|---|
| S01 |39.8946|-105.5649|2913|2023-06-10|Snow cleared Mar 2; inaccessible Mar 31; weather plausible, min -18.7 C, 683.5 hPa, max wind 60.4 km/h.|
| S02 |40.0352|-105.2308|1623|2022-09-01|Mar 21 uncalibrated board; 836.0 to 842.5 hPa at 17:10–17:20; peer residual +6.5 hPa change.|
| S03 |40.1757|-105.1472|1523|2022-09-01|Mar 6 shield cleaned; Apr 9 routine check; four spikes and 481 constant samples, see flags.|
| S04 |39.754|-105.146|1763|2023-04-15|Mar 15 repaint, bright/dark residual -0.2 to +1.8 C; Apr 2 blocked funnel cleaned; 11.0, 11.2, 11.2 mm at 16:10, 16:20, 16:30, RH 30,32,28%, GHI 644,647,662. Last previous positive rain Mar 23 05:50.|
| S05 |39.57|-104.8957|1644|2024-02-20|Mar 10 humidity complaint; 506 sample episode, 451 >100%; GPS latitude near 39.754 differs by 20.4 km.|
| S06 |39.4025|-104.9171|1891|2023-08-05|Mar 24 battery/reboot; rollback from 16:00 to 10:10 logger time, 435 valid fixes support +360 min.|
| S07 |40.5975|-105.0212|1525|2022-11-12|Mar 26 replacement anemometer; seven-day peer ratios 1.14 to 0.24, boundary approximate.|
| S08 |40.3866|-104.7042|1437|2024-05-30|Mar 17 SIM top-up, gap Mar 16 14:00–Mar 18 01:30; Apr 5 repeated day identical.|

Every station declares 10-minute sampling. GPS checksum failures by station S01–S08: 4,30,3,4,1,3,2,8; valid-checksum RMC void statuses: 14,17,13,25,25,18,24,20 respectively. GGA quality also checked by checker. Exact flagged minutes appear in flags.csv (consecutive hourly failures grouped). S06 offset confirmed from GPS, other valid RMC offsets approximately zero minutes. S05 location discrepancy persists from start to end of GPS coverage; no basis to overwrite metadata. GPS cadence is nominally hourly, with GGA additional sentences; detailed gap/altitude checks not implemented. Maintenance notes are not independently verified and their time zone is unspecified.

Regional wet events retained by peer rule appear explicitly in flags.csv; 29 March totals include S02 21.2 mm, S03 18.6, S05 13.0, S07 18.4 and S08 13.8. S04 zero rain then is suspect. S01 high-altitude pressure cannot be compared directly against lowland stations. A high sunlight value alone is not proof of no precipitation.
