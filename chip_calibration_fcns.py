import time


def read_calibration_status(bno):
    """Returns (sys, gyro, accel, mag) calibration values (0..3) across driver variants."""
    if bno is None:
        return (0, 0, 0, 0)
    try:
        if hasattr(bno, "cal_status"):
            status = bno.cal_status()
            if isinstance(status, (tuple, list)) and len(status) == 4:
                return tuple(int(x) for x in status)
        if hasattr(bno, "calibration_status"):
            status = bno.calibration_status()
            if isinstance(status, (tuple, list)) and len(status) == 4:
                return tuple(int(x) for x in status)
        # Fallback: BNO055 CALIB_STAT register (0x35) directly from page 0
        if hasattr(bno, "i2c") and hasattr(bno, "address"):
            raw = bno.i2c.readfrom_mem(bno.address, 0x35, 1)[0]
            sys_c = (raw >> 6) & 0x03
            gyro_c = (raw >> 4) & 0x03
            accel_c = (raw >> 2) & 0x03
            mag_c = raw & 0x03
            return (sys_c, gyro_c, accel_c, mag_c)
    except Exception as e:
        print(f"Calibration read error: {e}")
    return (0, 0, 0, 0)


def is_calibrated(cal, min_sys=1, min_gyro=3, min_accel=2, min_mag=2):
    sys_c, gyro_c, accel_c, mag_c = cal
    return (
        sys_c >= min_sys
        and gyro_c >= min_gyro
        and accel_c >= min_accel
        and mag_c >= min_mag
    )


def perform_calibration_handshake(
    conn,
    bno,
    timeout_s=60.0,
    poll_interval_s=0.5,
    min_sys=1,
    min_gyro=3,
    min_accel=2,
    min_mag=2,
):
    """Runs calibration handshake with client right after authentication."""
    conn.setblocking(False)
    conn.sendall(b"CALIB_START\n")
    print("Calibration handshake started.")

    start_ms = time.ticks_ms()
    rx_buf = b""
    calibrated = False

    while time.ticks_diff(time.ticks_ms(), start_ms) < int(timeout_s * 1000):
        try:
            chunk = conn.recv(128)
            if chunk == b"":
                raise OSError("Client closed during calibration")
            if chunk:
                rx_buf += chunk
                while b"\n" in rx_buf:
                    line, rx_buf = rx_buf.split(b"\n", 1)
                    cmd = line.decode("utf-8", "ignore").strip()
                    if cmd == "CALIB_SKIP":
                        print("Calibration skipped by client.")
                        conn.setblocking(True)
                        conn.sendall(b"CALIB_DONE:SKIPPED\n")
                        return "SKIPPED"
        except OSError as e:
            # EAGAIN / EWOULDBLOCK means no incoming data right now
            if e.args and e.args[0] not in (11, 35, 110):
                raise

        cal = read_calibration_status(bno)
        sys_c, gyro_c, accel_c, mag_c = cal
        status_msg = (
            f"Calib -> S: {sys_c} | G: {gyro_c} | A: {accel_c} | M: {mag_c}\n"
        )
        conn.setblocking(True)
        conn.sendall(status_msg.encode("utf-8"))
        conn.setblocking(False)

        if is_calibrated(cal, min_sys, min_gyro, min_accel, min_mag):
            calibrated = True
            break

        time.sleep(poll_interval_s)

    conn.setblocking(True)
    if calibrated:
        conn.sendall(b"CALIB_DONE:OK\n")
        print("Calibration complete.")
        return "OK"

    conn.sendall(b"CALIB_DONE:TIMEOUT\n")
    print("Calibration timeout reached; proceeding with best-effort status.")
    return "TIMEOUT"