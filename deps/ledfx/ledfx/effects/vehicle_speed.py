"""SPEED vehicle effect — OBD-II service 01 PID 0D."""
import voluptuous as vol
from ledfx.effects.vehicle_shared import VehicleEffect


class VehicleSpeedEffect(VehicleEffect):
    NAME = 'SPEED'
    CATEGORY = 'Vehicle'
    FIELD = 'vehicle_speed_kmh'
    STROBE_FIELD = 'strobe_speed_kmh'
    DEMO_FIELD = 'demo_speed_kmh'
    CONFIG_SCHEMA = VehicleEffect.CONFIG_SCHEMA.extend({
        vol.Optional('strobe_speed_kmh', default=120, description='Speed Limit (strobe trigger km/h)'): vol.All(vol.Coerce(int), vol.Range(min=0, max=200)),
        vol.Optional('demo_speed_kmh', default=80, description='Simulated vehicle speed (km/h)'): vol.All(vol.Coerce(int), vol.Range(min=0, max=350)),
        vol.Optional('max_speed_kmh', default=160, description='Speed upper color threshold in km/h'): vol.All(vol.Coerce(float), vol.Range(min=10.0, max=200.0)),
    })

    def normalized(self, value):
        upper = self._config['strobe_speed_kmh'] if self._config['strobe_enabled'] else self._config['max_speed_kmh']
        return value / max(1.0, float(upper))

VEHICLE_TUNING_REVISION = 'step238-20261119'
