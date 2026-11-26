# LedFx AutoConnect for Android — SkidFx

**Music-reactive and vehicle-reactive LED lighting, directly from your Android device.**

LedFx AutoConnect combines the powerful LedFx audio-reactive
effects engine with intelligent WLED connectivity and real-time
automotive lighting control.

Designed for home lighting, custom vehicles, drift cars, show
cars, performance vehicles and motorsport applications.

## Download

Download the latest Android APK from:

**[Download LedFx AutoConnect](https://github.com/Skid-Fx/ledfx-autoconnect-android/releases/latest)**

## Features

### Audio-Reactive Lighting

- The complete LedFx audio-reactive effects library.
- Run LedFx directly on a compatible Android device.
- React to supported phone audio, including music and video.
- Real-time control of WLED-powered LED lighting.
- Customizable effects, colours, gradients and presets.
- Android background service support.

### Intelligent WLED Connectivity

- Automatically reconnect to previously configured WLED
  controllers when their IP addresses change.
- Recover controller connections after supported network changes.
- Discover WLED controllers on Wi-Fi and phone hotspot networks.
- Display controller names, IP addresses and WLED versions.
- Identify controllers that have already been added.
- Monitor discovery progress and cancel scans when required.
- Retain saved controller configurations.

Manual WLED discovery and automatic reconnection operate
independently, allowing previously configured controllers to
recover their connections without user intervention.

### Bluetooth Vehicle Integration

Connect supported vehicle data interfaces directly to
LedFx AutoConnect.

- Bluetooth Low Energy (BLE) OBD-II connectivity.
- Veepeak OBDCheck BLE adapter support.
- SkidFx RevLink Bluetooth Classic connectivity.
- Discover, add and manage Bluetooth devices.
- Save multiple adapters and select the active device.
- Automatically restore the saved device selection.
- Independent Bluetooth connection and ECU data indicators.
- Live vehicle telemetry through the Inspect Data interface.

Supported vehicle measurements, where available:

| Measurement | Application |
| --- | --- |
| Engine RPM | Engine-speed-reactive lighting |
| Vehicle speed | Speed-reactive lighting |
| Throttle position | Throttle-reactive lighting |
| ECU voltage | Live vehicle voltage monitoring |

### Vehicle-Reactive Lighting Effects

A dedicated Vehicle effects category provides three
automotive lighting effects:

| Effect | Function |
| --- | --- |
| RPM | Lighting responds to engine speed |
| SPEED | Lighting responds to vehicle speed |
| TPS | Lighting responds to throttle position |

Vehicle effects include:

- Configurable operating ranges.
- Customizable colour gradients.
- Adjustable strobe activation thresholds.
- Selectable strobe colours.
- Configurable minimum values for RPM and TPS.
- Live vehicle data smoothing and validation.
- Lockable effect settings.
- Persistent effect configurations.

Create custom shift lights, throttle-reactive accents,
speed-reactive underglow and other dynamic automotive
lighting effects.

## SkidFx RevLink — Direct CAN Bus Integration

**Connect your engine management system directly to your lighting.**

SkidFx RevLink is a dedicated CAN-to-Bluetooth interface
designed to bring real-time engine and vehicle data into
LedFx AutoConnect without requiring a conventional
OBD-II adapter.

### ECU Integration Platforms

- **Holley Terminator X**
- **Holley Terminator X Max**
- **Link ECU**
- Additional aftermarket ECU and vehicle CAN bus platforms.

RevLink development includes direct CAN integration with
Holley Terminator X Max. Link ECU and additional CAN
platforms are targeted as compatibility expands.

Available measurements depend on the ECU, CAN protocol
and supported RevLink firmware.

### RevLink Features

- Direct vehicle CAN bus communication.
- Wireless Bluetooth communication with LedFx AutoConnect.
- Real-time vehicle telemetry.
- Engine RPM, throttle and speed-reactive lighting.
- Customizable gradients and strobe effects.
- Integration with WLED-powered automotive lighting.
- Designed for performance vehicles, drift cars,
  custom builds and motorsport applications.

SkidFx RevLink extends LedFx beyond traditional
music-reactive lighting, allowing lighting to respond
directly to vehicle performance.

RevLink hardware is separate from the Android application.

## Follow SkidFx

Follow **[@skid_fx_ on Instagram](https://www.instagram.com/skid_fx_/)**

See automotive lighting projects, custom electronics,
SkidFx RevLink demonstrations, product updates and
new developments.

## Installation

1. Download the latest APK from the GitHub Releases page.
2. Open the downloaded APK on your Android device.
3. Allow installation from the selected source if prompted.
4. Launch LedFx AutoConnect.
5. Grant the required audio, network and Bluetooth permissions.
6. Add your WLED controllers and supported Bluetooth devices.
7. Select and configure your preferred lighting effects.

Existing installations can normally be upgraded without
losing saved settings when the APK signing identity matches.

## Build from Source

The Android application, customized LedFx backend, React
frontend, build automation and required custom recipes
are maintained together in this repository.

See **[BUILDING.md](BUILDING.md)** for the complete
development environment setup, dependency installation,
Android compilation, APK verification and installation
instructions.

## Source and Credits

- [SkidFx LedFx AutoConnect](https://github.com/Skid-Fx/ledfx-autoconnect-android)
- [LedFx upstream](https://github.com/LedFx/LedFx)
- [Original Android port by broccoliboy](https://github.com/broccoliboy/ledfx-android)
- [SkidFx Instagram](https://www.instagram.com/skid_fx_/)

LedFx is developed by the LedFx community.

This independent, unofficial Android build uses the LedFx
2.1.5 engine with SkidFx Android and automotive enhancements.

All applicable upstream copyright notices and licenses
remain in effect.

Vehicle-reactive lighting is intended for appropriate
automotive, show and motorsport applications. Observe
applicable lighting regulations when operating on public roads.
