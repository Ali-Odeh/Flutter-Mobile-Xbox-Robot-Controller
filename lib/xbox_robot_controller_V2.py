"""
╔══════════════════════════════════════════════════════════╗
║         Xbox → PC → Bluetooth → HC-05 → Arduino         ║
║              Robot Controller - Windows                  ║
╚══════════════════════════════════════════════════════════╝

Installation:
    pip install pygame pyserial

Usage:
    1. Pair HC-05 with your PC via Bluetooth settings
    2. Find the COM port number from Device Manager
    3. Set BLUETOOTH_PORT below to your COM port
    4. Run: python xbox_robot_controller.py
"""


#  Run this in PowerShell:
#  flutter pub get
#  flutter build apk --release

#  APK output path:
#  build/app/outputs/flutter-apk/app-release.apk






import pygame
import serial
import serial.tools.list_ports
import time
import sys

# ══════════════════════════════════════════
#  Settings - change only here
# ══════════════════════════════════════════
BLUETOOTH_PORT    = "COM10"    # HC-05 COM port (check Device Manager)
BAUD_RATE         = 38400     # Must match the Arduino baud rate
DEAD_ZONE         = 0.25      # Stick dead zone threshold (0.0 - 1.0)

# --- HC-05 protection settings ---
# How many milliseconds between each command sent to HC-05.
# HC-05 buffer is small — sending too fast causes it to crash.
# 80ms = ~12 commands/sec, safe for HC-05.
SEND_INTERVAL_MS  = 80

# How many retries before giving up reconnect
RECONNECT_RETRIES = 10

# Seconds to wait between each reconnect attempt
RECONNECT_DELAY   = 2.0

# ══════════════════════════════════════════
#  Command table (matches Arduino code)
# ══════════════════════════════════════════
CMD_STOP              = 0
CMD_MOVE_FORWARD      = 2
CMD_MOVE_BACKWARD     = 7
CMD_SIDEWAYS_LEFT     = 4
CMD_SIDEWAYS_RIGHT    = 5
CMD_ROTATE_LEFT       = 9
CMD_ROTATE_RIGHT      = 10

CMD_SERVO1_POS        = 16   # Waist positive direction
CMD_SERVO1_NEG        = 17   # Waist negative direction
CMD_SERVO2_NEG        = 18   # Shoulder down
CMD_SERVO2_POS        = 19   # Shoulder up
CMD_SERVO3_POS        = 20   # Elbow up
CMD_SERVO3_NEG        = 21   # Elbow down
CMD_SERVO4_NEG        = 22   # Wrist down
CMD_SERVO4_POS        = 23   # Wrist up
CMD_SERVO5_NEG        = 24   # Wrist rotate negative
CMD_SERVO5_POS        = 25   # Wrist rotate positive
CMD_SERVO6_POS        = 26   # Gripper open
CMD_SERVO6_NEG        = 27   # Gripper close

CMD_PICKUP            = 28   # Automatic pickup sequence
CMD_DROP_TRASH        = 29   # Drop on trash side
CMD_DROP_NOT_TRASH    = 30   # Drop on non-trash side

# ══════════════════════════════════════════════════════════
#  Xbox Controller Button Map
#
#  LEFT STICK  (axis 0,1) = Forward/back + rotate left/right
#  RIGHT STICK (axis 2,3) = Arm control (Servo2 Shoulder + Servo3 Elbow)
#  LB  (button 4)         = Waist positive  (Servo1+)
#  RB  (button 5)         = Waist negative  (Servo1-)
#  LT  (axis 4)           = Gripper open    (Servo6+)
#  RT  (axis 5)           = Gripper close   (Servo6-)
#  D-Pad Up/Down          = Wrist rotate    (Servo5)
#  D-Pad Left/Right       = Wrist up/down   (Servo4)
#  BACK  (button 6)       = Emergency STOP
# ══════════════════════════════════════════════════════════


def try_connect(port):
    """
    Try to open the serial port once.
    Returns a Serial object on success, or None on failure.
    """
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=1)
        time.sleep(2)  # Give HC-05 time to establish the connection
        return ser
    except (serial.SerialException, OSError):
        return None


