import esphome.codegen as cg
from esphome.components import text_sensor
import esphome.config_validation as cv
from esphome.const import CONF_ICON, CONF_ID, CONF_NAME
from esphome.types import ConfigType

import esphome.components.vaillant_vrc720 as vrc720
from . import CONF_HEAT_PUMP_ID, VaillantHeatPump, vaillant_ns
from .registers import BYTE_REGISTERS, CONF_REGISTER, ENUM_REGISTERS, REGISTER_TARGETS

DEPENDENCIES = ["vaillant_heatpump"]

CONF_TARGET_ADDRESS = "address"

# Keys of the `decode` column in ENUM_REGISTERS -> B509Decode enum members.
B509_DECODES = {"auto": "AUTO", "u8": "U8", "u16": "U16"}

HeatPumpTextSensor = vaillant_ns.class_(
    "HeatPumpTextSensor", text_sensor.TextSensor, cg.Component
)


def _inject_defaults(config):
    """Name and icon come from the register table."""
    name = config[CONF_REGISTER]
    if name in ENUM_REGISTERS:
        config.setdefault(CONF_NAME, ENUM_REGISTERS[name][3])
        config.setdefault(CONF_ICON, ENUM_REGISTERS[name][5])
    else:
        config.setdefault(CONF_NAME, BYTE_REGISTERS[name][3])
        config.setdefault(CONF_ICON, "mdi:help-circle-outline")
    return config


_PLATFORM_SCHEMA = (
    text_sensor.text_sensor_schema(HeatPumpTextSensor)
    .extend(
        {
            cv.GenerateID(CONF_HEAT_PUMP_ID): cv.use_id(VaillantHeatPump),
            cv.Required(CONF_REGISTER): cv.one_of(
                *BYTE_REGISTERS, *ENUM_REGISTERS, lower=True
            ),
            cv.Optional(CONF_TARGET_ADDRESS): vrc720.validate_target_address,
        }
    )
    .prepend_extra(_inject_defaults)
)

CONFIG_SCHEMA = _PLATFORM_SCHEMA


async def to_code(config: ConfigType) -> None:
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    parent = await cg.get_variable(config[CONF_HEAT_PUMP_ID])
    cg.add(var.set_parent(parent))

    name = config[CONF_REGISTER]
    if name in ENUM_REGISTERS:
        reg, type_, decode, _, labels, _ = ENUM_REGISTERS[name]
        cg.add(
            var.set_register(
                reg,
                type_,
                cg.RawExpression(f"esphome::vaillant::B509Decode::{B509_DECODES[decode]}"),
            )
        )
        for code, label in sorted(labels.items()):
            cg.add(var.add_enum_label(code, label))
        cg.add(var.set_enum(True))
    else:
        reg, type_, _, _ = BYTE_REGISTERS[name]
        cg.add(
            var.set_register(reg, type_, cg.RawExpression("esphome::vaillant::B509Decode::AUTO"))
        )

    target = config.get(CONF_TARGET_ADDRESS, REGISTER_TARGETS.get(name, 0))
    if target:
        cg.add(var.set_target_address(target))

    await text_sensor.register_text_sensor(var, config)
