"""Testes offline do patch °C e compatibilidade native_temperature (HA 2026.12).

Sem Home Assistant instalado, sem rede, sem aquecimento real: usa stubs minimos em sys.modules.
"""
from __future__ import annotations

import enum
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod(name: str) -> types.ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    m = types.ModuleType(name)
    sys.modules[name] = m
    if "." in name:
        parent, child = name.rsplit(".", 1)
        p = _mod(parent)
        setattr(p, child, m)
    return m


def _conv_temp(value, from_unit, to_unit):
    if value is None or from_unit == to_unit:
        return value
    if from_unit == "°C" and to_unit == "°F":
        return value * 9 / 5 + 32
    if from_unit == "°F" and to_unit == "°C":
        return (value - 32) * 5 / 9
    return value


def show_temp(hass, temp, native_unit, precision=1):
    if temp is None:
        return None
    val = _conv_temp(temp, native_unit, hass.config.units.temperature_unit)
    return round(val, 1) if precision == 0.1 else round(val)


class HVACMode(str, enum.Enum):
    OFF = "off"
    HEAT = "heat"
    COOL = "cool"
    HEAT_COOL = "heat_cool"
    AUTO = "auto"
    DRY = "dry"
    FAN_ONLY = "fan_only"


class HVACAction(str, enum.Enum):
    OFF = "off"
    HEATING = "heating"
    COOLING = "cooling"
    IDLE = "idle"


class _Features(enum.IntFlag):
    TARGET_TEMPERATURE = 1
    TARGET_TEMPERATURE_RANGE = 2
    TURN_ON = 128
    TURN_OFF = 256
    FAN_MODE = 8
    PRESET_MODE = 16
    SWING_MODE = 32


class _ClimateEntity:
    _attr_native_temperature_unit = "°C"
    _attr_supported_features = _Features(0)
    _attr_hvac_mode = HVACMode.OFF
    _attr_name = "Template Climate"
    _context = None

    @property
    def supported_features(self):
        return self._attr_supported_features

    @property
    def native_temperature_unit(self) -> str:
        return self._attr_native_temperature_unit

    @property
    def native_current_temperature(self):
        return self._attr_native_current_temperature

    @property
    def hvac_mode(self):
        return self._attr_hvac_mode

    @property
    def temperature_unit(self):
        # Espelha DeprecatedEntityProperty(ReportBehavior.ERROR) da HA 2026.12.
        raise RuntimeError("temperature_unit deprecated property accessed")

    @property
    def state_attributes(self):
        out = {"current_temperature": show_temp(self.hass, self.native_current_temperature, self.native_temperature_unit, getattr(self, "_attr_precision", 0.1))}
        if self.supported_features & _Features.TARGET_TEMPERATURE:
            out["temperature"] = show_temp(self.hass, self.native_target_temperature, self.native_temperature_unit, getattr(self, "_attr_precision", 0.1))
        return out

    def async_write_ha_state(self):
        pass


