import socket
import network
import time
import ubinascii
#import uhashlib
#import hmac
from machine import I2C, Pin
from bno055 import BNO055
import authenticate_fcns

# ================= CONFIGURATION =================
SSID = "Magenta-APS"
PASSWORD = "PIist=3,14159"
SHARED_SECRET = b"BernEul3Ro5enquarzL!n" # Must match PC
UDP_DISCOVERY_PORT = 5001
TCP_DATA_PORT = 5000
# =================================================

# 1. Initialize Sensor
i2c = I2C(1, scl=Pin(7), sda=Pin(6), freq=400000)
try:
    sensor = BNO055(i2c)
    print("BNO055 initialized.")
except Exception as e:
    print(f"BNO055 Error: {e}")
    sensor = None

# 2. Connect Wi-Fi
wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(SSID, PASSWORD)

# Enable Wi-Fi Chip Power Saving
#wlan.config(pm=network.WLAN.PM_NONE)
wlan.config(pm=network.WLAN.PM_POWERSAVE)


while not wlan.isconnected():
    time.sleep(0.5)

pico_ip = wlan.ifconfig()[0]
mac_raw = wlan.config('mac')
mac_str = ubinascii.hexlify(mac_raw, ':').decode().upper()
print(f"Wi-Fi Connected! IP: {pico_ip} | MAC: {mac_str}")

# 3. Setup UDP Listener (For IP Discovery)
udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
udp_sock.bind(("0.0.0.0", UDP_DISCOVERY_PORT))
udp_sock.setblocking(False)

# 4. Setup TCP Server
tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
tcp_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
tcp_server.bind(("0.0.0.0", TCP_DATA_PORT))
tcp_server.listen(1)
tcp_server.setblocking(False)



print("System Ready! Listening for MAC discovery and TCP clients...")

t2 = 0
t1 = 0
count = 0

while True:
    # --- Check for UDP MAC Discovery Ping ---
    try:
        data, addr = udp_sock.recvfrom(1024)
        msg = data.decode("utf-8", "ignore").strip()
        if msg == f"WHO_HAS:{mac_str}":
            print(f"Discovery request received from {addr}. Replying with IP...")
            udp_sock.sendto(f"HERE_I_AM:{pico_ip}".encode("utf-8"), addr)
    except OSError:
        pass  # Non-blocking read timeout (no packet)

    # --- Check for TCP Client Connections ---
    try:
        conn, addr = tcp_server.accept()
        print(f"TCP connection attempt from {addr}")
        
        # Authenticate PC
        if not authenticate_fcns.authenticate_client(conn, SHARED_SECRET):
            print("Authentication FAILED! Dropping client.")
            conn.close()
            continue
            
        print("Authentication SUCCESSFUL! Starting stream...")
        
        wlan.config(pm=network.WLAN.PM_PERFORMANCE)
        
        # Data Streaming Loop
        try:
            while True:
                if sensor:
                    accel_x, accel_y, accel_z = sensor.read_acceleration()
                    heading, roll, pitch = sensor.read_euler()
                    t2 = t1
                    t1 = time.ticks_ms()
                    count = count + 1
                    data_str = (
                        f"Accel -> X: {accel_x:6.2f} | Y: {accel_y:6.2f} | Z: {accel_z:6.2f}\n"
                        f"Pose  -> H: {heading:6.2f} | R: {roll:6.2f} | P: {pitch:6.2f}\n"
                        f"SleepTime  -> {t1-t2} s \n"
                        f"Packet Count -> {count} \n"
                    )
                    #conn.send(data_str.encode("utf-8"))
                    conn.sendall(data_str.encode("utf-8"))
                time.sleep(0.5)
                #machine.lightsleep(500)
        except Exception as err:
            print(f"Client stream disconnected: {err}")
            wlan.config(pm=network.WLAN.PM_POWERSAVE)
        finally:
            conn.close()
            
    except OSError:
        pass  # Non-blocking accept timeout (no connection)
    
    #wlan.disconnect()
    #wlan.active(False)
    #wlan.deinit()
    #t1 = time.ticks_ms()
    # machine.lightsleep(500)
    time.sleep(0.5)
    #t2 = time.ticks_ms()
    #print(f"Sleep Time: {t2-t1}")

        