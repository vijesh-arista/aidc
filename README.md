vijesh@vijesh5XQFWWm AIDC % python3 aidc_builder.py
====================================================================
   AI GPU CLUSTER CLOS FABRIC & RACK SIZING CALCULATOR
====================================================================
Total number of GPUs (or 400G/800G NICs) [1152]: 4000
GPU NIC speed in Gbps (e.g., 200, 400, 800) [400]: 
GPUs per server node (typically 8) [8]: 
Oversubscription ratio (1.0 = 1:1 non-blocking, 2.0 = 2:1) [1.0]: 

--- Switch Hardware Options ---
Physical ports per switch (e.g., 32 or 64) [64]: 
Physical port speed per switch port in Gbps (e.g., 400 or 800) [800]: 

--- Rack Power & Space Constraints ---
Max power budget per rack in kW [45.0]: 
Power draw per GPU server in kW [10.2]: 
Usable rack units (RU) per rack [42]: 
Rack units (RU) per GPU server [6]: 

====================================================================
1. SWITCH & PORT BREAKOUT SUMMARY
====================================================================
  Arista Switch Model   : Arista 7060X6-64PE / 7060X6-64PE-B (OSFP, 51.2T)
  Switch Model Capacity : 64 x 800G -> 128 x 400G logical ports (1:2 breakout)
  Leaf Port Split       : 64 GPU downlinks + 64 Spine uplinks (1.00:1 ratio)
  2-Tier Max Scale      : 8,192 GPUs (at 400G per GPU)

====================================================================
2. FABRIC TOPOLOGY OPTIONS (LEAF & SPINE)
====================================================================
  Required Leaf Switches : 63 Leaves (provides 4,032 GPU ports; 32 spare)
  Minimum Spine Switches : 32 Spines (asymmetric link distribution if 64 % 32 != 0)

  --- All Valid Symmetric ECMP Spine Options ---
  Option   Leaves   Spines   Total SW   Links/Pair   Spine Ports Used   Expandable To
  ----------------------------------------------------------------------------
  #1       63       32       95         2x 400G       126/128             4,096 GPUs
  #2       63       64       127        1x 400G       63/128             8,192 GPUs

====================================================================
3. RAIL-OPTIMIZED TOPOLOGY CHECK
====================================================================
  [Note] 63 Leaves does not divide evenly by 8 rails.
         For strict symmetric rails, round up to 64 Leaves (8 per rail).

====================================================================
4. RACK & POWER DENSITY SUMMARY
====================================================================
  Limiting Factor       : Power (Power allows 4 servers, Space allows 7 servers)
  Servers per Rack      : 4 servers (40.8 kW / 45.0 kW)
  GPUs per Rack         : 32 GPUs (12.80 Tbps east-west per rack)
  Total Compute Racks   : 125 racks (for 500 servers)
====================================================================
