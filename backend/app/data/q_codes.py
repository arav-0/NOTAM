"""ICAO Q-code subject and condition decoding tables with category mapping."""

from __future__ import annotations

Q_SUBJECTS: dict[str, tuple[str, str]] = {
    # (Description, Default Category)
    "MR": ("Runway", "RUNWAY_RESTRICTION"),
    "MT": ("Threshold", "RUNWAY_RESTRICTION"),
    "MW": ("Strip / runway shoulder", "RUNWAY_RESTRICTION"),
    "MD": ("Declared distances", "RUNWAY_RESTRICTION"),
    "MX": ("Taxiway", "TAXIWAY_CLOSURE"),
    "MY": ("Rapid exit taxiway", "TAXIWAY_CLOSURE"),
    "MK": ("Parking area / apron", "TAXIWAY_CLOSURE"),
    "MN": ("Apron", "TAXIWAY_CLOSURE"),
    "FA": ("Aerodrome", "AIRPORT_CLOSURE"),
    "FF": ("Fire fighting and rescue", "AIRPORT_CLOSURE"),
    "FU": ("Fuel availability", "OTHER"),
    "LR": ("Runway lighting", "LIGHTING_UNSERVICEABLE"),
    "LA": ("Approach lighting system", "LIGHTING_UNSERVICEABLE"),
    "LB": ("Aerodrome beacon", "LIGHTING_UNSERVICEABLE"),
    "LC": ("Runway centre line lights", "LIGHTING_UNSERVICEABLE"),
    "LD": ("Landing direction indicator lights", "LIGHTING_UNSERVICEABLE"),
    "LE": ("Runway edge lights", "LIGHTING_UNSERVICEABLE"),
    "LI": ("Runway end identifier lights", "LIGHTING_UNSERVICEABLE"),
    "LP": ("PAPI / VASI", "LIGHTING_UNSERVICEABLE"),
    "LT": ("Threshold lights", "LIGHTING_UNSERVICEABLE"),
    "LX": ("Taxiway centre line lights", "LIGHTING_UNSERVICEABLE"),
    "LY": ("Taxiway edge lights", "LIGHTING_UNSERVICEABLE"),
    "IC": ("Instrument landing system (ILS)", "NAVIGATION_AID_UNSERVICEABLE"),
    "ID": ("DME associated with ILS", "NAVIGATION_AID_UNSERVICEABLE"),
    "IG": ("Glide path (ILS)", "NAVIGATION_AID_UNSERVICEABLE"),
    "IL": ("Localizer (ILS)", "NAVIGATION_AID_UNSERVICEABLE"),
    "IM": ("Middle marker (ILS)", "NAVIGATION_AID_UNSERVICEABLE"),
    "IO": ("Outer marker (ILS)", "NAVIGATION_AID_UNSERVICEABLE"),
    "IS": ("ILS Category", "NAVIGATION_AID_UNSERVICEABLE"),
    "NA": ("All radio navigation facilities", "NAVIGATION_AID_UNSERVICEABLE"),
    "NB": ("NDB", "NAVIGATION_AID_UNSERVICEABLE"),
    "ND": ("DME", "NAVIGATION_AID_UNSERVICEABLE"),
    "NM": ("VOR/DME", "NAVIGATION_AID_UNSERVICEABLE"),
    "NV": ("VOR", "NAVIGATION_AID_UNSERVICEABLE"),
    "NT": ("TACAN", "NAVIGATION_AID_UNSERVICEABLE"),
    "CA": ("Air/ground communication facility", "COMMUNICATION_OUTAGE"),
    "CB": ("ADS-B", "COMMUNICATION_OUTAGE"),
    "CC": ("SSR", "COMMUNICATION_OUTAGE"),
    "CD": ("CPDLC", "COMMUNICATION_OUTAGE"),
    "CE": ("En-route surveillance radar", "COMMUNICATION_OUTAGE"),
    "CG": ("Ground controlled approach (GCA)", "COMMUNICATION_OUTAGE"),
    "CL": ("SELCAL", "COMMUNICATION_OUTAGE"),
    "CM": ("Surface movement radar", "COMMUNICATION_OUTAGE"),
    "CP": ("Precision approach radar", "COMMUNICATION_OUTAGE"),
    "CR": ("Surveillance radar element", "COMMUNICATION_OUTAGE"),
    "CS": ("Secondary surveillance radar", "COMMUNICATION_OUTAGE"),
    "RA": ("Airspace reservation", "AIRSPACE_RESTRICTION"),
    "RD": ("Danger area", "AIRSPACE_RESTRICTION"),
    "RM": ("Military operating area", "AIRSPACE_RESTRICTION"),
    "RO": ("Overflying of", "AIRSPACE_RESTRICTION"),
    "RP": ("Prohibited area", "AIRSPACE_RESTRICTION"),
    "RR": ("Restricted area", "AIRSPACE_RESTRICTION"),
    "RT": ("Temporary restricted area (TRA)", "AIRSPACE_RESTRICTION"),
    "AA": ("Minimum altitude", "AIRSPACE_RESTRICTION"),
    "AC": ("Class B, C, D, or E surface area", "AIRSPACE_RESTRICTION"),
    "AE": ("Control area (CTA)", "AIRSPACE_RESTRICTION"),
    "AF": ("Flight information region (FIR)", "AIRSPACE_RESTRICTION"),
    "AR": ("ATS route", "AIRSPACE_RESTRICTION"),
    "AT": ("Terminal control area (TMA)", "AIRSPACE_RESTRICTION"),
    "AZ": ("Aerodrome traffic zone (ATZ)", "AIRSPACE_RESTRICTION"),
    "OB": ("Obstacle", "TEMPORARY_OBSTACLE"),
    "OL": ("Obstacle lights", "TEMPORARY_OBSTACLE"),
    "PA": ("Standard instrument arrival (STAR)", "AIRSPACE_RESTRICTION"),
    "PD": ("Standard instrument departure (SID)", "AIRSPACE_RESTRICTION"),
    "PI": ("Instrument approach procedure", "AIRSPACE_RESTRICTION"),
    "WM": ("Missile, gun, or rocket firing", "AIRSPACE_RESTRICTION"),
    "WP": ("Parachute jumping / paragliding", "AIRSPACE_RESTRICTION"),
    "WU": ("Unmanned aircraft (UAS/Drone)", "AIRSPACE_RESTRICTION"),
    "WZ": ("Model flying / fireworks / laser", "AIRSPACE_RESTRICTION"),
}

