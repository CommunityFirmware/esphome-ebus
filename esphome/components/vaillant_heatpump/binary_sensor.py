import esphome.codegen as cg
from esphome.components import binary_sensor
import esphome.config_validation as cv
from esphome.const import CONF_ICON, CONF_ID, CONF_NAME
from esphome.types import ConfigType

import esphome.components.vaillant_vrc720 as vrc720
from . import CONF_HEAT_PUMP_ID, VaillantHeatPump, vaillant_ns
from .registers import BINARY_ICONS, BINARY_REGISTERS, REGISTER_TARGETS

DEPENDENCIES = ["vaillant_heatpump"]

CONF_REGISTER = "register"
CONF_TARGET_ADDRESS = "address"

HeatPumpBinarySensor = vaillant_ns.class_(
    "HeatPumpBinarySensor", binary_sensor.BinarySensor, cg.Component
)


def _inject_defaults(config):
    name = config[CONF_REGISTER]
    config.setdefault(CONF_NAME, BINARY_REGISTERS[name][2])
    config.setdefault(CONF_ICON, BINARY_ICONS.get(name, "mdi:toggle-switch"))
    return config


_PLATFORM_SCHEMA = (
    binary_sensor.binary_sensor_schema(HeatPumpBinarySensor)
    .extend(
        {
            cv.GenerateID(CONF_HEAT_PUMP_ID): cv.use_id(VaillantHeatPump),
            cv.Required(CONF_REGISTER): cv.one_of(*BINARY_REGISTERS, lower=True),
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
    reg, type_, _ = BINARY_REGISTERS[name]
    cg.add(var.set_register(reg, type_))

    target = config.get(CONF_TARGET_ADDRESS, REGISTER_TARGETS.get(name, 0))
    if target:
        cg.add(var.set_target_address(target))

    await binary_sensor.register_binary_sensor(var, config)
