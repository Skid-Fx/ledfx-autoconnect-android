"""RPM vehicle effect — OBD-II service 01 PID 0C.

Idle and upper RPM thresholds are manually configured. No automatic learning.
"""
import voluptuous as vol
from ledfx.effects.vehicle_shared import VehicleEffect


class VehicleRPMEffect(VehicleEffect):
    NAME = 'RPM'
    CATEGORY = 'Vehicle'
    FIELD = 'engine_rpm'
    STROBE_FIELD = 'strobe_rpm'
    DEMO_FIELD = 'demo_rpm'
    CONFIG_SCHEMA = VehicleEffect.CONFIG_SCHEMA.extend({
        vol.Optional('strobe_rpm', default=5800, description='Redline (strobe trigger RPM)'): vol.All(vol.Coerce(int), vol.Range(min=0, max=12000)),
        vol.Optional('demo_rpm', default=3200, description='Simulated engine RPM'): vol.All(vol.Coerce(int), vol.Range(min=0, max=12000)),
        vol.Optional('idle_rpm', default=750, description='Manual idle RPM baseline'): vol.All(vol.Coerce(int), vol.Range(min=0, max=1500)),
        vol.Optional('redline_rpm', default=6500, description='Max RPM for gradient when strobe disabled'): vol.All(vol.Coerce(int), vol.Range(min=1500, max=12000)),
    })

    def normalized(self, value):
        idle = float(self._config['idle_rpm'])
        target = self._config['strobe_rpm'] if self._config['strobe_enabled'] else self._config['redline_rpm']
        upper = max(idle + 1.0, float(target))
        return (value - idle) / (upper - idle)

VEHICLE_TUNING_REVISION = 'step238-20261119'
