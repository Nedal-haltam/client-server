import socket
import struct
import json
import time
import base64
import sys
import cv2
import numpy as np
from datetime import datetime

# --- Configuration ---
SERVER_IP = '127.0.0.1' # Localhost for testing
SERVER_PORT = 5000
DEVICE_IP = '192.168.1.101' # Dummy IP for simulation

def send_json(sock, data_dict):
    """Encodes a dictionary as JSON, prefixes with length, and sends."""
    try:
        json_bytes = json.dumps(data_dict).encode('utf-8')
        message = struct.pack('>I', len(json_bytes)) + json_bytes
        sock.sendall(message)
        return True
    except Exception as e:
        print(f"Send Error: {e}")
        return False

def recv_json(sock):
    """Reads a length-prefixed JSON message."""
    try:
        raw_len = recv_all(sock, 4)
        if not raw_len: return None
        msg_len = struct.unpack('>I', raw_len)[0]
        
        payload = recv_all(sock, msg_len)
        if not payload: return None
        return json.loads(payload.decode('utf-8'))
    except Exception as e:
        print(f"Recv Error: {e}")
        return None

def recv_all(sock, n):
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet: return None
        data += packet
    return data

def generate_image(text_overlay):
    """Generates a dummy OpenCV image with timestamp text."""
    # Create a black image
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    
    # Draw some shapes (Random colored rectangle)
    color = list(np.random.random(size=3) * 256)
    cv2.rectangle(img, (100, 100), (540, 380), color, -1)
    
    # Add text
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(img, f"Client: {DEVICE_IP}", (10, 50), font, 1, (255, 255, 255), 2)
    cv2.putText(img, f"Cmd: {text_overlay}", (10, 100), font, 1, (255, 255, 255), 2)
    cv2.putText(img, f"Time: {datetime.now()}", (10, 450), font, 0.7, (200, 200, 200), 1)
    
    # Encode to JPEG format
    _, buffer = cv2.imencode('.jpg', img)
    # Convert to base64 string
    jpg_as_text = base64.b64encode(buffer).decode('utf-8')
    return jpg_as_text

def run_client():
    while True:
        try:
            print(f"Attempting connection to {SERVER_IP}:{SERVER_PORT}...")
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5) # 5 second timeout for connection attempt
            sock.connect((SERVER_IP, SERVER_PORT))
            sock.settimeout(None) # Remove timeout for blocking operations
            
            print(f"Connected to Server!")
            
            while True:
                # Wait for query
                query = recv_json(sock)
                if not query:
                    print("Server closed connection.")
                    break
                
                print(f"Received Query: {query}")
                
                if query.get('type') == 'query':
                    command_text = query.get('command', 'UNKNOWN')
                    
                    # Generate Response
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    img_b64 = generate_image(command_text)
                    
                    response = {
                        "type": "response",
                        "client_ip": DEVICE_IP,
                        "timestamp": timestamp,
                        "image": img_b64
                    }
                    
                    # Send Response
                    if send_json(sock, response):
                        print("Response sent successfully.")
                    else:
                        break

        except ConnectionRefusedError:
            print("Connection failed. Server might be offline.")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            try:
                sock.close()
            except:
                pass
            print("Reconnecting in 3 seconds...")
            time.sleep(3)

if __name__ == "__main__":
    run_client()