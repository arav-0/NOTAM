"""Reproducible generator for the 330-NOTAM labelled synthetic evaluation dataset."""

from __future__ import annotations

import json
from pathlib import Path

AIRPORT_SLOTS = [
    ("VIDP", "VIDF", "2834N07706E"),
    ("VABB", "VABF", "1905N07252E"),
    ("VOBL", "VOMF", "1312N07742E"),
    ("VOMM", "VOMF", "1259N08010E"),
    ("VECC", "VECF", "2239N08827E"),
    ("VOHS", "VOMF", "1714N07826E"),
    ("VAAH", "VABF", "2305N07238E"),
    ("VAPO", "VABF", "1835N07355E"),
    ("VIJP", "VIDF", "2649N07549E"),
    ("VABP", "VABF", "2317N07720E"),
]


def _make_icao_notam(
    notam_num: str,
    fir: str,
    q_code: str,
    scope: str,
    low_fl: str,
    high_fl: str,
    coords: str,
    radius: str,
    loc: str,
    e_text: str,
    notam_type: str = "N",
    ref_num: str | None = None,
    f_field: str | None = None,
    g_field: str | None = None,
) -> str:
    header = f"{notam_num} NOTAM{notam_type}" + (f" {ref_num}" if ref_num else "")
    lines = [
        header,
        f"Q) {fir}/{q_code}/IV/NBO/{scope}/{low_fl}/{high_fl}/{coords}{radius}",
        f"A) {loc} B) 2611300400 C) 2611301800",
        f"E) {e_text}",
    ]
    if f_field and g_field:
        lines.append(f"F) {f_field} G) {g_field}")
    return "\n".join(lines)


