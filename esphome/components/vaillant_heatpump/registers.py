"""B509 heat-pump selector table.

Every register here is polled by the myVaillant gateway (NETX3, initiator
0xF1) on this installation, and none of them has a row in the upstream
register map. Observed reply shapes and correlations are recorded in
`.scratchpad/ebus-debug-session.md` (PROBE SESSION 9 / gateway poll catalog).

Entry layout: name -> (reg, type, kind, label, device_class, unit, accuracy)

`kind` selects the decoder and must match the reply width the device uses:
F32 = 4 value bytes, U8 = 1, U16 = 2, BYTES = opaque array.
"""

F32 = "f32"
U8 = "u8"
U16 = "u16"
BYTES = "bytes"

CONF_REGISTER = "register"

# Identified by correlation against our own B524 sensors (Hypothesis, not
# confirmed by upstream documentation):
#   FC 08 tracks Circuit Flow Temperature 1 within ~0.3 K
#   06 09 lags it by up to ~3 K -> return temperature
#   4A 0D matches the B510 flow setpoint (72.0 C during a DHW load)
#   BA 09 varies 514..861, the tower reports the same values as BB 09
#   5E 0D is non-zero only during DHW charging
#   48 0D reads 05 during a DHW load and 01 otherwise
#
# Units cross-checked against the aroTHERM plus installation and maintenance
# manual 0020291498_03 (sensor/actuator test table, pages 51-62): -40..90 C at
# 0.1 for the water, air-inlet and evaporator sensors; 0..31.9 bar (abs) at 0.1
# for high pressure; 0..4000 l/h at 1 for the building-circuit flow; 0..120 rev/s
# at 1 for compressor speed; superheat in K at 0.1, with 1..20 K called normal.
# The manual also lists a low-pressure sensor (0..8 bar abs) and a subcooling
# pair that the gateway does not poll, so neither is read here - the candidates
# among our unidentified floats are recorded in the knowledge base instead.
REGISTERS = {
    # Documented refrigerant-side selectors, added as the reference set for
    # identifying the unknown `AA 0E`.
    "refrigerant_condensation_temperature": (0xA6, 0x0E, F32, "Condensation Temperature (HMU)", "temperature", "\u00b0C", 1),
    "refrigerant_evaporation_temperature": (0xA7, 0x0E, F32, "Evaporation Temperature (HMU)", "temperature", "\u00b0C", 1),
    "refrigerant_superheat": (0xA9, 0x0E, F32, "Superheat (HMU)", "temperature_delta", "K", 1),
    "eev_outlet_temperature": (0xAC, 0x08, F32, "EEV Outlet Temperature (HMU)", "temperature", "\u00b0C", 1),
    "compressor_inlet_temperature": (0x98, 0x08, F32, "Compressor Inlet Temperature (HMU)", "temperature", "\u00b0C", 1),
    "compressor_outlet_temperature": (0xA2, 0x08, F32, "Compressor Outlet Temperature (HMU)", "temperature", "\u00b0C", 1),
    # Documented, added as part of the defrost fingerprint for `19 0A`.
    "fan_1_speed": (0x47, 0x0A, F32, "Fan 1 Speed (HMU)", None, "rpm", 0),
    "four_way_valve_operating_time": (0xC8, 0x0B, U16, "Four-Way Valve Hours (HMU)", None, "h", 0),
    # Documented selector, added to compare against the unknown `5E 0D`.
    # Manual T.0.93: 0-120 rev/s, resolution 1 (7200 rpm ceiling). `5E 0D` is the
    # same shaft speed in rpm, ratio 57-62 measured against this register.
    "compressor_speed": (0x0D, 0x0A, F32, "Compressor Speed (HMU)", None, "rev/s", 1),
    "flow_temperature": (0xFC, 0x08, F32, "Flow Temperature (HMU)", "temperature", "\u00b0C", 1),
    "return_temperature": (0x06, 0x09, F32, "Return Temperature (HMU)", "temperature", "\u00b0C", 1),
    "flow_temperature_setpoint": (
        0x4A,
        0x0D,
        F32,
        "Flow Temperature Setpoint (HMU)",
        "temperature",
        "\u00b0C",
        1,
    ),
    # Water flow rate appears four times, all equal within 0.4 %: B509 BA 09
    # (this one), B509 BB 09 on the tower, B509 BC 09 and B51A 32 3C.
    "water_flow_rate": (0xBA, 0x09, F32, "Water Flow Rate (HMU)", None, "l/h", 0),
    # IDENTIFIED against the device display (sensor test T.0.59 "Temperatur
    # Kondensatorauslass"): 32.8 C on the tower readout, 32.8-32.9 C here, while
    # the return itself reads 33.3-33.4 C. So this is the condenser outlet (liquid
    # line) sensor, which naturally sits a little below the return water
    # temperature - the earlier "secondary return" reading explained its
    # closeness to the return (r = +0.99, ~0.5 K below).
    "condenser_outlet_temperature": (0xB6, 0x08, F32, "Condenser Outlet Temperature (HMU)", "temperature", "\u00b0C", 1),
    # Same quantity as `water_flow_rate`, reported by the hydraulic tower
    # (integer-valued there):
    "tower_water_flow_rate": (0xBB, 0x09, F32, "Water Flow Rate (VWZIO)", None, "l/h", 0),
    # Unidentified registers: the gateway polls them, the replies carry a
    # value, but neither the upstream page nor our captures identify them.
    # Ratio to the documented compressor_speed (0D 0A, rev/s) is 57-62 across
    # the ramp and ~59 at steady speed, and it reads exactly 0.0 when the
    # compressor stops: this is compressor speed in rpm.
    # NOT usable as `0D 0A` x 60 by any fixed factor. The device display (T.0.93)
    # shows 30.0 rev/s while this register carried 1923-1926, and tight pairs
    # sampled within 5 s give ratios anywhere from 55.9 to 88.2 - including three
    # different ratios at the same 30.0 rev/s. That spread is the signature of two
    # registers read at different moments during a ramp, so neither "stable 57-62"
    # nor "65-67 at part load" is evidence of anything. rpm stays a plausible but
    # unproven unit; a measured shaft speed overshooting the commanded value
    # remains the best guess.
    "compressor_speed_rpm": (0x5E, 0x0D, F32, "Compressor Speed (5E 0D)", None, "rpm", 0),
    "unknown_04_0a": (0x04, 0x0A, U8, "Register 04 0A (unknown)", None, None, 0),
    "unknown_4e_0d": (0x4E, 0x0D, U8, "Register 4E 0D (unknown)", None, None, 0),
    "unknown_f7_09": (0xF7, 0x09, U8, "Register F7 09 (unknown)", None, None, 0),
    "unknown_85_0b": (0x85, 0x0B, U16, "Register 85 0B (unknown)", None, None, 0),
    "unknown_7c_08": (0x7C, 0x08, F32, "Register 7C 08 (unknown)", None, None, 1),
    "unknown_a8_0e": (0xA8, 0x0E, F32, "Register A8 0E (unknown)", None, None, 1),
    # IDENTIFIED as the subcooling (Unterkuehlung) actually achieved, against the
    # device display: T.0.90 "Istwert Unterkuehlung" read 6.0 K while this
    # register carried 6.1-6.2 K, and the physics closes - condensation 38.9 C
    # minus the condenser outlet 32.8 C (= B6 08) gives 6.1 K. The unit regulates
    # subcooling, not superheat: T.0.89 target read 6.1 K against T.0.87 superheat
    # target 0.0 K. This replaces the earlier "condensing approach" reading, which
    # merely looked right because the condenser outlet sits near the return water
    # temperature (that also explains the negative branch seen at a stop
    # transition: subcooling legitimately goes negative when the liquid line is
    # warmer than the condensing temperature).
    "subcooling": (0xAA, 0x0E, F32, "Subcooling (HMU)", "temperature_delta", "K", 1),
    "unknown_ba_08": (0xBA, 0x08, F32, "Register BA 08 (unknown)", None, None, 1),
    "unknown_e1_0b": (0xE1, 0x0B, F32, "Counter E1 0B (unknown)", None, None, 0),
    "unknown_e2_0b": (0xE2, 0x0B, F32, "Counter E2 0B (unknown)", None, None, 0),
    "unknown_e3_0b": (0xE3, 0x0B, F32, "Counter E3 0B (unknown)", None, None, 0),
    "unknown_e4_0b": (0xE4, 0x0B, F32, "Counter E4 0B (unknown)", None, None, 0),
    "unknown_e5_0b": (0xE5, 0x0B, F32, "Counter E5 0B (unknown)", None, None, 0),
    "unknown_e6_0b": (0xE6, 0x0B, F32, "Counter E6 0B (unknown)", None, None, 0),
    "unknown_ea_0c": (0xEA, 0x0C, F32, "Register EA 0C (unknown)", None, None, 1),
# ---- generated: remaining registers the gateway polls ---------------------
# B509: AUTO decode (payload length carries the width). Selectors identified
# after the initial generation carry the spec's unit here: the "unknown" labels
# were placeholders, the column values were not.
    # STEPS, RESOLVED: the valve reached 250 on 2026-11-05, which a 0-100 %
    # carrier cannot represent, so this is the absolute step position (the
    # statistics menu's "EEV Schritte" quantity). The manual's T.0.21 "Position:
    # EEV 0-100 %" is the actuator-test *set* scale, not this readback.
    "gw_28_0a": (0x28, 0x0A, F32, "Electronic Expansion Valve Absolute Position (28 0A)", None, "steps", 0),
    "gw_49_0a": (0x49, 0x0A, F32, "Fan 2 Speed (49 0A)", None, "rpm", 0),
    # The spec names `5B 09`, the device answers `5B 0D` with float32 watts;
    # B516 sub 0x14 and B51A 0x24 (kW) carry the same quantity.
    "gw_5b_0d": (0x5B, 0x0D, F32, "Electrical Input Power (5B 0D)", "power", "W", 0),
    # Manual T.0.63: 0-31.9 bar (abs) at 0.1; the high-pressure switch trips at
    # 31.5 bar (g) = 32.5 bar (abs), so the register is on the absolute scale.
    "gw_6a_09": (0x6A, 0x09, F32, "Refrigerant High Pressure (6A 09)", "pressure", "bar", 1),
    "gw_a0_0a": (0xA0, 0x0A, F32, "Register A0 0A (unknown) (A0 0A)", None, None, 1),
    "gw_ac_0d": (0xAC, 0x0D, F32, "Register AC 0D (unknown) (AC 0D)", None, None, 1),
    # Air-side temperature: 6.2-7.1 C live, i.e. ~0.6 K below the confirmed air
    # inlet `DE 08`; identity still open (it is not the evaporator, which sits at
    # 0-1 C during heating). CAUTION: it reports exactly 0.0 C while the unit is
    # idle, which is the device saying "no value", not a real air temperature of
    # freezing - read a 0.0 here as absent.
    "gw_ac_0e": (0xAC, 0x0E, F32, "Air Temperature (AC 0E)", "temperature", "\u00b0C", 1),
    "gw_ad_0d": (0xAD, 0x0D, F32, "Register AD 0D (unknown) (AD 0D)", None, None, 1),
    "gw_b8_0d": (0xB8, 0x0D, F32, "Register B8 0D (unknown) (B8 0D)", None, None, 1),
    # Third independent reading of the same water flow rate (agrees with BA 09,
    # BB 09 and B51A 32 3C within 0.4 %).
    "gw_bc_09": (0xBC, 0x09, F32, "Water Flow Rate (BC 09)", None, "l/h", 0),
    # Distinct physical flow: ~1.96x the register above with a non-constant
    # ratio, which the spec confirms is not a decode error.
    "gw_bd_09": (0xBD, 0x09, F32, "Water Flow Rate (BD 09)", None, "l/h", 0),
    "gw_c4_08": (0xC4, 0x08, F32, "Register C4 08 (unknown) (C4 08)", None, None, 1),
    "gw_c5_09": (0xC5, 0x09, F32, "Building Pump Output Level (C5 09)", None, "%", 0),
    "gw_de_08": (0xDE, 0x08, F32, "Air Inlet Temperature (DE 08)", "temperature", "\u00b0C", 1),
}