def connect_bluetooth():
    """
    Connect to HC-05 on startup.
    Exits the program if the port cannot be opened.
    """
    print(f"[BT] Connecting to {BLUETOOTH_PORT}...")
    ser = try_connect(BLUETOOTH_PORT)
    if ser:
        print(f"[BT] Connected successfully on {BLUETOOTH_PORT}")
        return ser

    # Connection failed — show available ports to help the user
    print(f"[ERROR] Could not connect on {BLUETOOTH_PORT}")
    print("\n[INFO] Available COM ports:")
    for p in serial.tools.list_ports.comports():
        print(f"   {p.device} - {p.description}")
    print(f"\n[TIP] Update BLUETOOTH_PORT at the top of the file to the correct port")
    sys.exit(1)


def reconnect_bluetooth():
    """
    Automatically try to reconnect to HC-05 after a disconnect.
    Keeps retrying RECONNECT_RETRIES times before giving up.
    Returns a new Serial object on success, or None if all retries fail.
    """
    print(f"\n[BT] Connection lost! Attempting to reconnect...")
    for attempt in range(1, RECONNECT_RETRIES + 1):
        print(f"[BT] Attempt {attempt}/{RECONNECT_RETRIES} ...")
        ser = try_connect(BLUETOOTH_PORT)
        if ser:
            print(f"[BT] Reconnected successfully!")
            return ser
        time.sleep(RECONNECT_DELAY)

    print("[ERROR] Could not reconnect after all attempts.")
    print("[TIP]   Make sure the robot is powered on and HC-05 LED is blinking.")
    return None


def get_axis_safe(joystick, axis_id):
    """Read a joystick axis and apply dead zone filtering."""
    try:
        val = joystick.get_axis(axis_id)
        return val if abs(val) > DEAD_ZONE else 0.0
    except pygame.error:
        return 0.0


def get_button_safe(joystick, btn_id):
    """Read a joystick button safely."""
    try:
        return joystick.get_button(btn_id)
    except pygame.error:
        return 0


def determine_command(joystick):
    """
    Determine which command to send based on the current controller state.
    Priority: emergency/special buttons > arm control > robot drive
    """
    # --- Emergency stop ---
    if get_button_safe(joystick, 6):    # BACK = emergency stop
        return CMD_STOP

    # --- Waist control (LB / RB) ---
    if get_button_safe(joystick, 4):    # LB = Waist positive
        return CMD_SERVO1_POS
    if get_button_safe(joystick, 5):    # RB = Waist negative
        return CMD_SERVO1_NEG

    # --- Gripper control (LT / RT) ---
    lt = get_axis_safe(joystick, 4)     # LT = open gripper
    rt = get_axis_safe(joystick, 5)     # RT = close gripper
    if lt > 0.3:
        return CMD_SERVO6_POS
    if rt > 0.3:
        return CMD_SERVO6_NEG

    # --- Wrist control via D-Pad (reversed layout) ---
    hat = joystick.get_hat(0) if joystick.get_numhats() > 0 else (0, 0)
    if hat[1] == 1:     # D-Pad Up = Wrist rotate positive
        return CMD_SERVO5_POS
    if hat[1] == -1:    # D-Pad Down = Wrist rotate negative
        return CMD_SERVO5_NEG
    if hat[0] == -1:    # D-Pad Left = Wrist down
        return CMD_SERVO4_NEG
    if hat[0] == 1:     # D-Pad Right = Wrist up
        return CMD_SERVO4_POS

    # --- Right Stick = Shoulder + Elbow ---
    rx = get_axis_safe(joystick, 2)
    ry = get_axis_safe(joystick, 3)
    if ry < -DEAD_ZONE:     # Stick up = Shoulder up
        return CMD_SERVO2_POS
    if ry > DEAD_ZONE:      # Stick down = Shoulder down
        return CMD_SERVO2_NEG
    if rx > DEAD_ZONE:      # Stick right = Elbow positive
        return CMD_SERVO3_POS
    if rx < -DEAD_ZONE:     # Stick left = Elbow negative
        return CMD_SERVO3_NEG

    # --- Left Stick = Forward/backward + rotate left/right ---
    lx = get_axis_safe(joystick, 0)
    ly = get_axis_safe(joystick, 1)

    if abs(ly) >= abs(lx):
        if ly < -DEAD_ZONE:
            return CMD_MOVE_FORWARD
        if ly > DEAD_ZONE:
            return CMD_MOVE_BACKWARD
    else:
        if lx < -DEAD_ZONE:
            return CMD_ROTATE_LEFT
        if lx > DEAD_ZONE:
            return CMD_ROTATE_RIGHT

    return CMD_STOP


