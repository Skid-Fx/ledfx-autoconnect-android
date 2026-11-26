# Building SkidFx LedFx AutoConnect for Android

## Purpose

This guide describes how to reconstruct the Android
application build environment on a fresh Windows PC,
compile the application, verify the APK, install it
on an Android device and publish a GitHub release.

The application uses LedFx engine 2.1.5 with a customized
Android application, Python backend and React frontend.

All required custom application source, build recipes,
patches and automation scripts are maintained together
in this repository.

SkidFx RevLink hardware and firmware are separate
commercial product components and are not required
to compile the Android application.

The documented toolchain has successfully built the
application in the established development environment.
A complete build from a newly installed operating system
has not yet been independently validated.

## 1. Install Windows and WSL2

Use a 64-bit Windows 10 or Windows 11 PC with
hardware virtualization enabled.

Recommended resources:

- 16 GB RAM or more.
- At least 100 GB of available storage.
- Reliable internet connection.

Open Windows PowerShell as Administrator:

```powershell
wsl --install -d Ubuntu-22.04
```

Restart Windows if requested.

Launch Ubuntu 22.04 and create a Linux username and
password when prompted.

Verify WSL configuration from Windows PowerShell:

```powershell
wsl --update
wsl --list --verbose
```

Ubuntu-22.04 should report WSL version 2.

If necessary:

```powershell
wsl --set-version Ubuntu-22.04 2
```

All subsequent Linux build commands must be run inside
Ubuntu unless explicitly identified as PowerShell commands.

Keep the project inside the Linux filesystem under
your home directory, not under /mnt/c.

## 2. Install Ubuntu system dependencies

Open Ubuntu and run:

```bash
sudo apt update
sudo apt upgrade -y

sudo apt install -y \
    git curl wget ca-certificates \
    build-essential \
    autoconf automake libtool \
    pkg-config cmake ninja-build meson \
    patch patchelf \
    zip unzip \
    openjdk-17-jdk \
    python3 python3-dev python3-venv \
    python3.11 \
    libffi-dev libssl-dev \
    libncurses5-dev libncursesw5-dev \
    libtinfo5 zlib1g-dev \
    libnl-3-200 libnl-genl-3-200 \
    adb
```

Verify the system tools:

```bash
git --version
java -version
gcc --version
make --version
python3 --version
```

Java must be version 17.

The Ubuntu system Python is separate from the project
Python and Android-target Python.

Do not replace Ubuntu's system Python or modify the
/usr/bin/python3 system symlink.

If a package cannot be located, verify that the Ubuntu
22.04 package repositories are configured correctly.

## 3. Install uv and project Python

Install the verified uv release:

```bash
curl -LsSf https://astral.sh/uv/0.13.7/install.sh | sh

export PATH="$HOME/.local/bin:$PATH"
```

Ensure the user-level executable directory is available
in subsequent Ubuntu terminal sessions.

```bash
grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' ~/.bashrc ||
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
```

Install the verified project Python version:

```bash
uv python install 3.12.16
uv python install --default 3.12.16
```

Verify:

```bash
uv --version
python3.12 --version
```

Expected versions:

- uv 0.13.7
- Python 3.12.16

The application build environment uses Python 3.12.
Python-for-Android builds its own Python 3.11 interpreter
for native compilation and Android packaging.

Do not mix packages between these environments.

## 4. Download the complete project

```bash
mkdir -p ~/AndroidBuilds
cd ~/AndroidBuilds

git clone \
    --branch skidfx-autoconnect \
    https://github.com/Skid-Fx/ledfx-autoconnect-android.git \
    ledfx-android-upstream

cd ledfx-android-upstream
```

Verify:

```bash
git branch --show-current
git log -1 --oneline
git status --short
```

Expected branch:

```text
skidfx-autoconnect
```

The customized backend and frontend are included
in this repository.

No separate SkidFx backend or frontend repository
and no Git submodules are required.