# Opaque array registers (10 value bytes). Both answer with an all-FF body on
# this installation, which the text sensor publishes as an empty string.
BYTE_REGISTERS = {
    "unknown_55_0d": (0x55, 0x0D, BYTES, "Register 55 0D (unknown array)"),
    "unknown_56_0d": (0x56, 0x0D, BYTES, "Register 56 0D (unknown array)"),


}

# Registers whose 4-byte value carries a 16-bit word plus two zero padding bytes.
U16_REGISTERS = {
    "four_way_valve_operating_time",
    "unknown_e1_0b",
    "unknown_e2_0b",
    "unknown_e3_0b",
    "unknown_e4_0b",
    "unknown_e5_0b",
    "unknown_e6_0b",
}

# The tower answers BB 09; every other register is read from the heat pump.
DEFAULT_REGISTER_ADDRESS = 0x08
REGISTER_TARGETS = {
    "gw51a_33_1a": 0x76,
    "gw_a0_0a": 0x76,
    "gw_ac_0d": 0x76,
    "gw_ad_0d": 0x76,
    "gw_b8_0d": 0x76,
    "tower_water_flow_rate": 0x76,
    "backup_heater_hours": 0x76,
    "backup_heater_starts": 0x76,
}

# Icons per register; anything not listed falls back to the generic unknown
# or thermometer icon in the platform modules.
ICONS = {
    "refrigerant_condensation_temperature": "mdi:thermometer-lines",
    "refrigerant_evaporation_temperature": "mdi:thermometer-lines",
    "refrigerant_superheat": "mdi:delta",
    "subcooling": "mdi:delta",
    "eev_outlet_temperature": "mdi:valve",
    "compressor_inlet_temperature": "mdi:thermometer-chevron-down",
    "compressor_outlet_temperature": "mdi:thermometer-chevron-up",
    "fan_1_speed": "mdi:fan",
    "four_way_valve_operating_time": "mdi:swap-horizontal",
    "compressor_speed": "mdi:engine",
    "compressor_speed_rpm": "mdi:engine-outline",
    "flow_temperature": "mdi:thermometer",
    "return_temperature": "mdi:thermometer",
    "flow_temperature_setpoint": "mdi:thermometer-check",
    "condenser_outlet_temperature": "mdi:thermometer",
    "water_flow_rate": "mdi:water-pump",
    "tower_water_flow_rate": "mdi:water-pump",
    # Gateway-polled selectors identified after the initial generation.
    "gw_28_0a": "mdi:valve",
    "gw_49_0a": "mdi:fan",
    "gw_5b_0d": "mdi:flash",
    "gw_6a_09": "mdi:gauge",
    "gw_ac_0e": "mdi:thermometer",
    "gw_bc_09": "mdi:water-pump",
    "gw_bd_09": "mdi:water-pump",
    "gw_c5_09": "mdi:pump",
    "gw_de_08": "mdi:thermometer",
}

