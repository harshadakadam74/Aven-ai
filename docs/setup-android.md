# Android setup

The Flutter source and Android Gradle project are already in this repository.
Do not run `flutter create` over this project; it can replace platform files.

## Requirements

- Flutter with Dart 3.3 or newer
- Android Studio or Android SDK command-line tools
- An Android emulator or a phone with USB debugging

Check the toolchain:

```powershell
flutter --version
flutter doctor -v
```

## Network permissions

The main manifest grants Internet access for app builds:

`android\app\src\main\AndroidManifest.xml`

For local development over plain HTTP, debug and profile manifests enable
cleartext traffic. Do not enable cleartext traffic in the main manifest or a
release build. Production deployments should use HTTPS.

## Test and build

From `apps\android`:

```powershell
flutter pub get
flutter analyze
flutter test
flutter build apk --debug
```

The debug APK is written to
`build\app\outputs\flutter-apk\app-debug.apk`.

The Android home screen uses a dark control-deck layout with a backend health
card and bottom navigation for Home, AI Console and Settings. Chat and server
configuration are available; Android voice input is still not implemented.

## Connect to the backend

Start the backend on the PC and enter its address and `AVEN_AI_API_KEY` in the
app's Settings screen. The key is stored using Android secure storage.

- **Emulator:** `http://10.0.2.2:8000`
- **Physical phone over USB:** run `adb reverse tcp:8000 tcp:8000`, then use
  `http://127.0.0.1:8000`.
- **Physical phone over Wi-Fi:** use the PC's private-network address. This
  requires binding the backend to the LAN and allowing it through the private
  network firewall. Plain HTTP exposes traffic on that network; use this only
  for temporary development and prefer USB reverse forwarding.

## Current limits

- Android chat requires a reachable backend; there is no Android offline
  command engine.
- Opening applications is intentionally disabled for API callers.
- Android microphone input, speech output and wake-word support are not yet
  implemented. Background listening will require a user-visible foreground
  service and platform permissions.
- Release builds require a production signing configuration.