def print_status(cmd):
    """Print the current command name."""
    names = {
        0:  "[ STOP ]",
        2:  "[ FORWARD ]",
        7:  "[ BACKWARD ]",
        4:  "[ SIDEWAYS LEFT ]",
        5:  "[ SIDEWAYS RIGHT ]",
        9:  "[ ROTATE LEFT ]",
        10: "[ ROTATE RIGHT ]",
        16: "[ Waist + ]",
        17: "[ Waist - ]",
        18: "[ Shoulder DOWN ]",
        19: "[ Shoulder UP ]",
        20: "[ Elbow UP ]",
        21: "[ Elbow DOWN ]",
        22: "[ Wrist DOWN ]",
        23: "[ Wrist UP ]",
        24: "[ Wrist Rotate - ]",
        25: "[ Wrist Rotate + ]",
        26: "[ Gripper OPEN ]",
        27: "[ Gripper CLOSE ]",
        28: "[ PICKUP ]",
        29: "[ DROP TRASH ]",
        30: "[ DROP NOT TRASH ]",
    }
    label = names.get(cmd, f"[ CMD:{cmd} ]")
    print(f"  {label}")


def safe_send(ser, cmd):
    """
    Send a single byte command to the Arduino via serial.
    Returns True on success, False if the connection dropped.
    """
    try:
        ser.write(bytes([cmd]))
        ser.flush()  # Make sure the byte is sent immediately, not buffered
        return True
    except (serial.SerialException, OSError):
        return False


def main():
    print("=" * 55)
    print("  Xbox Robot Controller - Mecanum Wheels + Arm")
    print("=" * 55)

    # --- Connect to Bluetooth ---
    ser = connect_bluetooth()

    # --- Initialize pygame and joystick ---
    pygame.init()
    pygame.joystick.init()

    if pygame.joystick.get_count() == 0:
        print("[ERROR] No Xbox controller detected!")
        print("[TIP]   Connect the controller and restart the script")
        ser.close()
        sys.exit(1)

    joystick = pygame.joystick.Joystick(0)
    joystick.init()
    print(f"[CTRL] Controller detected: {joystick.get_name()}")
    print()
    print("--- Button Map -------------------------------------------")
    print("  Left Stick   = Forward/back + Rotate left/right")
    print("  Right Stick  = Shoulder + Elbow")
    print("  LB / RB      = Waist + / -")
    print("  D-Pad Up/Down= Wrist rotate (Servo5)")
    print("  D-Pad L/R    = Wrist up/down (Servo4)")
    print("  LT / RT      = Gripper open / close")
    print("  BACK         = Emergency STOP")
    print("----------------------------------------------------------")
    print(f"[INFO] Send rate limited to 1 command every {SEND_INTERVAL_MS}ms (HC-05 protection)")
    print("\n[READY] Move the controller to start...\n")

    last_cmd      = -1
    last_sent_cmd = -1
    last_send_time = 0.0  # Timestamp of the last successful send

    try:
        while True:
            pygame.event.pump()

            cmd = determine_command(joystick)
            now = time.time()

            # --- Rate limiting: only send if enough time has passed ---
            # This prevents flooding HC-05 with too many commands per second.
            time_since_last_send = (now - last_send_time) * 1000  # convert to ms
            ready_to_send = time_since_last_send >= SEND_INTERVAL_MS

            # --- Only send if command changed AND rate limit allows it ---
            if cmd != last_sent_cmd and ready_to_send:

                success = safe_send(ser, cmd)

                if success:
                    # Print only when the displayed status changes
                    if cmd != last_cmd:
                        print_status(cmd)
                        last_cmd = cmd
                    last_sent_cmd  = cmd
                    last_send_time = now

                else:
                    # Send failed — connection dropped, attempt reconnect
                    print("\n[BT] Send failed — connection dropped!")
                    ser.close()

                    ser = reconnect_bluetooth()
                    if ser is None:
                        print("[EXIT] Could not reconnect. Exiting.")
                        break

                    # After reconnect, resend STOP to make sure robot halts
                    safe_send(ser, CMD_STOP)
                    last_sent_cmd  = CMD_STOP
                    last_send_time = time.time()

            # Small sleep to avoid maxing out the CPU
            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\n[STOP] Shutting down...")
        safe_send(ser, CMD_STOP)
        time.sleep(0.1)

    finally:
        if ser and ser.is_open:
            ser.close()
        pygame.quit()
        print("[DONE] Connection closed")


if __name__ == "__main__":
    main()