# B51A registers (PB=0xB5 SB=0x1A). Request `05 <IDX> <SUBGROUP> <REG>`, reply
# `<IDX> 08 <CLASS> <value...>`; the value width follows the register, so each
# entry names a codec and a scale.
# name -> (subgroup, reg, idx, codec, scale, label, device_class, unit, accuracy)
B51A_REGISTERS = {
    # Documented as int16 minutes, sign-aware (negative during defrost). The
    # gateway never polls it, so this is the first wire contact with it.
    # Spec places 0x21 in the IDX 0x4D (energy/COP) group. Both 0xFF and 0x4D
    # answer with the same value on this unit, so the canonical 0x4D is used.
    "energy_integral": (0x32, 0x21, 0x4D, "int16", 1.0, "Energy Integral (HMU)", None, "min", 0),
    "current_yield_power": (0x32, 0x23, 0xFF, "u8", 0.1, "Current Yield Power (HMU)", "power", "kW", 1),
    "current_consumed_power": (0x32, 0x24, 0xFF, "u8", 0.1, "Current Consumed Power (HMU)", "power", "kW", 1),
    "hours": (0x32, 0x40, 0xFF, "u16", 1.0, "Operating Hours (HMU)", None, "h", 0),
    # Counters the myVaillant app shows as "Operating hours" / "On/Off cycles".
    # Captured values 7778-7782 h and 4581-4616 starts match the app's 7797 / 4605.
    "compressor_hours": (0x34, 0x00, 0xFF, "u16", 1.0, "Compressor Hours (HMU)", None, "h", 0),
    "compressor_starts": (0x34, 0x01, 0xFF, "u16", 1.0, "Compressor Starts (HMU)", None, None, 0),
    # Electric backup heater of the hydraulic tower (0x76): app shows 24 h / 59
    # cycles, captures show 23 h / 59.
    "backup_heater_hours": (0x32, 0x46, 0xFF, "u16", 1.0, "Backup Heater Hours (VWZIO)", None, "h", 0),
    "backup_heater_starts": (0x32, 0x4A, 0xFF, "u16", 1.0, "Backup Heater Starts (VWZIO)", None, None, 0),


# B51A: codec derived from the observed payload padding.
    "gw51a_0c_00": (0x0C, 0x00, 0x00, "u16", 1.0, "Register 0C 00 (unknown)", None, None, 0),
    "gw51a_0c_4d": (0x0C, 0x4D, 0x00, "u16", 1.0, "Register 0C 4D (unknown)", None, None, 0),
    "gw51a_0c_50": (0x0C, 0x50, 0x00, "u16", 1.0, "Register 0C 50 (unknown)", None, None, 0),
    "gw51a_0c_51": (0x0C, 0x51, 0x00, "u16", 1.0, "Register 0C 51 (unknown)", None, None, 0),
    "gw51a_0c_52": (0x0C, 0x52, 0x00, "u16", 1.0, "Register 0C 52 (unknown)", None, None, 0),
    "gw51a_0c_53": (0x0C, 0x53, 0x00, "u16", 1.0, "Register 0C 53 (unknown)", None, None, 0),
    "gw51a_0c_54": (0x0C, 0x54, 0x00, "u16", 1.0, "Register 0C 54 (unknown)", None, None, 0),
    "gw51a_0c_a1": (0x0C, 0xA1, 0x00, "u16", 1.0, "Register 0C A1 (unknown)", None, None, 0),
    "gw51a_32_0f": (0x32, 0x0F, 0x4D, "u16", 0.1, "COP Heating Month (HMU)", None, None, 1),
    "gw51a_32_11": (0x32, 0x11, 0x4D, "u16", 0.1, "COP Heating (HMU)", None, None, 1),
    "gw51a_32_13": (0x32, 0x13, 0x4D, "u16", 0.1, "COP DHW Month (HMU)", None, None, 1),
    "gw51a_32_17": (0x32, 0x17, 0x4D, "u16", 0.1, "COP DHW (HMU)", None, None, 1),
    "gw51a_32_3c": (0x32, 0x3C, 0xFF, "u16", 1.0, "Water Throughput (HMU)", None, 'l/h', 0),
    "gw51a_32_41": (0x32, 0x41, 0xFF, "u16", 1.0, "Heating Hours (HMU)", None, "h", 0),
    "gw51a_32_43": (0x32, 0x43, 0xFF, "u8", 1.0, "Cooling Hours (HMU)", None, "h", 0),
    "gw51a_32_44": (0x32, 0x44, 0xFF, "u16", 1.0, "DHW Hours (HMU)", None, "h", 0),
    "gw51a_32_4b": (0x32, 0x4B, 0xFF, "u16", 1.0, "Counter 32 4B (unknown unit)", None, None, 0),
    "gw51a_33_16": (0x33, 0x16, 0xFF, "u16", 1.0, "Register 33 16 (unknown)", None, None, 0),
    "gw51a_33_17": (0x33, 0x17, 0xFF, "u16", 1.0, "Register 33 17 (unknown)", None, None, 0),
    "gw51a_33_18": (0x33, 0x18, 0xFF, "u16", 1.0, "Register 33 18 (unknown)", None, None, 0),
    "gw51a_33_1a": (0x33, 0x1A, 0xFF, "u16", 1.0, "Register 33 1A (unknown)", None, None, 0),
    "gw51a_33_1b": (0x33, 0x1B, 0xFF, "u16", 1.0, "Register 33 1B (unknown)", None, None, 0),
    "gw51a_34_02": (0x34, 0x02, 0xFF, "u16", 1.0, "Building Pump Hours (B51A)", None, 'h', 0),
    "gw51a_34_03": (0x34, 0x03, 0xFF, "u16", 1.0, "Building Pump Starts (B51A)", None, None, 0),
    "gw51a_34_06": (0x34, 0x06, 0xFF, "u8", 1.0, "Four-Way Valve Hours (B51A)", None, "h", 0),
    "gw51a_34_07": (0x34, 0x07, 0xFF, "u16", 1.0, "Four-Way Valve Switches (B51A)", None, None, 0),
    # Live-monitor trio: IDX 0x00 (not 0xFF) and D2C encoding (raw / 16).
    # DO NOT POLL by default - see LIVE_MONITOR_REGISTERS below.
    # Observed 528 -> 33.0 C, 539 -> 33.7 C and 115 -> 7.2 C (air intake, which
    # matches the outdoor temperature). This is the access path the spec's
    # `05 00 32` row describes.
    "gw51a_32_1f": (0x32, 0x1F, 0x00, "u16", 0.0625, "Live Monitor Desired Supply Temp (HMU)", "temperature", "\u00b0C", 1),
    "gw51a_32_20": (0x32, 0x20, 0x00, "u16", 0.0625, "Live Monitor Current Supply Temp (HMU)", "temperature", "\u00b0C", 1),
    "gw51a_32_26": (0x32, 0x26, 0x00, "u16", 0.0625, "Live Monitor Air Intake Temp (HMU)", "temperature", "\u00b0C", 1),
    "gw51a_34_1f": (0x34, 0x1F, 0xFF, "u16", 1.0, "Register 34 1F (unknown)", None, None, 0),
    "gw51a_34_44": (0x34, 0x44, 0xFF, "u16", 1.0, "Register 34 44 (unknown)", None, None, 0),
    "gw51a_34_51": (0x34, 0x51, 0xFF, "u16", 1.0, "Fan 1 Hours (B51A)", None, "h", 0),
    "gw51a_34_52": (0x34, 0x52, 0xFF, "u16", 1.0, "Fan 1 Starts (B51A)", None, None, 0),
    # Expected "no value" on single-fan units: this installation is an
    # aroTHERM plus VWL 55/6 A 230V S2 with one fan, so Fan 2 does not exist.
    # It answers `FF 01` (no value), while B509 `49 0A` answers a real 0.0 -
    # our decoder keeps "absent" and "zero" apart.
    "gw51a_34_5e": (0x34, 0x5E, 0xFF, "u16", 1.0, "Fan 2 Hours (B51A, absent)", None, 'h', 0),
    "gw51a_34_5f": (0x34, 0x5F, 0xFF, "u16", 1.0, "Fan 2 Starts (B51A, absent)", None, None, 0),
    "gw51a_35_38": (0x35, 0x38, 0xFF, "u16", 1.0, "Register 35 38 (unknown)", None, None, 0),
}

