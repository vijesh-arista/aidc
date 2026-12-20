import math


# Map of (physical_ports, port_speed_gbps) -> Arista switch model(s)
ARISTA_MODELS = {
    (32, 400): "Arista 7060X5-32PE / 7050DX4-32S (QSFP-DD)",
    (64, 400): "Arista 7060X5-64PE (QSFP-DD, 25.6T)",
    (32, 800): "Arista 7060X6-32PE / 7060X6-32DE (OSFP / QSFP-DD800)",
    (64, 800): "Arista 7060X6-64PE / 7060X6-64PE-B (OSFP, 51.2T)",
    (32, 100): "Arista 7060CX-32S / 7050CX3-32S (QSFP28)",
    (32, 200): "Arista 7060PX4-32 (QSFP56)",
    (64, 100): "Arista 7060CX2-32S (2x32) or 7280CR3-32P4",
}


def get_arista_model(ports, speed):
    return ARISTA_MODELS.get(
        (ports, speed),
        f"No exact Arista match mapped for {ports}x{speed}G (update ARISTA_MODELS)"
    )


def prompt_float(prompt_text, default):
    raw = input(f"{prompt_text} [{default}]: ").strip()
    return float(raw) if raw else float(default)


def prompt_int(prompt_text, default):
    raw = input(f"{prompt_text} [{default}]: ").strip()
    return int(raw) if raw else int(default)