To reproduce a particular published release, check out
its corresponding Git release tag instead of building
the latest development branch.

## 5. Verified build toolchain

| Component | Verified version |
| --- | --- |
| Ubuntu | 22.04.5 LTS |
| Project Python | 3.12.16 |
| uv | 0.13.7 |
| Buildozer | 1.6.1.dev0 |
| Java | OpenJDK 17 |
| Android SDK | API 36 |
| Android build tools | 37.0.0 |
| Android NDK | r28c / 28.2.13676358 |
| p4a host Python | 3.11.5 |
| Project CMake | 4.4.4 |
| Project NumPy | 2.3.0 |
| NVM | 0.40.3 |
| Node.js | 22 (verified 22.23.4) |
| Yarn Classic | 1.22.22 |
| LedFx engine | 2.1.5 |
| Android package | com.skidfx.ledfxautoconnect |
| Android ABIs | armeabi-v7a, arm64-v8a |

### Pinned external repositories

Buildozer:

- https://github.com/kivy/buildozer
- Revision: 76bac28545c66bbcc671d49aca553a747d69608e

Python-for-Android:

- https://github.com/broccoliboy/python-for-android
- Revision: c02cf781a0d3d232eb4ffbeaf580cc82cf2bd65f

These repositories are downloaded by the dependency
management and build preparation scripts.

Do not substitute arbitrary newer revisions.

### Dependency lock files

Preserve the following files:

```text
uv.lock
deps/ledfx/uv.lock
deps/ledfx/frontend/yarn.lock
```

The root pyproject.toml and uv.lock define the
project's Python build environment.

The frontend package.json and yarn.lock define
the frontend dependencies.

The build automation installs additional verified
native build tools where required.

### Native host Python dependencies

The following versions were observed in the working
Python-for-Android host Python 3.11.5 environment:

```text
build==1.6.1
Cython==3.1.8
meson-python==0.22.1
ninja==1.11.1.1
numpy==2.4.6
setuptools==84.2.1
wheel==0.48.0
packaging==26.3
pyproject_hooks==1.3.3
```

These are reference versions for recovery and diagnosis.
They are not instructions to install these packages
into Ubuntu's system Python or the project Python.

The native build recipes manage the separate p4a
host interpreter and its dependencies.

Not every native dependency is independently locked,
so a fresh build may resolve some transitive dependencies
differently from the established environment.

## 6. Android signing key recovery

IMPORTANT: A matching Android signing key is required
to install future APKs as updates to existing installations.

The established APK build uses Android debug signing.

The existing signing key is normally located at:

```text
~/.android/debug.keystore
```

Maintain a secure offline backup of the original
keystore used to sign the distributed APKs.

Never commit or upload this file to a public repository.

Restore the original key before compiling an APK
intended to update existing installations.

```bash
mkdir -p ~/.android
chmod 700 ~/.android
```

Copy the privately backed-up debug.keystore into
that directory and restrict access:

```bash
chmod 600 ~/.android/debug.keystore
```

Do not overwrite an existing key without confirming
which signing identity must be retained.

If the original signing key is lost, a newly generated
key cannot normally be used to update existing
installations of the application.

A clean installation may then be required, potentially
resulting in loss of saved application settings.

Keep the package identifier unchanged.

## 7. Prepare the complete build environment

From the repository root:

```bash
uv sync --frozen --python 3.12.16
source .venv/bin/activate
```

Run the automated preparation:

```bash
set -o pipefail

./scripts/build_android.sh --prepare-only \
    2>&1 | tee prepare-android.log
```

The preparation script:

- Initializes the pinned project Python environment.
- Checks and installs CMake 4.4.4.
- Checks and installs project NumPy 2.3.0.
- Downloads the pinned Python-for-Android revision.
- Applies Android manifest corrections.
- Applies WebView cache corrections.
- Validates custom native compilation recipes.
- Checks available native host Python dependencies.
- Applies required audio compilation fixes.
- Installs NVM and Node.js 22 when necessary.
- Installs Yarn Classic 1.22.22 when necessary.
- Installs locked frontend dependencies.
- Runs TypeScript validation.

