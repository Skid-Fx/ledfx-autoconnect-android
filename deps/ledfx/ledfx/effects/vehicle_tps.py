"""TPS vehicle effect — OBD-II service 01 PID 11."""
import voluptuous as vol
from ledfx.effects.vehicle_shared import VehicleEffect


class VehicleTPSEffect(VehicleEffect):
    NAME = 'TPS'
    CATEGORY = 'Vehicle'
    FIELD = 'throttle_percent'
    STROBE_FIELD = 'strobe_throttle_percent'
    DEMO_FIELD = 'demo_throttle_percent'
    CONFIG_SCHEMA = VehicleEffect.CONFIG_SCHEMA.extend({
        vol.Optional('strobe_throttle_percent', default=90, description='Strobe Trigger (throttle percent)'): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
        vol.Optional('demo_throttle_percent', default=45, description='Simulated throttle position (%)'): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
        vol.Optional('min_throttle_percent', default=0.0, description='Throttle lower color threshold'): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=20.0)),
        vol.Optional('max_throttle_percent', default=100.0, description='Max TPS fixed at 100 percent'): vol.All(vol.Coerce(float), vol.Range(min=5.0, max=100.0)),
    })

    def normalized(self, value):
        low = self._config['min_throttle_percent']
        target = self._config['strobe_throttle_percent'] if self._config['strobe_enabled'] else self._config['max_throttle_percent']
        high = max(low + 1.0, float(target))
        return (value - low) / (high - low)

VEHICLE_TUNING_REVISION = 'step238-20261119'
