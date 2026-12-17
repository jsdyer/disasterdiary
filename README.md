# [Disaster Diary](https://coolcode.ca/disasterdiary/)

Explore Canadian natural disaster records from 1900 through 2022 by place, event type and decade. See recorded impacts, open the government account, save a CSV of matched entries and share a link to one event. By Jeffrey Dyer.

<!-- coolcode:guide -->
Try Fiona for a dated account of the storm, then open the Charlottetown tide gauge at its peak or check temperatures at Halifax airport. Select Manitoba and Flood, then choose the 1990s bar to find the Red River flood.
<!-- /coolcode:guide -->

The browser reads the bundled edition. Searches and CSV exports stay on the device. A copied link contains only a database ID, for example [Fiona](https://coolcode.ca/disasterdiary/#event=1587). Selecting a related tool passes the linked event information. Shared CoolCode navigation and page metrics load on the deployed page. No credentials or paid APIs are required.

## What is counted

[Public Safety Canada’s Canadian Disaster Database](https://open.canada.ca/data/en/dataset/1c3d15f9-9cfa-4010-8462-0d67e493d9b9) selects significant events. This historical edition uses the English workbook CDD_Extract_2022_EN, published February 10, 2026 and downloaded December 17, 2026. The [status file](web/data-status.json) records publication, retrieval, coverage and digests separately. The first and last dates refer to recorded starts.

- 1,490 worksheet rows below the heading include one blank continuation merged across all 25 columns with the row above. This yields 1,489 distinct EVENT_ID values. We exclude 392 Technology incidents, 44 Conflict incidents and five Natural events labelled only IN in the province field. The remaining 1,048 Natural records cover 19 types including biological events.
- One database entry counts once, including entries that name several provinces. Two IDs may cover parts of the same event. Sorting uses recorded start date and ID. Province filters use the official codes in the worksheet, even where a place label differs. Search includes place text, province names and codes, start dates, IDs, type names and selected notes. It does not search the original full narratives.
- Dates may be approximate, including January 1 for year-only accounts. Record 1384 has a 1941 start and a 1914 end. The end stays blank. Record 1550 keeps the workbook’s June 20 start with a note about the June 30 date in the account.
- The importer copies DEAD, INJURED (including infections), EVACUATED and TOTAL_COST. Dashes and empty CSV fields indicate missing values. Zero means the source recorded zero. Some figures are estimates and categories can overlap. Costs use historical CAD without adjustment or component sums. Payments and losses may take years to settle and reporting varies by jurisdiction and period. Avoid comparisons of severity, frequency or trends based on this archive alone.
- Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). We extract factual fields and write selected notes independently. The full accounts stay with Public Safety Canada. Their current pages can differ from the pinned workbook.

## Related measurements

The edition has 32 event links to named Atlantic tracks in [Storm Tracks](https://coolcode.ca/stormtracks/). Each selection uses a reviewed NOAA IBTrACS identifier, name and event date. Two records also link to time-specific Canadian Hydrographic Service gauge readings in the [Fiona and Dorian archive](https://coolcode.ca/stormtracks/events/). The displayed peak is the largest observed water level minus predicted tide at the stated station in its 48-hour window. It does not measure flood depth. Gauge times are UTC.

[Weather Archive](https://coolcode.ca/weatherarchive/) opens Environment and Climate Change Canada daily temperature records for Halifax airport station 8202250 or 8202251 over selected storm dates. These are local observations for one site. [Warning Replay](https://coolcode.ca/warningreplay/) starts Canadian coverage in November 2026, so there is no overlapping warning history. See [Environment Canada](https://weather.gc.ca/) for current warnings.

## Expand or customize

1. Edit [web/config.json](web/config.json). Add an entry to `notes` keyed by EVENT_ID with the exact ISO `date` from the record’s start and a short `title`. Optional `summary` and `timeline` fields carry independently written notes. Add the numeric ID to `featured` to make it a shortcut. The first featured ID opens by default. Adjust `pageSize` between 1 and 100. The filters and counts always use the full dataset.
2. To reproduce this edition, run `python3 scripts/import_cdd.py` or `python3 scripts/import_cdd.py --input /path/to/original.xlsx`. The importer verifies the reviewed workbook digest before parsing. It checks column coordinates, headings, merged cells, uniqueness, exclusions, dates, impact values, totals by decade and type, and output digest before installing. The static build and tests work without downloading the workbook.
3. To verify links, run `python3 scripts/check_connections.py` or add `--directory /path/to/stormtracks/data` for local tracks.json and harbours.json. It checks the storm identity, date window and selected station peak, pairing count and time. If a match changes, check the original publications before revising the note.
4. To add a future edition, preserve the prior data, config and lock at a tagged commit before changing the source. Review the publisher’s release, licence and coverage. Compare old and new files by EVENT_ID, inspecting missing IDs, altered dates, changed impacts, duplicates and changed province sets. Update [scripts/edition.json](scripts/edition.json) with the reviewed workbook identity, expected counts and any documented exceptions. Review the transformed rows independently before recording their output digest. Recheck all linked events, coverage text, metadata, tests and hub entry. This is a fixed reference edition with no scheduled collector.
5. Run the checks below with Python 3.12 and Node.js 24. Open the local preview at http://localhost:8000/ in a browser. Once reviewed, commit the source, checks and generated web data to main. GitHub Actions checks, builds and deploys the Pages artifact. Verify the live links, catalogue, search and source note. Keep dist/ and the original workbook out of version control.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```