# NOTE: an earlier revision listed 17 "not served" registers here. That was a
# bug in this table's target mapping (they were read from 0x76, where they do
# not exist) - all of them answer from the HMU at 0x08 with the IDX the spec
# names. Kept as an empty set so the mechanism stays documented.
NOT_SERVED_REGISTERS = set()

# Live-monitor fields. They answer with IDX 0x00 and are D2C (/16) - observed
# 528 -> 33.0 C, 539 -> 33.3 C, 115 -> 7.2 C - but they belong to the device's
# live-monitor display mode, which per operator-facing documentation should not
# be polled: the view has to be enabled, and a read without that selection may
# not reflect the field the register nominally carries. Kept for documentation,
# not configured.
LIVE_MONITOR_REGISTERS = {
    "gw51a_32_1f",
    "gw51a_32_20",
    "gw51a_32_26",
}

B51A_ICONS = {
    "compressor_hours": "mdi:timer-outline",
    "compressor_starts": "mdi:counter",
    "backup_heater_hours": "mdi:timer-outline",
    "backup_heater_starts": "mdi:counter",
    "energy_integral": "mdi:chart-timeline-variant",
    "current_yield_power": "mdi:heat-wave",
    "current_consumed_power": "mdi:flash",
    "hours": "mdi:clock-outline",
}