The preparation-only operation does not compile
the final Android APK.

Some native host checks are deferred on a completely
fresh machine until Python-for-Android has compiled
its host interpreter.

Do not proceed if preparation reports an error.

## 8. Build the Android APK

From the repository root:

```bash
set -o pipefail

./scripts/build_android.sh \
    2>&1 | tee android-build.log
```

The first complete build must download and compile
the Android SDK, NDK and native dependencies.

Follow any legitimate Android SDK setup prompts.
Review the applicable SDK licenses.

The verified toolchain uses:

```text
Android SDK API 36
Android build tools 37.0.0
Android NDK r28c
```

These are the observed working versions. The current
Buildozer configuration may obtain some versions
through toolchain defaults rather than explicit pins.

Check the downloaded versions before distributing
a fresh recovery build.

The build script also:

- Compiles the customized React frontend.
- Synchronizes the frontend into the Python package.
- Synchronizes WLED discovery and Bluetooth APIs.
- Synchronizes Bluetooth configuration support.
- Synchronizes Vehicle and RevLink Python modules.
- Refreshes cached Android receiver bytecode.
- Compiles both supported Android architectures.
- Verifies the generated Android manifest.
- Verifies the packaged Android receiver.
- Verifies the packaged Vehicle code.

Expected APK:

```text
bin/ledfxautoconnect-2.1.5-armeabi-v7a_arm64-v8a-debug.apk
```

The APK filename contains the underlying LedFx version.

The SkidFx public release identifier is managed separately.

The main build script also saves detailed Buildozer
output in:

```text
icon-fix-build.log
```

The Android debug APK is the established sideloadable
distribution format for this project.

## 9. Verify the actual APK

From the repository root:

```bash
source .venv/bin/activate

APK="bin/ledfxautoconnect-2.1.5-armeabi-v7a_arm64-v8a-debug.apk"

test -s "$APK"
sha256sum "$APK"
```

Run RevLink protocol and bridge regression tests:

```bash
python3 -m unittest discover \
    -s scripts \
    -p 'test_revlink_*.py' -v
```

Run frontend validation:

```bash
(
    cd deps/ledfx/frontend
    ./node_modules/.bin/tsc --noEmit --pretty false
)
```

Validate shell scripts:

```bash
for script in scripts/*.sh; do
    bash -n "$script" || break
done
```

Verify the packaged Android receiver:

```bash
python3 scripts/verify_apk_receiver.py "$APK"
```

The main build script automatically verifies Vehicle
modules inside both Android ABI bundles using the
appropriate native Python interpreter.

Verify the APK signature:

```bash
APKSIGNER="$HOME/.buildozer/android/platform/android-sdk/build-tools/37.0.0/apksigner"

"$APKSIGNER" verify --print-certs "$APK"
```

Compare the SHA-256 signing certificate digest against
a known previously distributed APK.

The APK file SHA-256 checksum and signing certificate
SHA-256 digest are different values serving different
purposes.

A successful compilation is not sufficient by itself.
Complete the physical Android device tests before release.

## 10. Install the APK on an Android device

### Install Android platform tools on Windows

Download the official Android SDK Platform-Tools:

https://developer.android.com/tools/releases/platform-tools

Extract the Windows platform-tools package and add
its directory to the Windows PATH environment variable.

Open a new Windows PowerShell window:

```powershell
adb version
```

### Copy the APK to Windows

From Ubuntu:

```bash
read -r -p "Windows Downloads path (WSL format): " WIN_DOWNLOADS

test -d "$WIN_DOWNLOADS" &&
    cp -v \
    bin/ledfxautoconnect-2.1.5-armeabi-v7a_arm64-v8a-debug.apk \
    "$WIN_DOWNLOADS/LedFx-AutoConnect-Test.apk"
```

