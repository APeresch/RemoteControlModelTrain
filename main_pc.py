import socket
import hmac
import hashlib
import time

# ================= CONFIGURATION =================
# Insert your Pico 2 W MAC address here (UPPERCASE with colons)
TARGET_MAC = "88:A2:9E:D1:C8:2B"  # Check Thonny output on Pico for exact MAC
SHARED_SECRET = b"BernEul3Ro5enquarzL!n"

UDP_DISCOVERY_PORT = 5001
TCP_DATA_PORT = 5000
# =================================================

def discover_pico_ip(target_mac):
    """Broadcasts a UDP discovery packet to locate Pico IP by MAC."""
    print(f"Searching for Pico 2 W with MAC: {target_mac}...")
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(2.0)
    
    msg = f"WHO_HAS:{target_mac.upper()}".encode("utf-8")
    
    for attempt in range(5):
        try:
            # Broadcast to entire subnet
            sock.sendto(msg, ("<broadcast>", UDP_DISCOVERY_PORT))
            
            # Wait for reply
            data, _ = sock.recvfrom(1024)
            reply = data.decode("utf-8").strip()
            
            if reply.startswith("HERE_I_AM:"):
                pico_ip = reply.split(":")[1]
                print(f"Found Pico 2 W at IP: {pico_ip}")
                sock.close()
                return pico_ip
        except socket.timeout:
            print(f"Retry discovery ({attempt + 1}/5)...")
            
    sock.close()
    return None

def connect_and_authenticate(pico_ip):
    """Establishes TCP connection and fulfills challenge-response handshake."""
    print(f"Connecting to {pico_ip}:{TCP_DATA_PORT}...")
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((pico_ip, TCP_DATA_PORT))
    
    # Step 1: Read challenge nonce from Pico
    nonce = s.recv(128).strip()
    
    # Step 2: Compute HMAC SHA-256 signature
    signature = hmac.new(SHARED_SECRET, nonce, hashlib.sha256).hexdigest().encode("utf-8")
    
    # Step 3: Send signature back to Pico
    s.send(signature + b"\n")
    return s

def main():
    pico_ip = discover_pico_ip(TARGET_MAC)
    if not pico_ip:
        print("Could not find Pico 2 W on local network. Check power/Wi-Fi.")
        return

    try:
        sock = connect_and_authenticate(pico_ip)
        print("Authenticated successfully! Streaming data...\n")
        
        rx_buffer = ""
        while True:
            chunk = sock.recv(1024).decode("utf-8", errors="ignore")
            if not chunk:
                print("Pico disconnected.")
                break
                
            rx_buffer += chunk
            while "\n" in rx_buffer:
                line, rx_buffer = rx_buffer.split("\n", 1)
                if line.strip():
                    print(f"[Pico Data]: {line.strip()}")
                    
    except Exception as e:
        print(f"Connection error: {e}")

if __name__ == "__main__":
    main()