# 0/1 selectors, exposed as binary sensors instead of numeric ones.
# name -> (reg, type, label)
BINARY_REGISTERS = {
    # Defrost active. Observed 1 for 4-5 min twice on 2026-11-02; inside the
    # 11:04:40 episode the evaporation temperature ran -4.7 C -> +9.0 C peak ->
    # +1.8 C, the hot-gas defrost shape.
    "defrost_active": (0x19, 0x0A, "Defrost Active (HMU)"),
}

BINARY_ICONS = {
    "defrost_active": "mdi:snowflake-melt",
}

# Operating status codes of the heat pump, as displayed by the device itself as
# "S.<code>". Source: aroTHERM plus installation and maintenance manual
# 0020291498_03, section "Statuscodes" (operator-provided extract, pages 51-62).
#
# This pins `53 0D` down: the two codes we ever captured from that selector,
# 104 and 107, are "Heizen: Kompressor aktiv" and "Heizen: Nachlauf" - the
# operating-state reading, not the fault-code reading the register map also
# mentions. Labels are the manual's meaning in the component's snake_case.
#
# Cross-checks worth knowing: 516 is the defrost status, so a `19 0A` = 1
# episode should coincide with "defrost_active" here; 289 reports current
# limitation (relevant on 230 V units); 255/256 are the air-inlet limits
# (heating and DHW stop above 43 C, cooling above 46 C, below -20 C / 15 C).
STATUS_CODES = {
    34: "heating_frost_protection",
    100: "standby",
    101: "heating_compressor_off",
    102: "heating_compressor_blocked",
    103: "heating_compressor_starting",
    104: "heating_compressor_active",
    107: "heating_compressor_run_on",
    111: "cooling_compressor_off",
    112: "cooling_compressor_blocked",
    113: "cooling_compressor_starting",
    114: "cooling_compressor_active",
    117: "cooling_compressor_run_on",
    125: "heating_backup_heater_active",
    132: "dhw_compressor_blocked",
    133: "dhw_compressor_starting",
    134: "dhw_compressor_active",
    135: "dhw_backup_heater_active",
    137: "dhw_compressor_run_on",
    141: "heating_backup_heater_off",
    142: "heating_backup_heater_blocked",
    151: "dhw_backup_heater_off",
    152: "dhw_backup_heater_blocked",
    173: "utility_lockout",
    176: "external_power_limit_active",
    202: "purge_program_active",
    203: "actuator_test_active",
    212: "regulator_connection_lost",
    240: "compressor_oil_too_cold",
    252: "fan_1_blocked",
    255: "fan_1_air_inlet_too_high",
    256: "fan_1_air_inlet_too_low",
    260: "fan_2_blocked",
    272: "building_circuit_head_limit_active",
    273: "building_circuit_flow_temperature_too_low",
    275: "building_circuit_flow_rate_too_low",
    276: "building_circuit_s20_open",
    277: "building_circuit_pump_fault",
    280: "inverter_compressor_fault",
    281: "inverter_mains_voltage_fault",
    282: "inverter_overtemperature_fault",
    283: "defrost_time_too_long",
    284: "defrost_flow_temperature_too_low",
    285: "compressor_outlet_temperature_too_low",
    286: "hot_gas_switch_open",
    287: "fan_1_wind",
    288: "fan_2_wind",
    289: "current_limit_active",
    290: "compressor_start_delay_active",
    302: "high_pressure_switch_open",
    303: "compressor_outlet_temperature_too_high",
    304: "evaporation_temperature_too_low",
    305: "condensation_temperature_too_low",
    306: "evaporation_temperature_too_high",
    308: "condensation_temperature_too_high",
    312: "return_temperature_too_low_for_start",
    314: "return_temperature_too_high_for_start",
    351: "backup_heater_flow_temperature_too_high",
    516: "defrost_active",
    575: "inverter_internal_fault",
    581: "inverter_connection_lost",
    590: "four_way_valve_position_fault",
}

