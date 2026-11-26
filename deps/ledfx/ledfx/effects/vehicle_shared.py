"""Shared Vehicle effect renderer for RPM, SPEED, and TPS.

The existing LedFx gradient picker controls the output palette. When a saved
vehicle effect is activated, the shared Bluetooth worker starts automatically.
No Bluetooth I/O or network calls run from render().
"""
import logging
import math
import time

import numpy as np
import voluptuous as vol

from ledfx.color import parse_color, validate_color
from ledfx.effects import Effect
from ledfx.effects.gradient import GradientEffect
from ledfx.vehicle_data import snapshot

_LOG = logging.getLogger(__name__)


@Effect.no_registration
class VehicleEffect(GradientEffect):
    CATEGORY = 'Vehicle'
    FIELD = None
    DEMO_FIELD = None
    # STEP 235: threshold-as-gradient-max, in the effect's measurement units.
    STROBE_FIELD = None
    # Keep legacy fields valid for existing configs, but replace their controls
    # with the standard LedFx gradient picker.
    HIDDEN_KEYS = ['low_color', 'mid_color', 'high_color', 'demo_period', 'strobe_threshold']
    CONFIG_SCHEMA = GradientEffect.CONFIG_SCHEMA.extend({
        vol.Optional('low_color', default='blue', description='Legacy low color'): validate_color,
        vol.Optional('mid_color', default='green', description='Legacy middle color'): validate_color,
        vol.Optional('high_color', default='red', description='Legacy high color'): validate_color,
        vol.Optional('smoothing', default=0.0, description='Vehicle reading smoothing'): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=0.98)),
        vol.Optional('demo_mode', default=False, description='Use manual simulated sensor value'): bool,
        vol.Optional('demo_period', default=7.0, description='Legacy demo cycle period'): vol.All(vol.Coerce(float), vol.Range(min=2.0, max=30.0)),
        vol.Optional('strobe_enabled', default=False, description='Enable strobe; threshold becomes gradient maximum'): bool,
        vol.Optional('strobe_color', default='#FFFFFF', description='High-reading flash color'): validate_color,
        vol.Optional('background_color', default='#000000', description='BG Color during strobe'): validate_color,
        vol.Optional('strobe_threshold', default=0.95, description='Normalized level at which strobe starts'): vol.All(vol.Coerce(float), vol.Range(min=0.50, max=1.0)),
        vol.Optional('strobe_hz', default=7.0, description='Strobe flashes per second'): vol.All(vol.Coerce(float), vol.Range(min=1.0, max=20.0)),
        vol.Optional('settings_locked', default=False, description='Lock Vehicle tuning controls'): bool,
    })

    def _ensure_vehicle_worker(self):
        """Start once, nonblocking, using saved adapter (never a hardcoded MAC)."""
        if self._config.get('demo_mode'):
            return
        try:
            from ledfx.vehicle_live import worker
            sensors = self._ledfx.config.get('bluetooth_sensors', [])
            for sensor in sensors:
                if not isinstance(sensor, dict) or sensor.get('source', 'paired') != 'paired':
                    continue
                address = sensor.get('address')
                if address:
                    worker.start(address)
                    return
        except (ValueError, RuntimeError) as exc:
            # Another virtual/Inspect Data may already own the sole adapter.
            _LOG.warning('Vehicle monitoring could not start: %s', exc)
        except Exception:
            _LOG.exception('Vehicle monitoring startup failed')

    def on_activate(self, pixel_count):
        # STEP 273: Add BG Color through LedFx once.
        self.background_mode = "additive"
        self._ensure_vehicle_worker()

    def config_updated(self, config):
        """Invalidate palette and react to Demo Mode being switched off."""
        super().config_updated(config)
        # During initial Effect.__init__, update_config() runs before activation.
        if getattr(self, '_active', False) and not self._config.get('demo_mode'):
            self._ensure_vehicle_worker()


    # STEP 238: approved Vehicle tuning. Keep legacy saved configs usable and
    # clamp crossing sliders in the backend as well as in the UI.
    def update_config(self, config):
        config = dict(config or {})
        current = getattr(self, '_config', {}) or {}
        def number(key, default):
            try:
                value = float(config.get(key, current.get(key, default)))
                return value if math.isfinite(value) else float(default)
            except (TypeError, ValueError, OverflowError):
                return float(default)

        if self.FIELD == 'engine_rpm':
            idle = max(0, min(1500, int(number('idle_rpm', 750))))
            maximum = max(1500, min(12000, int(number('redline_rpm', 6500))))
            maximum = max(maximum, idle + 100)
            trigger = max(idle + 100, min(maximum, int(number('strobe_rpm', 5800))))
            config.update(idle_rpm=idle, redline_rpm=maximum, strobe_rpm=trigger)
        elif self.FIELD == 'vehicle_speed_kmh':
            maximum = max(10.0, min(200.0, number('max_speed_kmh', 160)))
            trigger = max(0, min(maximum, int(number('strobe_speed_kmh', 120))))
            config.update(max_speed_kmh=maximum, strobe_speed_kmh=trigger)
        elif self.FIELD == 'throttle_percent':
            minimum = max(0.0, min(20.0, number('min_throttle_percent', 0)))
            trigger = max(minimum + 10.0, min(100.0,
                number('strobe_throttle_percent', 90)))
            config.update(min_throttle_percent=minimum,
                          max_throttle_percent=100.0,
                          strobe_throttle_percent=int(math.ceil(trigger)))
        # STEP 280: Reserved Vehicle controls are visible but locked.
        # Always neutralize legacy values before the parent processes
        # the configuration. Other LedFx effects are unaffected.
        config.update({
            'blur': 0.0,
            'smoothing': 0.0,
            'mirror': False,
            'flip': False,
            'gradient_roll': 0.0,
        })
        return super().update_config(config)

    def normalized(self, value):
        raise NotImplementedError

    def render(self):
        # STEP 233: manual Vehicle simulation uses the *same* processing
        # path as ECU data. Each child class declares its own correctly ranged
        # demo field and slider (RPM, SPEED km/h, or TPS percent).
        if self._config['demo_mode']:
            value = self._config[self.DEMO_FIELD]
        else:
            value = snapshot().get(self.FIELD)
        if value is None:
            self.pixels[:] = 0
            return
        fraction = self.normalized(value)

        fraction = max(0.0, min(1.0, float(fraction)))
        # Use the latest Vehicle measurement without temporal smoothing.

        # Reuse LedFx's existing gradient parser/curve, not custom color stops.
        color = np.asarray(self.get_gradient_color(np.asarray([fraction])), dtype=float)
        self.pixels[:] = np.clip(color.reshape(3), 0.0, 255.0)

        # Strobe uses the raw measurement and preserves sharp transitions.
        # Strobe compares the raw measurement, not the smoothed fraction.
        # At threshold, the gradient has reached its endpoint.
        # STEP 238: approved Vehicle tuning — strobe REPLACES the gradient.
        # The off-phase is BG Color, NEVER the last gradient color.
        if (self._config['strobe_enabled'] and
                float(value) >= float(self._config[self.STROBE_FIELD])):
            flash_on = (time.monotonic() * self._config['strobe_hz']) % 1.0 < 0.5

            # STEP 273: The parent Effect.get_pixels() adds the
            # configured BG Color * Background Brightness to EVERY frame.
            #
            # ON:  Strobe Color + scaled BG Color
            # OFF: Black + scaled BG Color
            #
            # Do not apply background brightness here a second time.
            if flash_on:
                self.pixels[:] = parse_color(
                    self._config['strobe_color']
                )
            else:
                self.pixels[:] = 0

VEHICLE_TUNING_REVISION = 'step238-20261119'
