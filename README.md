# Flutter Mobile Xbox Robot Controller

An Android app built with Flutter for controlling an Arduino-based robot over Bluetooth Classic. It drives a mecanum wheel base and controls a robotic arm and gripper through an HC-05 serial module. Use the touchscreen or an Xbox controller paired with the phone.

## Features

- **Touch controls** for forward, backward, sideways, and diagonal movement, plus rotation. Hold a direction to move and release it to stop.
- **Arm controls** for the waist, shoulder, elbow, wrist roll, wrist pitch, and gripper.
- **Independent speed sliders** for the wheel base and arm.
- **Servo angle readouts** that estimate motion locally and update when compatible firmware sends angle feedback.
- **Xbox Program Mode** for recording and replaying movement sequences with the A, B, X, and Y buttons.

## Project structure

```text
.
├── android/
│   ├── app/
│   │   ├── build.gradle.kts          # Android app build and signing
│   │   └── src/
│   │       ├── main/
│   │       │   ├── AndroidManifest.xml
│   │       │   ├── kotlin/com/example/robot_arm_controller/
│   │       │   │   └── MainActivity.kt  # Native gamepad event handling
│   │       │   └── res/                 # App icons, themes, and launch screens
│   │       ├── debug/                   # Debug manifest
│   │       └── profile/                 # Profile manifest
│   ├── gradle/wrapper/                 # Gradle distribution configuration
│   ├── build.gradle.kts
│   ├── gradle.properties
│   └── settings.gradle.kts
├── lib/
│   ├── main.dart                       # Flutter UI, Bluetooth, and Xbox controls
│   └── xbox_robot_controller_V2.py     # Optional Windows controller
├── test/
│   └── widget_test.dart
├── analysis_options.yaml
├── pubspec.yaml                        # Flutter dependencies and version
├── pubspec.lock
├── README.md
└── RELEASE_CHECKLIST.md
```

## Android setup

1. Install Flutter and the Android toolchain. Run `flutter doctor` to check your setup.
2. Pair the phone with the HC-05 in Android Bluetooth settings. Pair the Xbox controller with the phone if you plan to use Xbox mode.
3. From the project root, fetch the dependencies and launch the app on an Android device.

   ```sh
   flutter pub get
   flutter run
   ```

4. Grant the requested Bluetooth and location permissions, tap **Connect**, and select the paired HC-05.

To build a release APK, run `flutter build apk --release`. The output is `build/app/outputs/flutter-apk/app-release.apk`.

## Xbox controls

After connecting to the robot, tap **Switch to Xbox** in the app.

| Input | Action |
| --- | --- |
| Left stick | Drive forward or backward, or rotate left or right |
| Right stick | Move the shoulder and elbow |
| LB / RB | Rotate the waist |
| LT / RT | Control the gripper |
| D-pad | Adjust wrist roll and pitch |
| Start | Enter or exit Program Mode |

To record a sequence, press **Start**, choose **A**, **B**, **X**, or **Y**, then move the robot with the controller. Press **Start** again to save the sequence. Press the assigned button to replay it. Recordings are cleared when you exit Xbox mode.

## Optional Windows controller

The [Python controller](lib/xbox_robot_controller_V2.py) connects an Xbox controller on a Windows PC to the HC-05 through its Bluetooth serial COM port. Install its dependencies with `python -m pip install pygame pyserial`, set `BLUETOOTH_PORT` in the script, and run `python lib/xbox_robot_controller_V2.py`.

The Arduino firmware must implement the serial commands defined in [the Flutter app](lib/main.dart).