# Enum selectors, exposed as text sensors. A code number in HA hides the state
# and makes the entity look like a broken measurement, so these publish the
# member name. `labels` holds only the members we have a source for - every one
# of these sets is still open, and an unmapped code is published as its number
# so a new member shows up in the log and in HA instead of being folded into a
# guess.
#
# `decode` overrides the payload-length guess for the registers whose reply
# carries a word plus FF padding (AUTO would see 10 value bytes and call it an
# opaque array).
#
# name -> (reg, type, decode, label, labels {code: text}, icon)
ENUM_REGISTERS = {
    # 48 0D: one value byte. A MODE/DEMAND value, not the compressor state - it
    # read 01 while the compressor was at 0 rev/s. The manual's sensor/actuator
    # test lists this as T.1.02 "Vorrangumschaltventil Warmwasser: Heizen -
    # Warmwasser", which is exactly what the two observed codes mean. Standby,
    # cooling, defrost and fault codes are unobserved on this selector.
    "operating_state": (
        0x48,
        0x0D,
        "u8",
        "Operating State (HMU)",
        {1: "heating", 5: "dhw"},
        "mdi:state-machine",
    ),
    # 49 0D: the active heating circuit, identified on 2026-11-05 by correlating a
    # full day of captures - value 2 appeared in 9 samples and every one of them
    # was inside a DHW charge (53 0D = dhw_compressor_active, flow 43-59 C,
    # compressor 50 rev/s), while 1 appeared in 50 samples covering heating,
    # run-on, off and standby. So it mirrors the demand/valve position with its own
    # codes: 1 = heating, 2 = dhw. `48 0D` carries the same distinction as 1/5.
    # Decode stays AUTO: the reply width was never measured for this selector.
    # (The map documents `49 0A`; the gateway polls `0D` - the same type-byte
    # mismatch we track for 5B/AC/BC/C4.)
    "active_circuit": (
        0x49,
        0x0D,
        "auto",
        "Active Circuit (49 0D)",
        {1: "heating", 2: "dhw"},
        "mdi:swap-horizontal",
    ),
    # 53 0D: two value bytes (68 00 = 104) plus eight FF padding bytes, i.e. the
    # device's "S.<code>" operating status. Publishing it as a text sensor keeps
    # a bare code from rendering as a measurement ("104.0").
    "operating_status_code": (
        0x53,
        0x0D,
        "u16",
        "Operating Status Code (53 0D)",
        STATUS_CODES,
        "mdi:list-status",
    ),
}
