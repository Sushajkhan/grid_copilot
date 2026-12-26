import pandapower as pp
import pandapower.networks as pn



def create_network():

    net = pn.case39()

    net.bus["name"]= [f"Bus {i+1}" for i in net.bus.index]
    net.line["name"] = [
        f"Line {f + 1}-{t + 1}" for f, t in zip(net.line.from_bus, net.line.to_bus)
    ]
    net.trafo["name"] = [
        f"Trafo {h + 1}-{l + 1}" for h, l in zip(net.trafo.hv_bus, net.trafo.lv_bus)
    ]
    net.gen["name"] = [f"Gen {b + 1}" for b in net.gen.bus]
    net.ext_grid["name"] = [f"Gen {b + 1}" for b in net.ext_grid.bus]
    net.load["name"] = [f"Load {b + 1}" for b in net.load.bus]

    for idx, row in net.line.iterrows():
        label = row["name"].replace("Line ", "")
        for end_bus in (int(row.from_bus), int(row.to_bus)):
            pp.create_switch(
                net, bus=end_bus, element=int(idx), et="l", type="CB",
                closed=True, name=f"CB {label} @ Bus {end_bus + 1}",
            )
    return net



if __name__ == "__main__":
    net = create_network()
    pp.runpp(net)
    print(net)
    print(f"Total load: {net.load.p_mw.sum():.0f} MW")
    print("Five most loaded lines (%):")
    top = net.res_line.loading_percent.sort_values(ascending=False).head(5)
    for idx, pct in top.items():
        print(f"  {net.line.name[idx]:<12} {pct:5.1f}")