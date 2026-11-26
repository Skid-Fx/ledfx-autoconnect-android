"""Persistent, source-specific Bluetooth worker feeding the source-neutral vehicle_data bridge.

No Bluetooth IO runs in a LedFx effect render callback or the HTTP request loop.
A single worker owns a single RFCOMM socket. Unsupported or timed-out ECU
measurements are unavailable (None), never fabricated as zero.
"""
import logging
import re
import threading
import time
from ledfx.vehicle_data import publish, snapshot

_LOG = logging.getLogger(__name__)
_PIDS = (
    ('010C', 'engine_rpm'),
    ('0111', 'throttle_percent'),
    ('010D', 'vehicle_speed_kmh'),
    ('0142', 'ecu_voltage'),
)
_EMPTY = {field: None for _, field in _PIDS}
_SPP_UUID = '00001101-0000-1000-8000-00805F9B34FB'


class VehicleLiveWorker:
    """Manage the live adapter connection without blocking the HTTP/UI thread."""

    def __init__(self):
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread = None
        self._socket = None
        self._bluetooth_connected = False
        self._address = None
        self._state = 'stopped'
        self._error = None
        self._ecu_seen = False
        self._last_ecu = None
        self._protocol = 'elm327'
        self._revlink_bridge = None

    def status(self):
        with self._lock:
            if self._protocol == 'revlink' and self._revlink_bridge:
                self._revlink_bridge.tick()
                if not self._revlink_bridge.ecu_receiving:
                    self._last_ecu = None
            active = self._thread is not None and self._thread.is_alive()
            # STEP 233: independent, live Bluetooth link and ECU data
            # states; don't report a historic PID response as current data.
            running = active and not self._stop.is_set()
            elapsed = (time.monotonic() - self._last_ecu
                       if self._last_ecu is not None else None)
            ecu_recent = bool(running and self._bluetooth_connected
                              and elapsed is not None
                              and elapsed <= (
                                  0.75 if self._protocol == 'revlink'
                                  else 6.0
                              ))
            return {
                'running': running,
                'bluetooth_connected': running and self._bluetooth_connected,
                'state': self._state,
                'address': self._address,
                'protocol': self._protocol,
                'error': self._error,
                'ecu_responding': ecu_recent,
                'seconds_since_ecu_response': (
                    round(time.monotonic() - self._last_ecu, 1)
                    if self._last_ecu is not None else None
                ),
                'measurements': snapshot(),
            }

    def start(self, address, protocol='elm327'):
        if protocol not in ('elm327', 'revlink'):
            raise ValueError('Unsupported vehicle protocol')
        if not isinstance(address, str) or not re.fullmatch(
            r'[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}', address
        ):
            raise ValueError('Invalid Bluetooth MAC address')
        address = address.upper()
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                if (self._address == address
                        and self._protocol == protocol
                        and not self._stop.is_set()):
                    return self.status()
                raise RuntimeError('Existing Bluetooth session is still stopping or using another adapter')
            self._stop.clear()
            self._bluetooth_connected = False
            self._address = address
            self._protocol = protocol
            self._revlink_bridge = None
            self._error = None
            self._ecu_seen = False
            self._last_ecu = None
            self._state = 'connecting'
            publish(_EMPTY)
            self._thread = threading.Thread(
                target=self._run, args=(address, protocol),
                name='LedFx-RevLink' if protocol == 'revlink'
                else 'LedFx-OBD-II', daemon=True
            )
            self._thread.start()
        return self.status()

    def stop(self):
        """Return immediately; closing the socket interrupts blocking Android IO."""
        with self._lock:
            self._stop.set()
            self._bluetooth_connected = False
            self._state = 'stopping'
            sock = self._socket
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass
        publish(_EMPTY)
        return self.status()

    def _update(self, state, error=None):
        with self._lock:
            self._state = state
            self._error = error

    def _run(self, address, protocol):
        from android_bluetooth import elm327_exchange, decode_obd2_measurement
        try:
            from jnius import autoclass
            Adapter = autoclass('android.bluetooth.BluetoothAdapter')
            UUID = autoclass('java.util.UUID')
        except Exception as exc:
            self._update('error', 'Android Bluetooth unavailable: %s' % exc)
            publish(_EMPTY)
            return
        while not self._stop.is_set():
            sock = None
            timer = None
            try:
                self._update('connecting')
                adapter = Adapter.getDefaultAdapter()
                if adapter is None or not adapter.isEnabled():
                    raise RuntimeError('Bluetooth is disabled')
                device = adapter.getRemoteDevice(address)
                sock = device.createRfcommSocketToServiceRecord(UUID.fromString(_SPP_UUID))
                with self._lock:
                    self._socket = sock
                # The timer closes stalled Android RFCOMM connect calls.
                timer = threading.Timer(12.0, sock.close)
                timer.daemon = True
                timer.start()
                try:
                    sock.connect()
                    with self._lock:
                        self._bluetooth_connected = True
                finally:
                    timer.cancel()
                    timer = None
                if self._stop.is_set():
                    break
                outgoing = sock.getOutputStream()
                incoming = sock.getInputStream()
                if protocol == 'revlink':
                    from ledfx.revlink_bridge import RevLinkBridge

                    bridge = RevLinkBridge(publish=publish)
                    with self._lock:
                        self._revlink_bridge = bridge

                    # Buffered Java line reading avoids thousands of
                    # individual Python-to-Java calls per second.
                    Reader = autoclass('java.io.InputStreamReader')
                    Buffered = autoclass('java.io.BufferedReader')
                    reader = Buffered(Reader(incoming, 'UTF-8'))

                    self._update('receiving')

                    while not self._stop.is_set():
                        line = reader.readLine()
                        if line is None:
                            raise RuntimeError(
                                'RevLink Bluetooth stream ended'
                            )

                        # Prevent oversized records from reaching JSON.
                        if len(line) > 8192:
                            continue

                        events = bridge.feed(
                            line.encode('utf-8') + b'\n'
                        )

                        with self._lock:
                            if bridge.ecu_receiving:
                                self._last_ecu = time.monotonic()
                                self._ecu_seen = True
                            else:
                                self._last_ecu = None

                        # No AT commands or PID requests are ever sent
                        # to RevLink.

                else:
                    # Initialize once per connection, not once per PID.
                    for command, timeout in (
                        ('ATZ', 8.0), ('ATE0', 4.0), ('ATL0', 4.0),
                        ('ATS0', 4.0), ('ATH0', 4.0), ('ATSP0', 4.0),
                    ):
                        result = elm327_exchange(outgoing, incoming, command, timeout=timeout)
                        if not result['prompt_received']:
                            raise RuntimeError('%s did not return ELM327 prompt' % command)
                        if command != 'ATZ' and 'OK' not in result['response'].upper():
                            raise RuntimeError('%s was not accepted' % command)
                        if self._stop.is_set():
                            break
                    if self._stop.is_set():
                        break
                    self._update('polling')
                    while not self._stop.is_set():
                        saw_valid_ecu = False
                        for pid, field in _PIDS:
                            if self._stop.is_set():
                                break
                            # A missing ECU can take longer than a normal PID reply.
                            result = elm327_exchange(outgoing, incoming, pid, timeout=3.0)
                            if not result['prompt_received']:
                                publish({field: None})
                                raise RuntimeError('%s timed out waiting for ECU' % pid)
                            value = decode_obd2_measurement(pid, result['response'])
                            publish({field: value})
                            if value is not None:
                                saw_valid_ecu = True
                                with self._lock:
                                    self._ecu_seen = True
                                    self._last_ecu = time.monotonic()
                        if saw_valid_ecu:
                            self._update('polling')
                        # No blocking on user interactions; this only sleeps worker thread.
                        self._stop.wait(0.15 if saw_valid_ecu else 0.5)
            except Exception as exc:
                if not self._stop.is_set():
                    self._update('reconnecting', '%s: %s' % (type(exc).__name__, exc))
                    _LOG.warning('Vehicle OBD-II connection retry: %s', exc)
            finally:
                if timer is not None:
                    timer.cancel()
                if sock is not None:
                    try:
                        sock.close()
                    except Exception:
                        pass
                with self._lock:
                    self._bluetooth_connected = False
                    if self._socket is sock:
                        self._socket = None
                if self._revlink_bridge is not None:
                    self._revlink_bridge.disconnect()
                    with self._lock:
                        self._revlink_bridge = None
                        self._last_ecu = None
                publish(_EMPTY)
            # A missing/unplugged ECU must not cause rapid reconnection loops.
            if not self._stop.is_set():
                self._stop.wait(2.0)
        self._update('stopped')


worker = VehicleLiveWorker()