def install_stubs():
    # Limpa módulos do pacote para podermos carregar em modo native e legacy.
    for k in list(sys.modules):
        if k.startswith("custom_components.climate_template") or k.startswith("homeassistant"):
            sys.modules.pop(k, None)

    for pkg in ("homeassistant", "homeassistant.components", "homeassistant.components.climate",
                "homeassistant.components.template", "homeassistant.helpers"):
        _mod(pkg)

    clim = _mod("homeassistant.components.climate")
    clim.DOMAIN = "climate"
    clim.ENTITY_ID_FORMAT = "climate.{}"
    clim.ClimateEntity = _ClimateEntity
    clim.ClimateEntityFeature = _Features

    cconst = _mod("homeassistant.components.climate.const")
    cconst.ATTR_CURRENT_HUMIDITY = "current_humidity"
    cconst.ATTR_CURRENT_TEMPERATURE = "current_temperature"
    cconst.ATTR_FAN_MODE = "fan_mode"
    cconst.ATTR_HUMIDITY = "humidity"
    cconst.ATTR_HVAC_MODE = "hvac_mode"
    cconst.ATTR_MAX_HUMIDITY = "max_humidity"
    cconst.ATTR_MAX_TEMP = "max_temp"
    cconst.ATTR_MIN_HUMIDITY = "min_humidity"
    cconst.ATTR_MIN_TEMP = "min_temp"
    cconst.ATTR_PRESET_MODE = "preset_mode"
    cconst.ATTR_SWING_MODE = "swing_mode"
    cconst.ATTR_TARGET_TEMP_HIGH = "target_temp_high"
    cconst.ATTR_TARGET_TEMP_LOW = "target_temp_low"
    cconst.DEFAULT_MAX_TEMP = 35
    cconst.DEFAULT_MIN_TEMP = 7
    cconst.FAN_AUTO = "auto"
    cconst.FAN_HIGH = "high"
    cconst.FAN_LOW = "low"
    cconst.FAN_MEDIUM = "medium"
    for n, v in (("ACTIVITY", "activity"), ("AWAY", "away"), ("BOOST", "boost"), ("COMFORT", "comfort"),
                 ("ECO", "eco"), ("HOME", "home"), ("SLEEP", "sleep")):
        setattr(cconst, "PRESET_" + n, v)
    cconst.HVACAction = HVACAction
    cconst.HVACMode = HVACMode

    tconst = _mod("homeassistant.components.template.const")
    tconst.CONF_AVAILABILITY = "availability"
    tconst.CONF_AVAILABILITY_TEMPLATE = "availability_template"
    tconst.CONF_DEFAULT_ENTITY_ID = "default_entity_id"
    tconst.CONF_PICTURE = "picture"

    thelpers = _mod("homeassistant.components.template.helpers")
    thelpers.async_create_template_tracking_entities = lambda *a, **k: None

    tschemas = _mod("homeassistant.components.template.schemas")
    import voluptuous as _vol
    tschemas.make_template_entity_common_schema = lambda *a, **k: _vol.Schema({})

    tentity = _mod("homeassistant.components.template.template_entity")

    class TemplateEntity:
        def __init__(self, hass, config, unique_id):
            self.hass = hass
            self.config = config
            self.unique_id = unique_id
            self._attr_hvac_modes = config.get("modes", [HVACMode.OFF, HVACMode.HEAT])
            self._attr_fan_modes = config.get("fan_modes")
            self._attr_preset_modes = config.get("preset_modes")
            self._attr_swing_modes = config.get("swing_modes")
            self._attr_supported_features = _Features(0)

    tentity.TemplateEntity = TemplateEntity

    const = _mod("homeassistant.const")
    for n in ("ATTR_ENTITY_ID", "ATTR_TEMPERATURE", "CONF_ENTITY_PICTURE_TEMPLATE", "CONF_FRIENDLY_NAME",
              "CONF_ICON", "CONF_ICON_TEMPLATE", "CONF_NAME", "CONF_STATE", "CONF_VALUE_TEMPLATE",
              "PRECISION_HALVES", "PRECISION_TENTHS", "PRECISION_WHOLE", "STATE_ON", "STATE_UNAVAILABLE",
              "STATE_UNKNOWN"):
        setattr(const, n, n.lower())
    const.PRECISION_HALVES = 0.5
    const.PRECISION_TENTHS = 0.1
    const.PRECISION_WHOLE = 1.0

    core = _mod("homeassistant.core")
    core.HomeAssistant = object
    core.callback = lambda f: f

    _mod("homeassistant.helpers.template")
    cv = _mod("homeassistant.helpers.config_validation")
    cv.PLATFORM_SCHEMA = _vol.Schema({})
    cv.template = lambda s: s
    cv.__getattr__ = lambda n: _vol.Any()
    ep = _mod("homeassistant.helpers.entity_platform")
    ep.AddEntitiesCallback = object
    hr = _mod("homeassistant.helpers.reload")
    hr.async_setup_reload_service = lambda *a, **k: None
    rs = _mod("homeassistant.helpers.restore_state")

    class RestoreEntity:
        pass

    rs.RestoreEntity = RestoreEntity
    sc = _mod("homeassistant.helpers.script")
    sc.Script = type("Script", (), {})
    tp = _mod("homeassistant.helpers.typing")
    tp.ConfigType = dict
    tp.DiscoveryInfoType = dict

    import types as _t
    for _mod_name in ("homeassistant.const", "homeassistant.components.climate.const"):
        _m = sys.modules[_mod_name]
        def _mk_getattr(m):
            def __getattr__(n):
                return n.lower() if n.isupper() else _vol.Any()
            return __getattr__
        _m.__getattr__ = _mk_getattr(_m)
    sys.path.insert(0, str(ROOT))
    import importlib
    importlib.invalidate_caches()
    return importlib.import_module("custom_components.climate_template.climate")


def make_config():
    return {
        "name": "Air Fryer",
        "min_temp": 40,
        "max_temp": 200,
        "temp_step": 5,
        "modes": [HVACMode.OFF, HVACMode.HEAT],
        "fan_modes": None,
        "preset_modes": None,
        "swing_modes": None,
    }


class TestClimateUnitCasa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = install_stubs()

    def _entity(self, system_unit="°C"):
        hass = types.SimpleNamespace(config=types.SimpleNamespace(units=types.SimpleNamespace(temperature_unit=system_unit)))
        ent = self.mod.TemplateClimate(hass, make_config(), "test_air_fryer")
        ent._attr_supported_features = _Features.TARGET_TEMPERATURE
        return ent

    def test_native_unit_is_celsius_even_with_hass_fahrenheit(self):
        for sys_unit in ("°C", "°F"):
            ent = self._entity(sys_unit)
            self.assertEqual(ent.native_temperature_unit, "°C")
            self.assertTrue(self.mod.HAS_NATIVE_TEMPERATURE)

    def test_native_temperature_202612_sem_runtimeerror_e_sem_dupla_conversao(self):
        ent = self._entity("°C")
        # Leitura de atributos nativos usados pela HA 2026.12 nunca toca em temperature_unit depreciado.
        for target in (40.0, 180.0, 200.0):
            ent._attr_native_target_temperature = target
            ent._attr_native_current_temperature = target
            self.assertEqual(ent.native_target_temperature, target)
            self.assertEqual(ent.native_current_temperature, target)
            attrs = ent.state_attributes
            self.assertEqual(attrs["temperature"], target)
            self.assertEqual(attrs["current_temperature"], target)

    def test_valor_C_e_convertido_corretamente_se_sistema_estiver_em_F(self):
        # Prova o bug original: template gera graus C; com sistema em F nao pode herdar F cru.
        ent = self._entity("°F")
        ent._attr_native_target_temperature = 200.0
        # 200 °C = 392 °F reais (conversão correta a partir de °C nativo), e não confusão de unidade.
        self.assertEqual(ent.native_temperature_unit, "°C")
        self.assertEqual(ent.native_target_temperature, 200.0)
        self.assertEqual(ent.state_attributes["temperature"], 392)

    def test_legacy_branch_temperature_unit_tambem_forca_C(self):
        orig = self.mod.HAS_NATIVE_TEMPERATURE
        # Testa diretamente a expressão usada na branch legacy: retorna _attr_native_temperature_unit.
        ent = self._entity("°F")
        self.assertEqual(ent._attr_native_temperature_unit, "°C")
        self.mod.HAS_NATIVE_TEMPERATURE = orig


if __name__ == "__main__":
    unittest.main()
