"""Android Bluetooth helpers for LedFx AutoConnect.

Bluetooth adapters provide sensor data to LedFx. They are not LED
output devices and must not interfere with WLED streaming.
"""

import logging

_LOGGER = logging.getLogger(__name__)


def get_paired_devices():
    """Return paired Android Bluetooth devices.

    Returns a dictionary suitable for the LedFx JSON API.
    On Android 12+, BLUETOOTH_CONNECT must already be granted.
    This function never requests permissions or starts scanning.
    """
    try:
        from jnius import autoclass

        PythonService = autoclass(
            "org.kivy.android.PythonService"
        )
        BluetoothManager = autoclass(
            "android.bluetooth.BluetoothManager"
        )
        BuildVersion = autoclass("android.os.Build$VERSION")
        PackageManager = autoclass(
            "android.content.pm.PackageManager"
        )

        context = PythonService.mService

        if context is None:
            return {
                "devices": [],
                "error": "Android service is unavailable.",
            }

        if BuildVersion.SDK_INT >= 31:
            permission = "android.permission.BLUETOOTH_CONNECT"
            if (
                context.checkSelfPermission(permission)
                != PackageManager.PERMISSION_GRANTED
            ):
                return {
                    "devices": [],
                    "permission_required": True,
                    "error": "Bluetooth permission is required.",
                }

        manager = context.getSystemService(
            "bluetooth"
        )
        adapter = manager.getAdapter() if manager else None

        if adapter is None:
            return {
                "devices": [],
                "error": "Bluetooth is not supported.",
            }

        if not adapter.isEnabled():
            return {
                "devices": [],
                "error": "Bluetooth is turned off.",
            }

        devices = []

        for device in adapter.getBondedDevices().toArray():
            address = str(device.getAddress())
            name = str(device.getName() or "Unknown device")

            devices.append({
                "name": name,
                "address": address,
                "source": "paired",
            })

        devices.sort(
            key=lambda item: (
                item["name"].lower(),
                item["address"],
            )
        )

        return {
            "devices": devices,
            "permission_required": False,
        }

    except Exception as error:
        _LOGGER.exception(
            "Failed to retrieve paired Bluetooth devices"
        )
        return {
            "devices": [],
            "error": "%s: %s" % (
                type(error).__name__,
                error,
            ),
        }


def request_bluetooth_permission():
    """Ask the Android activity to request Bluetooth access.

    This sends a broadcast to the activity registered in main.py.
    Only the activity displays the Android permission prompt.
    """
    try:
        from jnius import autoclass

        PythonService = autoclass(
            "org.kivy.android.PythonService"
        )
        Intent = autoclass("android.content.Intent")

        service = PythonService.mService

        if service is None:
            return False

        intent = Intent(
            "com.skidfx.ledfxautoconnect.REQUEST_BLUETOOTH_PERMISSION"
        )

        # Restrict delivery to our own Android application.
        intent.setPackage(service.getPackageName())
        service.sendBroadcast(intent)

        return True

    except Exception:
        _LOGGER.exception(
            "Failed to request Bluetooth permission"
        )
        return False




def decode_obd2_measurement(command, response):
    """Decode standard OBD-II Mode 01 responses; None means unavailable.

    These are ECU readings, not adapter voltage. Never turn missing data into
    a zero reading. Accept common ELM327 headers/spacing/line breaks.
    """
    import re

    if not isinstance(response, str):
        return None

    # Match a Mode 01 response (41) and its PID. With headers off, responses
    # are usually spaced hex bytes or a single compact hexadecimal string.
    compact = re.sub(r"\s+", "", response).upper()
    details = {
        "010C": ("410C", 2),  # Engine RPM: (256*A + B) / 4
        "0111": ("4111", 1),  # Throttle position: A * 100 / 255
        "010D": ("410D", 1),  # Vehicle speed: A km/h
        "0142": ("4142", 2),  # Control-module voltage: (256*A + B) / 1000
    }
    if command not in details:
        return None
    header, count = details[command]
    match = re.search(header + r"([0-9A-F]{" + str(count * 2) + r"})", compact)
    if not match:
        return None
    try:
        raw = bytes.fromhex(match.group(1))
    except ValueError:
        return None
    if command == "010C":
        return (256 * raw[0] + raw[1]) / 4.0
    if command == "0111":
        return round(raw[0] * 100.0 / 255.0, 2)
    if command == "010D":
        return float(raw[0])
    return (256 * raw[0] + raw[1]) / 1000.0