def design_gpu_fabric():
    print("=" * 68)
    print("   AI GPU CLUSTER CLOS FABRIC & RACK SIZING CALCULATOR")
    print("=" * 68)

    # 1. Interactive Prompts
    total_gpus = prompt_int("Total number of GPUs (or 400G/800G NICs)", 1152)
    nic_speed = prompt_int("GPU NIC speed in Gbps (e.g., 200, 400, 800)", 400)
    gpus_per_server = prompt_int("GPUs per server node (typically 8)", 8)
    oversub = prompt_float("Oversubscription ratio (1.0 = 1:1 non-blocking, 2.0 = 2:1)", 1.0)

    print("\n--- Switch Hardware Options ---")
    switch_ports = prompt_int("Physical ports per switch (e.g., 32 or 64)", 64)
    switch_port_speed = prompt_int("Physical port speed per switch port in Gbps (e.g., 400 or 800)", 800)

    print("\n--- Rack Power & Space Constraints ---")
    rack_kw = prompt_float("Max power budget per rack in kW", 45.0)
    server_kw = prompt_float("Power draw per GPU server in kW", 10.2)
    rack_u = prompt_int("Usable rack units (RU) per rack", 42)
    server_u = prompt_int("Rack units (RU) per GPU server", 6)

    # 2. Switch Radix & Breakout Math
    if switch_port_speed < nic_speed:
        print("\n[Error] Switch port speed cannot be lower than GPU NIC speed.")
        return

    breakout_ratio = switch_port_speed // nic_speed
    radix = switch_ports * breakout_ratio  # R: effective logical ports per switch
    arista_model = get_arista_model(switch_ports, switch_port_speed)

    uplinks_per_leaf = int(math.floor(radix / (oversub + 1.0)))
    downlinks_per_leaf = radix - uplinks_per_leaf

    if uplinks_per_leaf < 1 or downlinks_per_leaf < 1:
        print("\n[Error] Invalid oversubscription ratio for this switch radix.")
        return

    max_2tier_gpus = radix * downlinks_per_leaf

    # 3. Leaf & Spine Counts
    num_leaves = math.ceil(total_gpus / downlinks_per_leaf)
    total_uplinks = num_leaves * uplinks_per_leaf
    min_spines = math.ceil(total_uplinks / radix)

    # Find all symmetric ECMP Spine counts where links_per_pair = U / S is an integer
    symmetric_options = []
    for s in range(min_spines, uplinks_per_leaf + 1):
        if uplinks_per_leaf % s == 0:
            links_per_pair = uplinks_per_leaf // s
            spine_ports_used = num_leaves * links_per_pair
            if spine_ports_used <= radix:
                symmetric_options.append({
                    "spines": s,
                    "links_per_pair": links_per_pair,
                    "spine_ports_used": spine_ports_used,
                    "total_switches": num_leaves + s,
                    "max_expandable_gpus": (radix // links_per_pair) * downlinks_per_leaf
                })

    # 4. Rack Density Calculations
    servers_by_power = int(rack_kw // server_kw)
    servers_by_space = int(rack_u // server_u)
    servers_per_rack = max(1, min(servers_by_power, servers_by_space))
    gpus_per_rack = servers_per_rack * gpus_per_server
    total_racks = math.ceil(total_gpus / gpus_per_rack)
    limiting_factor = "Power" if servers_by_power <= servers_by_space else "Rack Space (RU)"

    # 5. Print Results
    print("\n" + "=" * 68)
    print("1. SWITCH & PORT BREAKOUT SUMMARY")
    print("=" * 68)
    print(f"  Arista Switch Model   : {arista_model}")
    print(f"  Switch Model Capacity : {switch_ports} x {switch_port_speed}G -> {radix} x {nic_speed}G logical ports (1:{breakout_ratio} breakout)")
    print(f"  Leaf Port Split       : {downlinks_per_leaf} GPU downlinks + {uplinks_per_leaf} Spine uplinks ({oversub:.2f}:1 ratio)")
    print(f"  2-Tier Max Scale      : {max_2tier_gpus:,} GPUs (at {nic_speed}G per GPU)")

    if total_gpus > max_2tier_gpus:
        print(f"\n  [!] WARNING: {total_gpus:,} GPUs exceeds 2-tier limit ({max_2tier_gpus:,}).")
        print("      You must use a 3-tier Clos (Leaf -> Spine -> Super-Spine) or higher oversubscription.")
        return

    print("\n" + "=" * 68)
    print("2. FABRIC TOPOLOGY OPTIONS (LEAF & SPINE)")
    print("=" * 68)
    print(f"  Required Leaf Switches : {num_leaves} Leaves (provides {num_leaves * downlinks_per_leaf:,} GPU ports; {num_leaves * downlinks_per_leaf - total_gpus} spare)")
    print(f"  Minimum Spine Switches : {min_spines} Spines (asymmetric link distribution if {uplinks_per_leaf} % {min_spines} != 0)")

    print("\n  --- All Valid Symmetric ECMP Spine Options ---")
    print(f"  {'Option':<8} {'Leaves':<8} {'Spines':<8} {'Total SW':<10} {'Links/Pair':<12} {'Spine Ports Used':<18} {'Expandable To'}")
    print("  " + "-" * 76)
    for idx, opt in enumerate(symmetric_options, 1):
        print(
            f"  #{idx:<7} {num_leaves:<8} {opt['spines']:<8} {opt['total_switches']:<10} "
            f"{opt['links_per_pair']}x {nic_speed}G{'':<6} {opt['spine_ports_used']}/{radix}{'':<12} "
            f"{opt['max_expandable_gpus']:,} GPUs"
        )

    # 6. 8-Rail Alignment Check
    print("\n" + "=" * 68)
    print("3. RAIL-OPTIMIZED TOPOLOGY CHECK")
    print("=" * 68)
    if num_leaves % gpus_per_server == 0:
        leaves_per_rail = num_leaves // gpus_per_server
        print(f"  [OK] {num_leaves} Leaves divides cleanly across {gpus_per_server} GPU rails ({leaves_per_rail} Leaf switches per rail).")
    else:
        print(f"  [Note] {num_leaves} Leaves does not divide evenly by {gpus_per_server} rails.")
        next_rail_leaves = math.ceil(num_leaves / gpus_per_server) * gpus_per_server
        print(f"         For strict symmetric rails, round up to {next_rail_leaves} Leaves ({next_rail_leaves // gpus_per_server} per rail).")

    # 7. Rack & Power Summary
    print("\n" + "=" * 68)
    print("4. RACK & POWER DENSITY SUMMARY")
    print("=" * 68)
    print(f"  Limiting Factor       : {limiting_factor} (Power allows {servers_by_power} servers, Space allows {servers_by_space} servers)")
    print(f"  Servers per Rack      : {servers_per_rack} servers ({servers_per_rack * server_kw:.1f} kW / {rack_kw:.1f} kW)")
    print(f"  GPUs per Rack         : {gpus_per_rack} GPUs ({gpus_per_rack * nic_speed / 1000:.2f} Tbps east-west per rack)")
    print(f"  Total Compute Racks   : {total_racks} racks (for {math.ceil(total_gpus / gpus_per_server)} servers)")
    print("=" * 68)


if __name__ == "__main__":
    design_gpu_fabric()
    