For example, enter a path in the form:

```text
/mnt/c/Users/YOUR_WINDOWS_USERNAME/Downloads
```

Use your actual Windows Downloads location.

This method does not depend on Windows executable
interoperability being available inside WSL.

### Enable wireless Android debugging

On a compatible Android device:

1. Enable Developer Options.
2. Enable Wireless Debugging.
3. Connect the phone and PC to the same network.
4. Open Pair device with pairing code.
5. Note the temporary pairing address, port and code.

In Windows PowerShell:

```powershell
adb pair PHONE_IP:PAIRING_PORT
```

Enter the displayed pairing code when requested.

Connect using the separate wireless debugging
connection address and port:

```powershell
adb connect PHONE_IP:DEBUG_PORT
adb devices
```

Pairing and connection ports may be different and
can change between sessions.

### Install while preserving application data

From Windows PowerShell:

```powershell
adb devices

$device = Read-Host "Enter the current ADB device identifier"
$apk = "$env:USERPROFILE\Downloads\LedFx-AutoConnect-Test.apk"

adb -s $device install -r $apk
```

Use the actual APK path if Downloads is redirected.

Expected installation result:

```text
Success
```

Restart the application:

```powershell
adb -s $device shell am force-stop com.skidfx.ledfxautoconnect

adb -s $device shell monkey -p com.skidfx.ledfxautoconnect -c android.intent.category.LAUNCHER 1
```

Do not clear application data or uninstall merely to
refresh the frontend.

Installation with the matching signing identity
should preserve saved application configurations.

## 11. Functional release testing

Before publishing a release, verify the following
on a physical Android device.

### Android application

- Application launches successfully.
- Background service operates correctly.
- Audio permissions and audio-reactive effects work.
- LED output continues during normal screen-off operation.
- Frontend updates correctly after APK installation.
- Existing configurations survive application upgrades.

### WLED connectivity

- Previously configured controllers reconnect.
- Automatic IP recovery works.
- Manual discovery works on supported Wi-Fi networks.
- Manual discovery works on supported hotspot networks.
- Already-added devices are identified.
- Selecting a device populates its IP address.
- Cancelling discovery leaves existing settings unchanged.
- Multiple configured controllers operate correctly.

### Bluetooth vehicle integration

- Bluetooth permissions are handled correctly.
- Supported Bluetooth adapters can be discovered and saved.
- Veepeak OBDCheck BLE connectivity works.
- SkidFx RevLink connectivity works.
- Bluetooth connection status is displayed correctly.
- ECU data availability is displayed independently.
- Live supported measurements appear in Inspect Data.
- Disconnects and stale measurements are handled safely.

### Vehicle effects

- RPM effect operates correctly.
- SPEED effect operates correctly.
- TPS effect operates correctly.
- Gradients scale correctly across configured ranges.
- Strobe thresholds and colours operate correctly.
- Settings can be locked.
- Settings persist after application restart.
- Existing audio effects remain unaffected.
- Lighting output remains stable during vehicle data updates.

Only advertise ECU and vehicle compatibility that has
been independently verified.

### Release identification

- Displayed SkidFx version matches the intended release.
- The GitHub update checker uses the correct release version.
- The latest release download link is correct.

## 12. Publish a GitHub release

GitHub repository:

https://github.com/Skid-Fx/ledfx-autoconnect-android

Public downloads:

https://github.com/Skid-Fx/ledfx-autoconnect-android/releases

### Install GitHub CLI

Install GitHub CLI using the official instructions:

https://github.com/cli/cli/blob/trunk/docs/install_linux.md

Verify and authenticate:

```bash
gh --version
gh auth login
gh auth status
```

Never put authentication tokens into scripts,
documentation or Git commits.

### Prepare release source

The SkidFx release version is defined in:

```text
deps/ledfx/frontend/src/config/skidfxRelease.ts
```

The build-label automation is maintained in:

```text
scripts/update_build_label.py
```