def generate() -> list[dict]:
    records: list[dict] = []
    idx = 1

    def add_record(
        loc: str,
        fir: str,
        coords: str,
        expected_cat: str,
        q_code: str,
        scope: str,
        facility: str,
        e_text: str,
        low_fl: str = "000",
        high_fl: str = "999",
        radius: str = "005",
        f_field: str | None = None,
        g_field: str | None = None,
        notam_type: str = "N",
        ref_num: str | None = None,
        is_duplicate: bool = False,
        duplicate_type: str | None = None,
        expected_conflict: bool = False,
        nearby_unrelated: bool = False,
    ) -> dict:
        nonlocal idx
        num = f"T{1000 + idx}/26"
        raw = _make_icao_notam(
            num,
            fir,
            q_code,
            scope,
            low_fl,
            high_fl,
            coords,
            radius,
            loc,
            e_text,
            notam_type=notam_type,
            ref_num=ref_num,
            f_field=f_field,
            g_field=g_field,
        )
        rec = {
            "notam_id": f"TEST{idx:03d}",
            "notam_number": num,
            "location": loc,
            "type": expected_cat,
            "raw_text": raw,
            "facility": facility,
            "start_time": "2026-11-30T04:00:00Z",
            "end_time": "2026-11-30T18:00:00Z",
            "lower_altitude_ft": int(low_fl) * 100 if f_field else None,
            "upper_altitude_ft": int(high_fl) * 100 if g_field else None,
            "expected_category": expected_cat,
            "is_duplicate": is_duplicate,
            "duplicate_type": duplicate_type,
            "expected_conflict": expected_conflict,
            "nearby_unrelated": nearby_unrelated,
        }
        records.append(rec)
        idx += 1
        return rec

    # 1. Runway closures (60) - includes 10 exact duplicates (5 pairs), 10 semantic duplicates (5 pairs), 10 conflict pairs (20)
    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        rwy = "09/27" if i % 2 == 0 else "11R/29L"
        e = f"RWY {rwy} CLSD DUE TO ASPHALT RESURFACING AND WIP."
        add_record(loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}", e, is_duplicate=True, duplicate_type="EXACT")
        add_record(loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}", e, is_duplicate=True, duplicate_type="EXACT")

    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i + 5]
        rwy = "14/32"
        add_record(
            loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}",
            f"RWY {rwy} CLSD DUE TO WIP AND MAINT.",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )
        add_record(
            loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}",
            f"RUNWAY {rwy} CLOSED FOR MAINTENANCE WORK IN PROGRESS.",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )

    # 10 conflict pairs (20 notices): RWY closed vs RWY open
    for i in range(10):
        loc, fir, coords = AIRPORT_SLOTS[i]
        rwy = f"{10 + i:02d}/{28 + i:02d}" if i < 8 else "09/27"
        add_record(
            loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}",
            f"RWY {rwy} CLSD FOR FULL LENGTH SURFACE MAINT.",
            expected_conflict=True,
        )
        add_record(
            loc, fir, coords, "RUNWAY_RESTRICTION", "QMRLA", "A ", f"RWY {rwy}",
            f"RWY {rwy} OPEN AND OPERATIONAL FOR ALL SCHEDULED ARR AND DEP.",
            expected_conflict=True,
        )

    # Remaining 20 runway closures (unique)
    for i in range(20):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        rwy = f"{(i % 18) + 1:02d}/{(i % 18) + 19:02d}"
        add_record(
            loc, fir, coords, "RUNWAY_CLOSURE", "QMRLC", "A ", f"RWY {rwy}",
            f"RWY {rwy} CLSD DUE TO RUBBER REMOVAL WORK BATCH {i}.",
        )

    # 2. Taxiway closures (40) - includes 10 exact duplicates (5 pairs) & 10 replacement/cancellation lifecycle
    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        twy = f"A{i+1}"
        e = f"TWY {twy} CLSD BTN APRON AND RWY HOLD POINT DUE TO WIP."
        add_record(loc, fir, coords, "TAXIWAY_CLOSURE", "QMXLC", "A ", f"TWY {twy}", e, is_duplicate=True, duplicate_type="EXACT")
        add_record(loc, fir, coords, "TAXIWAY_CLOSURE", "QMXLC", "A ", f"TWY {twy}", e, is_duplicate=True, duplicate_type="EXACT")

    for i in range(10):
        loc, fir, coords = AIRPORT_SLOTS[i]
        twy = f"B{i+1}"
        base = add_record(loc, fir, coords, "TAXIWAY_CLOSURE", "QMXLC", "A ", f"TWY {twy}", f"TWY {twy} CLSD DUE TO PAVEMENT REPAIR.")
        ntype = "R" if i % 2 == 0 else "C"
        e_msg = f"TWY {twy} CLSD EXTENDED DUE TO PAVEMENT REPAIR." if ntype == "R" else f"TWY {twy} CLOSURE CANCELLED, NORMAL TAXI OPS."
        add_record(loc, fir, coords, "TAXIWAY_CLOSURE", "QMXLC" if ntype == "R" else "QMXCN", "A ", f"TWY {twy}", e_msg, notam_type=ntype, ref_num=base["notam_number"])

    for i in range(10):
        loc, fir, coords = AIRPORT_SLOTS[i]
        twy = f"C{i+1}"
        add_record(loc, fir, coords, "TAXIWAY_CLOSURE", "QMXLC", "A ", f"TWY {twy}", f"TWY {twy} CLSD FOR JOINT SEALING WORK {i}.")

    # 3. Airspace restrictions (60) - includes 10 semantic duplicates (5 pairs), 10 conflict pairs (5 pairs = 10), 15 nearby unrelated, 25 unique
    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        zone = f"TRA-10{i}"
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QRTCA", "W ", zone,
            f"TEMPO RESTRICTED AREA {zone} ACT BTN FL240 AND FL360 DUE MIL EXER.",
            low_fl="240", high_fl="360", radius="025", f_field="FL240", g_field="FL360",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QRTCA", "W ", zone,
            f"MILITARY EXERCISE ACTIVE IN TEMPORARY RESERVED AIRSPACE {zone} FL240 TO FL360.",
            low_fl="240", high_fl="360", radius="025", f_field="FL240", g_field="FL360",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )

    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i + 5]
        zone = f"TRA-20{i}"
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QRTCA", "W ", zone,
            f"AIRSPACE {zone} ACTIVATED BTN FL180 AND FL320 FOR AIR DEFENSE EXER.",
            low_fl="180", high_fl="320", radius="020", f_field="FL180", g_field="FL320",
            expected_conflict=True,
        )
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QRTCD", "W ", zone,
            f"AIRSPACE {zone} DEACTIVATED, AREA AVAILABLE FOR CIVIL ATS OPS.",
            low_fl="180", high_fl="320", radius="020", f_field="FL180", g_field="FL320",
            expected_conflict=True,
        )

    for i in range(15):
        # Nearby geographically, but low altitude or offset
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QWPCA", "W ", f"PARA-ZONE-{i}",
            f"PARACHUTE JUMPING EXER IN ZONE-{i} SFC TO 5000FT AGL.",
            low_fl="000", high_fl="050", radius="003", f_field="SFC", g_field="5000FT AGL",
            nearby_unrelated=True,
        )

    for i in range(25):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "AIRSPACE_RESTRICTION", "QRDCA", "W ", f"DANGER-D{i+10}",
            f"DANGER AREA D{i+10} ACT FOR ROCKET FIRING SFC TO FL150.",
            low_fl="000", high_fl="150", radius="015", f_field="SFC", g_field="FL150",
        )

    # 4. Navigation outages (50) - includes 10 exact duplicates (5 pairs), 10 semantic duplicates (5 pairs), 10 lifecycle R/C, 20 unique
    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        e = f"ILS RWY {10+i:02d} U/S DUE TO CALIBRATION MAINT."
        add_record(loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QICAS", "A ", f"ILS {10+i:02d}", e, is_duplicate=True, duplicate_type="EXACT")
        add_record(loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QICAS", "A ", f"ILS {10+i:02d}", e, is_duplicate=True, duplicate_type="EXACT")

    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i + 5]
        add_record(
            loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QNVAS", "AE", f"VOR {loc}",
            f"VOR {loc} UNSERVICEABLE FOR SCHEDULED MAINT.",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )
        add_record(
            loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QNVAS", "AE", f"VOR {loc}",
            f"VHF OMNIDIRECTIONAL RANGE {loc} OUT OF SERVICE DUE TO MAINTENANCE.",
            is_duplicate=True, duplicate_type="SEMANTIC",
        )

    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        base = add_record(loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QNDAS", "AE", f"DME {i+1}", f"DME CH{20+i}X U/S DUE TO POWER SUPPLY FAULT.")
        add_record(loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QNDAS", "AE", f"DME {i+1}", f"DME CH{20+i}X U/S EXTENDED UNTIL REPAIR.", notam_type="R", ref_num=base["notam_number"])

    for i in range(20):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "NAVIGATION_AID_UNSERVICEABLE", "QIGAS", "A ", f"GP RWY {27 - (i % 3):02d}",
            f"ILS GP RWY {27 - (i % 3):02d} U/S; LOC ONLY APPROACH AVBL CASE {i}.",
        )

    # 5. Communication outages (30) - includes 10 lifecycle R/C, 20 unique
    for i in range(5):
        loc, fir, coords = AIRPORT_SLOTS[i]
        base = add_record(loc, fir, coords, "COMMUNICATION_OUTAGE", "QCAAS", "AE", "VHF FREQ", f"APP VHF FREQ 121.{i+1}5 MHZ U/S.")
        add_record(loc, fir, coords, "COMMUNICATION_OUTAGE", "QCACN", "AE", "VHF FREQ", f"APP VHF FREQ 121.{i+1}5 MHZ RESTORED.", notam_type="C", ref_num=base["notam_number"])

    for i in range(20):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "COMMUNICATION_OUTAGE", "QCDAS", "E ", "CPDLC",
            f"CPDLC DATA LINK SERVICE INTERMITTENT IN SECTOR {i+1}; USE HF/VHF VOICE.",
        )

    # 6. Temporary obstacles (30) - includes 15 nearby unrelated
    for i in range(15):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "TEMPORARY_OBSTACLE", "QOBCE", "A ", f"CRANE C{i+1}",
            f"TEMP CRANE C{i+1} ERECTED 4 NM NE OF AD HGT {160 + i}FT AGL LGTD.",
            low_fl="000", high_fl="010", radius="002", f_field="SFC", g_field=f"{160 + i}FT AGL",
            nearby_unrelated=True,
        )
    for i in range(15):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "TEMPORARY_OBSTACLE", "QOBCE", "A ", "MAST",
            f"TEMP UNLGTD MAST 220FT AGL ERECTED IN APCH SECTOR RWY 27 OBJ {i}.",
            low_fl="000", high_fl="015", radius="003", f_field="SFC", g_field="220FT AGL",
        )

    # 7. Airport lighting (30)
    for i in range(30):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "LIGHTING_UNSERVICEABLE", "QLPAS", "A ", "PAPI",
            f"PAPI RWY {9 + (i % 18):02d} U/S DUE TO ELECTRICAL FAULT LGT {i}.",
        )

    # 8. Other notices (30)
    for i in range(30):
        loc, fir, coords = AIRPORT_SLOTS[i % len(AIRPORT_SLOTS)]
        add_record(
            loc, fir, coords, "OTHER", "QFUAU", "A ", "FUEL",
            f"JET A1 FUEL SUPPLY RESTRICTED TO SCHEDULED OPS ONLY ITEM {i}.",
        )

    assert len(records) == 330, f"Expected 330 records, got {len(records)}"
    return records


if __name__ == "__main__":
    data = generate()
    out_path = Path(__file__).resolve().parent / "synthetic_notams_330.json"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Generated {len(data)} synthetic NOTAM records -> {out_path}")
