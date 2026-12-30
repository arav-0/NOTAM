"""Built-in operational flight & NOTAM scenario presets."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

PRESETS: dict[str, dict[str, Any]] = {
    "vidp_vabb_ai202": {
        "id": "vidp_vabb_ai202",
        "title": "Delhi (VIDP) -> Mumbai (VABB) · AI202",
        "description": "Trunk domestic corridor featuring RWY closure conflict, semantic duplicates, destination ILS outage, TRA-DOKET military airspace, and NOTAMR lifecycle.",
        "flight": {
            "flight_number": "AI202",
            "departure": "VIDP",
            "destination": "VABB",
            "alternate": "VAAH",
            "departure_time": datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc),
            "arrival_time": datetime(2026, 11, 30, 8, 15, tzinfo=timezone.utc),
            "cruise_altitude_ft": 35000,
            "route": ["VIDP", "SAM", "DOKET", "BPL", "BISET", "OPABA", "VABB"],
        },
        "raw_notams": None,  # Loads datasets/sample_real_format_notams.txt
    },
    "vobl_vidp_6e512": {
        "id": "vobl_vidp_6e512",
        "title": "Bengaluru (VOBL) -> Delhi (VIDP) · 6E512",
        "description": "South-North corridor with Bengaluru RWY maintenance, Bhopal VOR outage, high-altitude TRA over Central India, and Delhi PAPI outage.",
        "flight": {
            "flight_number": "6E512",
            "departure": "VOBL",
            "destination": "VIDP",
            "alternate": "VIJP",
            "departure_time": datetime(2026, 11, 30, 7, 30, tzinfo=timezone.utc),
            "arrival_time": datetime(2026, 11, 30, 10, 15, tzinfo=timezone.utc),
            "cruise_altitude_ft": 36000,
            "route": ["VOBL", "BIA", "GULB", "NNP", "BPL", "DOKET", "DPN", "VIDP"],
        },
        "raw_notams": [
            "A3101/26 NOTAMN\nQ) VOMF/QMRLC/IV/NBO/A /000/999/1312N07742E005\nA) VOBL B) 2611300600 C) 2611301200\nE) RWY 09R/27L CLSD DUE TO ASPHALT REPAIR AND WIP.",
            "A3102/26 NOTAMN\nQ) VOMF/QMRLC/IV/NBO/A /000/999/1312N07742E005\nA) VOBL B) 2611300600 C) 2611301200\nE) RUNWAY 09R/27L CLOSED FOR MAINTENANCE WORK IN PROGRESS.",
            "B3103/26 NOTAMN\nQ) VABF/QNVAS/IV/BO/AE/000/999/2317N07720E025\nA) VABP B) 2611300500 C) 2611301400\nE) VOR/DME BPL U/S DUE TO CALIBRATION MAINT.",
            "B3104/26 NOTAMN\nQ) VABF/QRTCA/IV/BO/W /300/400/2105N07902E035\nA) VABF B) 2611300700 C) 2611301100\nE) TEMPO RESTRICTED AREA TRA-NAGPUR ACT BTN FL300 AND FL400 DUE MIL EXER.\nF) FL300 G) FL400",
            "A3105/26 NOTAMN\nQ) VIDF/QLPAS/IV/NBO/A /000/999/2834N07706E005\nA) VIDP B) 2611300600 C) 2611301600\nE) PAPI RWY 29R U/S DUE TO ELECTRICAL FAULT.",
            "A3106/26 NOTAMN\nQ) VIDF/QICAS/I/NBO/A /000/999/2834N07706E005\nA) VIDP B) 2611300800 C) 2611301300\nE) ILS GP RWY 28 U/S; LOC ONLY APPROACH AVBL.",
            "A3107/26 NOTAMN\nQ) VIDF/QOBCE/IV/M/A /000/010/2834N07706E003\nA) VIDP B) 2611300100 C) 2611301800\nE) TEMP CRANE ERECTED 3 NM E OF AD HGT 180FT AGL LGTD.\nF) SFC G) 180FT AGL",
        ],
    },
    "vecc_vomm_uk840": {
        "id": "vecc_vomm_uk840",
        "title": "Kolkata (VECC) -> Chennai (VOMM) · UK840",
        "description": "East Coast Bay of Bengal route featuring Danger Area VE-D42 firing, Visakhapatnam airspace restriction, CPDLC outage, and Chennai runway restriction conflict.",
        "flight": {
            "flight_number": "UK840",
            "departure": "VECC",
            "destination": "VOMM",
            "alternate": "VOBL",
            "departure_time": datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc),
            "arrival_time": datetime(2026, 11, 30, 10, 20, tzinfo=timezone.utc),
            "cruise_altitude_ft": 34000,
            "route": ["VECC", "VEBS", "VOVZ", "VOBZ", "VOMM"],
        },
        "raw_notams": [
            "C4101/26 NOTAMN\nQ) VECF/QRDCA/IV/BO/W /000/380/2015N08549E035\nA) VEBS B) 2611300600 C) 2611301400\nE) DANGER AREA VE-D42 ACT SFC TO FL380 DUE ROCKET FIRING.\nF) SFC G) FL380",
            "C4102/26 NOTAMN\nQ) VECF/QCDAS/IV/B/E /000/999/2239N08827E050\nA) VECF B) 2611300400 C) 2611301600\nE) CPDLC DATA LINK SERVICE U/S IN KOLKATA FIR; USE VHF/HF VOICE.",
            "A4103/26 NOTAMN\nQ) VOMF/QMRLC/IV/NBO/A /000/999/1259N08010E005\nA) VOMM B) 2611300800 C) 2611301300\nE) RWY 07/25 CLSD DUE TO RUBBER REMOVAL.",
            "A4104/26 NOTAMN\nQ) VOMF/QMRLA/IV/NBO/A /000/999/1259N08010E005\nA) VOMM B) 2611300900 C) 2611301200\nE) RWY 07/25 OPEN FOR NORMAL OPS ARR AND DEP.",
            "A4105/26 NOTAMN\nQ) VOMF/QMXLC/IV/NBO/A /000/999/1259N08010E005\nA) VOMM B) 2611300500 C) 2611301500\nE) TWY B CLSD BTN APRON AND RWY 07 DUE TO WIP.",
            "A4106/26 NOTAMN\nQ) VOMF/QRTCA/IV/BO/W /240/360/1743N08313E030\nA) VOVZ B) 2611300700 C) 2611301200\nE) TEMPO RESTRICTED AREA TRA-VIZAG ACT BTN FL240 AND FL360.\nF) FL240 G) FL360",
        ],
    },
    "vabb_omdb_ek501": {
        "id": "vabb_omdb_ek501",
        "title": "Mumbai (VABB) -> Dubai (OMDB) · EK501",
        "description": "International Mumbai–Emirates FIR corridor featuring Arabian Sea airspace exercise, Mumbai TWY lifecycle replacement, and Dubai ILS/runway notices.",
        "flight": {
            "flight_number": "EK501",
            "departure": "VABB",
            "destination": "OMDB",
            "alternate": "OTHH",
            "departure_time": datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc),
            "arrival_time": datetime(2026, 11, 30, 12, 15, tzinfo=timezone.utc),
            "cruise_altitude_ft": 38000,
            "route": ["VABB", "BBB", "APABO", "PARAR", "OMDB"],
        },
        "raw_notams": [
            "A5101/26 NOTAMN\nQ) VABF/QMXLC/IV/NBO/A /000/999/1905N07252E005\nA) VABB B) 2611300600 C) 2611301200\nE) TWY E1 CLSD DUE TO PAVEMENT REPAIR.",
            "A5102/26 NOTAMR A5101/26\nQ) VABF/QMXLC/IV/NBO/A /000/999/1905N07252E005\nA) VABB B) 2611300600 C) 2611301400\nE) TWY E1 CLSD EXTENDED UNTIL 1400 UTC DUE TO PAVEMENT REPAIR.",
            "B5103/26 NOTAMN\nQ) VABF/QRTCA/IV/BO/W /320/410/2224N06430E045\nA) VABF B) 2611300900 C) 2611301300\nE) TEMPO RESTRICTED AREA TRA-ARABIAN ACT BTN FL320 AND FL410 DUE NAVAL EXER.\nF) FL320 G) FL410",
            "A5104/26 NOTAMN\nQ) OMAE/QICAS/I/NBO/A /000/999/2515N05522E005\nA) OMDB B) 2611301000 C) 2611301500\nE) ILS RWY 30L U/S DUE TO CALIBRATION.",
            "A5105/26 NOTAMN\nQ) OMAE/QICAS/I/NBO/A /000/999/2515N05522E005\nA) OMDB B) 2611301000 C) 2611301500\nE) INSTRUMENT LANDING SYSTEM RWY 30L UNSERVICEABLE FOR CALIBRATION.",
            "A5106/26 NOTAMN\nQ) OMAE/QMRLT/IV/NBO/A /000/999/2515N05522E005\nA) OMDB B) 2611300800 C) 2611301600\nE) RWY 12R/30L RESTRICTED TORA REDUCED BY 300M DUE TO WIP.",
        ],
    },
}
