import ubinascii
import uhashlib
import hmac

def constant_time_compare(val1, val2):
    """
    Constant-time byte comparison for MicroPython to prevent timing attacks.
    Emulates hmac.compare_digest().
    """
    if len(val1) != len(val2):
        return False
    
    result = 0
    # Bitwise OR accumulates any mismatch (non-zero difference)
    for x, y in zip(val1, val2):
        result |= x ^ y
        
    return result == 0

def authenticate_client(conn, shared_secret):
    """Executes challenge-response authentication using HMAC-SHA256."""
    import urandom
    # Generate random 16-byte challenge
    nonce = ubinascii.hexlify(bytes([urandom.getrandbits(8) for _ in range(16)]))
    
    # Step 1: Send challenge to PC
    conn.send(nonce + b"\n")
    
    # Step 2: Compute expected HMAC answer
    expected_hmac = ubinascii.hexlify(
        hmac.new(shared_secret, nonce, uhashlib.sha256).digest()
    )
    
    # Step 3: Receive response from PC (timeout after 3s)
    conn.settimeout(3.0)
    response = conn.recv(128).strip()
    conn.settimeout(None)
    
    return constant_time_compare(response, expected_hmac)