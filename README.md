# East Galway Oral History & Military Archives (1982) — v6

Interactive Streamlit archive for the New Year's Day 1982 oral history recording of **Pat Mannion (b. 1893, age 88)** in Annaghmore West, Moylough, Co. Galway.

## What's New in v6
- **Horizontal Scrolling Timeline Synced with Map**: Touch-friendly horizontal timeline cards paired with a chronological scrubber (`1829`–`1923`) that focuses the East Galway map and audio cue point automatically.
- **Era-Accurate Imagery & Brief Content Descriptions**: Updated Wikimedia Commons references for Ahascragh, Athenry, Ballygar, Moylough, Mountbellew, Tuam, 1888 battering-ram evictions, 1916/1921 medals, Irish Volunteer green uniforms & puttees, Black and Tans, 1922 National Army soldiers, double-barreled shotguns, SMLE .303 Lee-Enfields, .455 Webley revolvers, and Vickers machine guns—each labeled with its exact era and a concise visual description.

## Launch
```bash
cd ~/east-galway-archive
rm -rf ref_images/*
source venv/bin/activate
streamlit run app.py --server.address 127.0.0.1
```