Q_CONDITIONS: dict[str, tuple[str, str]] = {
    # (Description, Operational State)
    "LC": ("Closed", "CLOSED"),
    "LL": ("Usable for length of ... and width of ...", "RESTRICTED"),
    "LN": ("Closed to all night operations", "RESTRICTED"),
    "LP": ("Prohibited to", "RESTRICTED"),
    "LR": ("Aircraft restricted to runways and taxiways", "RESTRICTED"),
    "LS": ("Subject to interruption", "RESTRICTED"),
    "LT": ("Limited to", "RESTRICTED"),
    "LV": ("Closed to VFR operations", "RESTRICTED"),
    "LW": ("Will take place", "ACTIVE"),
    "LX": ("Operating but caution advised", "CAUTION"),
    "AS": ("Unserviceable", "UNSERVICEABLE"),
    "AU": ("Not available", "UNAVAILABLE"),
    "AW": ("Completely withdrawn", "UNAVAILABLE"),
    "AC": ("Withdrawn for maintenance", "UNSERVICEABLE"),
    "AD": ("Available for daylight operation", "RESTRICTED"),
    "AG": ("Operating but ground checked only, awaiting flight check", "CAUTION"),
    "AH": ("Hours of service are now", "SCHEDULE_CHANGED"),
    "AK": ("Resumed normal operations", "OPEN"),
    "AL": ("Operative subject to previously published limitations", "RESTRICTED"),
    "AM": ("Military operations only", "RESTRICTED"),
    "AN": ("Available for night operation", "OPEN"),
    "AO": ("Operational", "OPEN"),
    "AP": ("Available, prior permission required", "PPR"),
    "AR": ("Available on request", "ON_REQUEST"),
    "AT": ("Completely withdrawn", "UNAVAILABLE"),
    "CA": ("Activated", "ACTIVE"),
    "CC": ("Completed", "COMPLETED"),
    "CD": ("Deactivated", "DEACTIVATED"),
    "CE": ("Erected", "ERECTED"),
    "CH": ("Changed", "CHANGED"),
    "CN": ("Cancelled", "CANCELLED"),
    "CS": ("Installed", "INSTALLED"),
    "CT": ("On test, do not use", "ON_TEST"),
    "HW": ("Work in progress", "WIP"),
    "HV": ("Work completed", "COMPLETED"),
    "XX": ("Plain language / other", "OTHER"),
}


def decode_q_code(q_code: str | None) -> dict[str, str]:
    """Decode a 5-letter ICAO Q-code (e.g., QMRLC) into subject, condition, category, and state."""
    if not q_code:
        return {
            "subject_desc": "Unknown",
            "condition_desc": "Unknown",
            "category": "OTHER",
            "operational_state": "UNKNOWN",
            "meaning": "No Q-code provided",
        }
    code = q_code.strip().upper()
    if code.startswith("Q") and len(code) >= 5:
        subj = code[1:3]
        cond = code[3:5]
    elif len(code) == 4:
        subj = code[0:2]
        cond = code[2:4]
    else:
        return {
            "subject_desc": "Unknown",
            "condition_desc": "Unknown",
            "category": "OTHER",
            "operational_state": "UNKNOWN",
            "meaning": f"Unrecognized Q-code {code}",
        }

    subj_desc, category = Q_SUBJECTS.get(subj, (f"Subject {subj}", "OTHER"))
    cond_desc, op_state = Q_CONDITIONS.get(cond, (f"Condition {cond}", "UNKNOWN"))

    # Refine category when subject is Runway/Airport and condition is Closed
    if subj == "MR" and cond == "LC":
        category = "RUNWAY_CLOSURE"
    elif subj == "MR" and cond in {"LL", "LT", "LR", "LS", "LW", "HW", "LX", "AL", "LN"}:
        category = "RUNWAY_RESTRICTION"
    elif subj == "FA" and cond in {"LC", "AU", "AW"}:
        category = "AIRPORT_CLOSURE"
    elif subj in {"MX", "MY", "MK", "MN"} and cond in {"LC", "HW", "LP", "LT"}:
        category = "TAXIWAY_CLOSURE"

    return {
        "subject_desc": subj_desc,
        "condition_desc": cond_desc,
        "category": category,
        "operational_state": op_state,
        "meaning": f"{subj_desc}: {cond_desc}",
    }