def elm327_exchange(output, incoming, command, timeout=5.0):
    """Send one ELM327 command and read until its '>' prompt.

    The connection stays open so multiple commands can share it.
    Returns both the response text and prompt status.
    """
    import time

    # Remove any pending response bytes before a new command.
    while incoming.available() > 0:
        if incoming.read() < 0:
            break

    # ELM327 commands are ASCII terminated by carriage return.
    for value in (command + "\r").encode("ascii"):
        output.write(int(value))
    output.flush()

    response = bytearray()
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        while incoming.available() > 0:
            value = incoming.read()
            if value < 0:
                break
            response.append(value)
            if value == 62:
                break

        if 62 in response:
            break

        time.sleep(0.05)

    return {
        "command": command,
        "response": response.decode(
            "ascii", errors="replace"
        ).strip(),
        "prompt_received": 62 in response,
    }

def probe_spp_adapter(address):
    """Connect to a paired Bluetooth SPP adapter and request its identity.

    This is a temporary, one-shot ELM327 communication probe.
    The socket is always closed, including when an error occurs.
    Call from a worker thread, never from the LedFx event loop.
    """
    import re
    import time
    import threading
    from jnius import autoclass

    if not isinstance(address, str) or not re.fullmatch(
        r"[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}", address
    ):
        return {"connected": False, "error": "Invalid Bluetooth address."}

    socket = None

    try:
        BluetoothAdapter = autoclass("android.bluetooth.BluetoothAdapter")
        UUID = autoclass("java.util.UUID")

        adapter = BluetoothAdapter.getDefaultAdapter()
        if adapter is None or not adapter.isEnabled():
            return {"connected": False, "error": "Bluetooth unavailable."}

        device = adapter.getRemoteDevice(address.upper())
        spp_uuid = UUID.fromString(
            "00001101-0000-1000-8000-00805F9B34FB"
        )

        socket = device.createRfcommSocketToServiceRecord(spp_uuid)

        # The device is already paired.
        # No Bluetooth scanning permission is needed for this connection.

        # Best-effort watchdog: close a stalled RFCOMM socket.
        # Android connection cancellation is not always immediate.
        connection_timer = threading.Timer(12.0, socket.close)
        connection_timer.daemon = True
        connection_timer.start()

        try:
            socket.connect()
        finally:
            connection_timer.cancel()

        output = socket.getOutputStream()
        incoming = socket.getInputStream()

        # Reset the adapter before configuring its serial output.
        reset = elm327_exchange(
            output, incoming, "ATZ", timeout=8.0
        )

        commands = [reset]
        initialized = reset["prompt_received"]

        # Each command must complete before the next begins.
        if initialized:
            for command in ("ATE0", "ATL0", "ATS0", "ATH0", "ATI"):
                result = elm327_exchange(
                    output, incoming, command, timeout=5.0
                )
                commands.append(result)

                if not result["prompt_received"]:
                    initialized = False
                    break

                if command != "ATI" and "OK" not in result["response"].upper():
                    initialized = False
                    break

        # Read voltage at the ELM327 adapter's power input.
        # ATRV works without a connected vehicle ECU.
        voltage = None

        if initialized:
            voltage = elm327_exchange(
                output, incoming, "ATRV", timeout=5.0
            )
            commands.append(voltage)

        # One-shot vehicle data read for the Inspect Data development API.
        # No ECU is expected when the adapter is powered on the bench.
        # Keep missing/unsupported values as None rather than zero.
        obd = {}
        measurements = {
            "engine_rpm": None,
            "throttle_percent": None,
            "vehicle_speed_kmh": None,
            "ecu_voltage": None,
        }
        if initialized:
            # Auto-detect vehicle protocol; no vehicle connection is required
            # for this AT setting, but querying PIDs requires a responding ECU.
            protocol = elm327_exchange(output, incoming, "ATSP0", timeout=3.0)
            commands.append(protocol)
            if protocol["prompt_received"] and "OK" in protocol["response"].upper():
                for command, field, timeout in (
                    ("010C", "engine_rpm", 5.0),
                    ("0111", "throttle_percent", 2.5),
                    ("010D", "vehicle_speed_kmh", 2.5),
                    ("0142", "ecu_voltage", 2.5),
                ):
                    result = elm327_exchange(output, incoming, command, timeout=timeout)
                    obd[command] = result
                    if result["prompt_received"]:
                        measurements[field] = decode_obd2_measurement(
                            command, result["response"]
                        )
                    if not result["prompt_received"]:
                        # A timed-out reply might arrive during the next PID;
                        # stop rather than risk assigning stale data.
                        break

        return {
            "connected": True,
            "response": reset["response"],
            "prompt_received": reset["prompt_received"],
            "initialized": initialized,
            "commands": commands,
            "adapter_voltage_response": (
                voltage["response"] if voltage else None
            ),
            "obd": obd,
            "measurements": measurements,
        }

    except Exception as error:
        _LOGGER.exception("Bluetooth SPP adapter probe failed")
        return {
            "connected": False,
            "error": "%s: %s" % (type(error).__name__, error),
        }

    finally:
        if socket is not None:
            try:
                socket.close()
            except Exception:
                _LOGGER.exception("Failed to close Bluetooth SPP socket")