The build label is generated automatically from
SKIDFX_VERSION in skidfxRelease.ts.

### Development build

```bash
set -o pipefail
./scripts/build_android.sh 2>&1 | tee android-build.log
```

Development builds display a timestamped development
label derived from the configured SkidFx version.

### Public release build

```bash
set -o pipefail
SKIDFX_RELEASE_BUILD=1 ./scripts/build_android.sh \
    2>&1 | tee android-release-build.log
```

Public release builds display the configured SkidFx
version without a development suffix or timestamp.

For example, release v2.1.5-android.4 displays
2.1.5-android.4 inside the application.

The underlying Android APK filename continues to use
the LedFx engine version.

Functionally test the final release APK before publishing.

Review all Git changes:

```bash
git status --short
git diff --check
git diff --stat
```

Stage only approved source, documentation and required
frontend assets.

Review the staged contents before committing:

```bash
git diff --cached --check
git diff --cached --stat
git diff --cached --name-status
```

Commit and push the approved source to the
skidfx-autoconnect branch.

Do not publish an APK built from source that differs
from its corresponding Git release commit.

### Prepare downloadable release assets

Set TAG to the approved release identifier.

```bash
read -r -p "Release tag, including v prefix: " TAG

mkdir -p ~/SkidFx_Releases

RELEASE_DIR="$HOME/SkidFx_Releases"

NAME="LedFx-AutoConnect-${TAG}.apk"

cp \
    bin/ledfxautoconnect-2.1.5-armeabi-v7a_arm64-v8a-debug.apk \
    "$RELEASE_DIR/$NAME"

(
    cd "$RELEASE_DIR"
    sha256sum "$NAME" > "$NAME.sha256"
    sha256sum -c "$NAME.sha256"
)
```

Prepare release notes describing the functionality
included in the release.

### Create the GitHub release

After the source has been committed and pushed:

```bash
COMMIT="$(git rev-parse HEAD)"

gh release create "$TAG" \
    "$RELEASE_DIR/$NAME" \
    "$RELEASE_DIR/$NAME.sha256" \
    --repo Skid-Fx/ledfx-autoconnect-android \
    --target "$COMMIT" \
    --title "LedFx AutoConnect for Android $TAG" \
    --draft \
    --notes-file "$RELEASE_DIR/release-notes.md"
```

Create release-notes.md in RELEASE_DIR before
running this command.

Review the draft on GitHub and publish when approved.

Verify the release:

```bash
gh release view "$TAG" \
    --repo Skid-Fx/ledfx-autoconnect-android
```

Download the published APK and checksum into a
separate directory and run sha256sum -c against
the downloaded checksum file.

Preserve previous releases for rollback.

## 13. Source and build automation inventory

### Project directories

| Directory | Purpose |
| --- | --- |
| src/ | Android application and native interfaces |
| deps/ledfx/ | Customized LedFx backend |
| deps/ledfx/frontend/ | React and TypeScript frontend |
| deps/ledfx/ledfx_frontend/ | Compiled frontend assets |
| recipes/ | Custom Android compilation recipes |
| scripts/ | Build automation and verification |
| bin/ | Local generated APKs |
| .buildozer/ | Local Android build cache |
| .venv/ | Local Python build environment |

### Primary build scripts

| Script | Purpose |
| --- | --- |
| build_android.sh | Main Android build entry point |
| prepare_android_build.sh | Pinned p4a and Android preparation |
| prepare_frontend.sh | Frontend dependencies and compilation |
| update_build_label.py | Application build identification |
| patch_android_manifest.py | Android manifest corrections |
| patch_webview_cache.py | Frontend refresh compatibility |
| sync_android_receiver.py | Android receiver synchronization |
| compile_android_receiver.py | Android receiver bytecode |
| sync_wled_scan_api.py | WLED API synchronization |
| sync_bluetooth_api.py | Bluetooth API synchronization |
| sync_bluetooth_config.py | Bluetooth configuration synchronization |
| sync_verify_vehicle.py | Vehicle code synchronization and verification |
| audit_build_interpreters.py | Build interpreter validation |
| prepare_aubio.py | Native audio compilation preparation |
| verify_android_manifest.py | Android manifest verification |
| verify_apk_receiver.py | Packaged receiver verification |
| p4a_hook.py | Python-for-Android packaging hook |

