"""Unit tests for Engine A: ICAO NOTAM Parser & Q-code Decoder."""

from app.engines.parser import parse_notam_text, split_raw_notams


def test_parse_icao_runway_closure():
    raw = (
        "A1234/26 NOTAMN\n"
        "Q) VIDF/QMRLC/IV/NBO/A /000/999/2834N07706E005\n"
        "A) VIDP B) 2611300400 C) 2611301200\n"
        "E) RWY 09/27 CLSD DUE TO WIP."
    )
    parsed = parse_notam_text(raw)
    assert parsed["notam_number"] == "A1234/26"
    assert parsed["notam_type"] == "N"
    assert parsed["location_code"] == "VIDP"
    assert parsed["fir_code"] == "VIDF"
    assert parsed["q_code"] == "QMRLC"
    assert parsed["restriction_type"] == "RUNWAY_CLOSURE"
    assert parsed["affected_facility"] == "RUNWAY_09_27"
    assert parsed["operational_state"] == "CLOSED"
    assert abs(parsed["center_lat"] - 28.56667) < 0.01
    assert abs(parsed["center_lon"] - 77.1) < 0.01
    assert parsed["radius_nm"] == 5.0
    assert parsed["effective_start"].hour == 4
    assert parsed["effective_end"].hour == 12
    assert "runway" in parsed["decoded_text"].lower()


def test_parse_airspace_with_fg_altitudes_and_replacement():
    raw = (
        "B5510/26 NOTAMR B5501/26\n"
        "Q) VABF/QRTCA/IV/BO/W /280/390/2525N07533E030\n"
        "A) VABF B) 2611300530 C) PERM\n"
        "E) TEMPO RESTRICTED AREA TRA-DOKET ACT BTN FL280 AND FL390.\n"
        "F) FL280 G) FL390"
    )
    parsed = parse_notam_text(raw)
    assert parsed["notam_type"] == "R"
    assert parsed["referenced_notam_number"] == "B5501/26"
    assert parsed["is_permanent"] is True
    assert parsed["effective_end"] is None
    assert parsed["lower_altitude_ft"] == 28000
    assert parsed["upper_altitude_ft"] == 39000
    assert parsed["vertical_reference"] == "FL"
    assert parsed["restriction_type"] == "AIRSPACE_RESTRICTION"


def test_split_raw_batch():
    batch = (
        "A1001/26 NOTAMN\nA) VIDP B) 2611300400 C) 2611301000\nE) RWY 09/27 CLSD.\n\n"
        "A1002/26 NOTAMN\nA) VABB B) 2611300400 C) 2611301000\nE) ILS RWY 27 U/S."
    )
    items = split_raw_notams(batch)
    assert len(items) == 2
