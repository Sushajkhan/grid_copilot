from gridcopilot.dga import duval_triangle
from gridcopilot.network import create_network
from gridcopilot.sim_tools import _find, grid_status, rank_n1, simulate_outage


def test_network_shape():
    net = create_network()
    assert len(net.bus) == 39 and len(net.line) == 35 and len(net.trafo) == 11
    assert len(net.switch) == 70          # two breakers per line
    assert net.line.name.is_unique


def test_name_lookup_ignores_order_and_case():
    net = create_network()
    assert _find(net, "Line 4-14") == _find(net, "line 14-4")
    assert _find(net, "Trafo 2-30")[0] == "trafo"
    assert _find(net, "CB 4-14 @ Bus 4")[0] == "switch"


def test_base_case_is_healthy():
    s = grid_status()
    assert s["overloaded"] == []
    assert 6200 < s["total_load_mw"] < 6300


def test_line_21_22_outage_overloads_line_23_24():
    r = simulate_outage(["Line 21-22"])
    assert r["converged"]
    names = [o["element"] for o in r["overloaded_elements"]]
    assert "Line 23-24" in names


def test_line_16_19_outage_islands_four_buses():
    r = simulate_outage(["Line 16-19"])
    assert r["islanded_buses"] == ["Bus 19", "Bus 20", "Bus 33", "Bus 34"]
    assert r["lost_load_mw"] > 0


def test_opening_a_breaker_equals_line_outage():
    a = simulate_outage(["CB 16-19 @ Bus 16"])
    b = simulate_outage(["Line 16-19"])
    assert a["islanded_buses"] == b["islanded_buses"]


def test_n1_ranking():
    r = rank_n1(3)
    assert r["lines_tested"] == 35 and len(r["top_contingencies"]) == 3


def test_duval_zones():
    assert duval_triangle(99, 1, 0)["zone"] == "PD"
    assert duval_triangle(90, 10, 0)["zone"] == "T1"
    assert duval_triangle(60, 39, 1)["zone"] == "T2"
    assert duval_triangle(30, 65, 5)["zone"] == "T3"
    assert duval_triangle(40, 10, 50)["zone"] == "D1"
    assert duval_triangle(30, 30, 40)["zone"] == "D2"
    assert duval_triangle(40, 50, 10)["zone"] == "T3"
    assert duval_triangle(30, 50, 20)["zone"] == "DT"