### Maintenance and testing scripts

| Script | Purpose |
| --- | --- |
| test_revlink_bridge.py | RevLink bridge regression tests |
| test_revlink_protocol.py | RevLink protocol regression tests |
| audit_project_cleanup.sh | Repository cleanup inspection |
| install_android_wsl.sh | Development installation helper |
| update_icons.py | Android icon generation |
| clean_ledfx.py | Repository maintenance helper |

The development installation helper is not required
for fresh recovery. Use the documented Windows
PowerShell ADB installation procedure.

Do not run cleanup utilities as routine build steps.

### Custom compilation recipes

Preserve the entire recipes directory.

It includes custom Android, Pillow, NumPy, Pyjnius,
audio processing, network discovery and LedFx
compilation recipes.

Required patches include:

```text
recipes/Pillow/setup.py.patch
recipes/aubio-ledfx/android-cross-python.patch
```

Do not replace these recipes with standard upstream
versions without verifying the resulting APK.

## 14. Troubleshooting and disaster recovery

### Preserve working caches

Do not delete the following as a first response
to a build error:

```text
.buildozer/
.venv/
node_modules/
Gradle caches
Python-for-Android native build directories
```

A cached build can be repaired without rebuilding
every native dependency.

Read the complete build log before modifying anything.

### Python version conflicts

The project Python and p4a native host interpreter
serve different purposes.

Verify the active interpreter:

```bash
which python3
python3 --version
```

Do not install native build dependencies into
an arbitrary interpreter.

### Frontend changes not appearing

The build automation applies WebView cache
corrections and synchronizes compiled assets.

Check the actual APK contents, rather than only
the frontend source or staging directories.

Android Python modules may be packaged as .pyc
files inside per-architecture libpybundle.so archives.

Do not uninstall or clear application data solely
to resolve a frontend refresh problem.

### Signing mismatch

If Android refuses to install an update, compare
the signing certificate with a previously working APK.

Restore the correct original signing key.

Do not generate a replacement signing key unless
a new installation identity is intentionally required.

### What belongs in Git

Keep:

- Android application source.
- Customized LedFx backend.
- Customized React frontend.
- Required compiled frontend assets.
- Dependency definitions and lock files.
- Custom recipes and patches.
- Build automation and verification scripts.
- Automated tests and documentation.

Do not commit:

- APK files or Android build caches.
- Installed Python environments.
- Installed Node.js dependencies.
- SDK, NDK or Gradle installations.
- Downloaded external toolchain repositories.
- Private signing keys or credentials.
- Development logs and temporary backups.
- Personal device identifiers or computer-specific paths.

APK files belong in GitHub Releases.

### Essential private backups

Maintain secure backups of:

- The original Android APK signing key.
- Any credentials needed to access private project resources.
- Important application configurations, where appropriate.

A complete WSL distribution backup is optional and
can provide a faster recovery path:

From Windows PowerShell, using a secure destination:

```powershell
wsl --shutdown
wsl --export Ubuntu-22.04 D:\Backups\SkidFx-Ubuntu.tar
```

Adjust the destination to an existing secure folder.

A WSL backup can contain credentials, signing keys,
personal information and other private data.

Never publish a WSL distribution backup.

## Credits

- LedFx: https://github.com/LedFx/LedFx
- Original Android port:
  https://github.com/broccoliboy/ledfx-android
- SkidFx:
  https://github.com/Skid-Fx/ledfx-autoconnect-android
- Instagram: https://www.instagram.com/skid_fx_/

All applicable upstream copyright notices and
licenses remain in effect.
