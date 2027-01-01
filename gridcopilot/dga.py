# Maps transformer fault codes to their descriptions.
FAULTS = {
    "PD": "Partial discharge",
    "T1": "Thermal fault below 300 C",
    "T2": "Thermal fault 300-700 C",
    "T3": "Thermal fault above 700 C",
    "D1": "Low-energy discharge (sparking)",
    "D2": "High-energy discharge (arcing)",
    "DT": "Mix of thermal and electrical faults",
}

#Classifies transformer faults based on three dissolved gas concentrations.
def duval_triangle(ch4_ppm, c2h4_ppm, c2h2_ppm):
    total = ch4_ppm + c2h4_ppm + c2h2_ppm
    if total <= 0:
        return {"error": "All three gases are zero - nothing to diagnose."}
    ch4 = 100 * ch4_ppm / total
    c2h4 = 100 * c2h4_ppm / total
    c2h2 = 100 * c2h2_ppm / total

    if ch4 >= 98:
        zone = "PD"
    elif c2h2 < 4 and c2h4 < 20:
        zone = "T1"
    elif c2h2 < 4 and c2h4 < 50:
        zone = "T2"
    elif c2h2 < 15 and c2h4 >= 50:
        zone = "T3"
    elif c2h2 >= 13 and c2h4 < 23:
        zone = "D1"
    elif (c2h2 >= 13 and c2h4 < 40) or (c2h2 >= 29 and c2h4 >= 40):
        zone = "D2"
    else:
        zone = "DT"
    return {
        "zone": zone,
        "fault": FAULTS[zone],
        "percent": {"CH4": round(ch4, 1), "C2H4": round(c2h4, 1), "C2H2": round(c2h2, 1)},
        "note": "Duval Triangle 1 is only valid when gas levels are above "
                "normal limits. Confirm with a trend of several samples.",
    }


if __name__ == "__main__":
    print(duval_triangle(ch4_ppm=30, c2h4_ppm=40, c2h2_ppm=80))