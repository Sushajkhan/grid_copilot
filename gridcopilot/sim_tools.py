import re
import pandapower as pp
import pandapower.topology as top

from gridcopilot.network import create_network

V_MIN_PU = 0.95        # under-voltage limit used for reporting
OVERLOAD_PCT = 100.0   # loading above this is an overload



#Finds a line, transformer, or circuit breaker using its human-readable name.
def _find(net, name):
    text = name.strip().lower()
    nums = [int(n) for n in re.findall(r"\d+", text)]
    if text.startswith("cb") or "breaker" in text:
        if len(nums) != 3:
            raise ValueError(f"Breaker name must look like 'CB 4-14 @ Bus 4', got '{name}'")
        a, b, at = nums
        for idx, row in net.switch.iterrows():
            ln = net.line.loc[row.element]
            if {ln.from_bus + 1, ln.to_bus + 1} == {a, b} and row.bus + 1 == at:
                return "switch", idx
        raise ValueError(f"No breaker called '{name}'")
    if len(nums) != 2:
        raise ValueError(f"Name must contain two bus numbers, e.g. 'Line 4-14', got '{name}'")
    pair = set(nums)
    if "traf" in text or "transformer" in text:
        tables = ["trafo"]
    elif "line" in text:
        tables = ["line"]
    else:
        tables = ["line", "trafo"]
    for table in tables:
        df = net[table]
        a_col, b_col = ("from_bus", "to_bus") if table == "line" else ("hv_bus", "lv_bus")
        for idx, row in df.iterrows():
            if {row[a_col] + 1, row[b_col] + 1} == pair:
                return table, idx
    raise ValueError(f"No line or transformer between those buses: '{name}'")



#Collects the current loading percentages of all lines and transformers.
def _snapshot(net):    
    out = {net.line.name[i]: float(v) for i, v in net.res_line.loading_percent.items()}
    out.update({net.trafo.name[i]: float(v) for i, v in net.res_trafo.loading_percent.items()})
    return out



#Checks the overall grid health, including load, generation, losses, voltage, and overloads.
def grid_status():
    net = create_network()
    pp.runpp(net)
    loading = _snapshot(net)
    worst = sorted(loading.items(), key=lambda kv: -kv[1])[:5]
    return {
        "total_load_mw": round(float(net.load.p_mw.sum()), 1),
        "total_generation_mw": round(float(net.res_gen.p_mw.sum() + net.res_ext_grid.p_mw.sum()), 1),
        "losses_mw": round(float(net.res_line.pl_mw.sum() + net.res_trafo.pl_mw.sum()), 1),
        "most_loaded": [{"element": n, "loading_percent": round(v, 1)} for n, v in worst],
        "overloaded": [n for n, v in loading.items() if v > OVERLOAD_PCT],
        "lowest_voltage_pu": round(float(net.res_bus.vm_pu.min()), 3),
        "lowest_voltage_bus": net.bus.name[net.res_bus.vm_pu.idxmin()],
    }



#Simulates equipment failures and analyses their impact on the electrical grid.
def simulate_outage(elements): 
    base = create_network()
    pp.runpp(base)
    before = _snapshot(base)

    net = create_network()
    applied = []
    for name in elements:
        table, idx = _find(net, name)
        if table == "switch":
            net.switch.at[idx, "closed"] = False
        else:
            net[table].at[idx, "in_service"] = False
        applied.append(net[table].name[idx])

    dead = sorted(int(b) for b in top.unsupplied_buses(net))
    slack_bus = int(net.ext_grid.bus.iloc[0])
    if slack_bus in dead:
        return {
            "outage": applied, "converged": False,
            "error": "This outage isolates the reference (slack) generator, so "
                     "the simulation cannot be solved. Treat it as a major event.",
        }
    try:
        pp.runpp(net)
    except Exception:
        return {
            "outage": applied, "converged": False,
            "error": "Load flow did not converge - likely voltage collapse. "
                     "Treat it as a severe contingency.",
        }

    after = _snapshot(net)
    overloads = [
        {"element": n, "before_percent": round(before[n], 1), "after_percent": round(v, 1)}
        for n, v in sorted(after.items(), key=lambda kv: -kv[1])
        if v > OVERLOAD_PCT
    ]
    low_v = [
        {"bus": net.bus.name[i], "voltage_pu": round(float(v), 3)}
        for i, v in net.res_bus.vm_pu.items()
        if i not in dead and v < V_MIN_PU
    ]
    lost_load = float(net.load.p_mw[net.load.bus.isin(dead)].sum())
    lost_gen = float(net.gen.p_mw[net.gen.bus.isin(dead)].sum())
    slack_pickup = float(net.res_ext_grid.p_mw.iloc[0] - base.res_ext_grid.p_mw.iloc[0])
    return {
        "outage": applied,
        "converged": True,
        "islanded_buses": [net.bus.name[b] for b in dead],
        "lost_load_mw": round(lost_load, 1),
        "lost_generation_mw": round(lost_gen, 1),
        "overloaded_elements": overloads,
        "low_voltage_buses": low_v,
        "extra_mw_from_slack_generator": round(slack_pickup, 1),
    }



#Tests individual transmission line failures and ranks them by severity. 
def rank_n1(top_n=5):
    net = create_network()
    results = []
    for name in net.line.name:
        r = simulate_outage([name])
        if not r["converged"]:
            severity, worst = 999.0, "no solution"
        else:
            ol = r["overloaded_elements"]
            worst = ol[0]["element"] if ol else None
            severity = ol[0]["after_percent"] if ol else 0.0
            severity += r["lost_load_mw"] / 10.0   # losing load is also severe
        results.append({
            "outage": name,
            "severity_score": round(severity, 1),
            "worst_overload": worst,
            "overload_count": len(r.get("overloaded_elements", [])),
            "lost_load_mw": r.get("lost_load_mw", 0.0),
            "islanded_buses": r.get("islanded_buses", []),
        })
    results.sort(key=lambda r: -r["severity_score"])
    secure = sum(1 for r in results if r["severity_score"] == 0)
    return {
        "lines_tested": len(results),
        "secure_outages": secure,
        "top_contingencies": results[:top_n],
    }



if __name__ == "__main__":
    import json
    print(json.dumps(grid_status(), indent=2))
    print(json.dumps(simulate_outage(["Line 21-22"]), indent=2))
    print(json.dumps(rank_n1(5), indent=2))