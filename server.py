import sys
import socket
import json
import struct
import threading
import os
import base64
import time
from datetime import datetime

from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                               QListWidget, QTextEdit, QSplitter, QGroupBox, QMessageBox)
from PySide6.QtCore import Qt, Signal, QObject, Slot
from PySide6.QtGui import QImage, QPixmap

# --- Protocol Helper ---
def send_json(sock, data_dict):
    """Encodes a dictionary as JSON, prefixes with length, and sends."""
    json_bytes = json.dumps(data_dict).encode('utf-8')
    # Pack length (4 bytes, big-endian) + json data
    message = struct.pack('>I', len(json_bytes)) + json_bytes
    sock.sendall(message)

def recv_json(sock):
    """Reads a length-prefixed JSON message."""
    # Read length (4 bytes)
    raw_len = recv_all(sock, 4)
    if not raw_len: return None
    msg_len = struct.unpack('>I', raw_len)[0]
    
    # Read payload
    payload = recv_all(sock, msg_len)
    if not payload: return None
    return json.loads(payload.decode('utf-8'))

def recv_all(sock, n):
    """Helper to ensure exactly n bytes are read."""
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet: return None
        data += packet
    return data

# --- Worker Signals ---
class ServerSignals(QObject):
    log = Signal(str)
    client_connected = Signal(str, object) # ip, socket_obj
    client_disconnected = Signal(str)
    image_received = Signal(str, str, str, str) # ip, timestamp, image_base64, metadata

# --- Network Server Thread ---
class NetworkServer(QObject):
    def __init__(self, port=5000):
        super().__init__()
        self.port = port
        self.running = False
        self.server_socket = None
        self.signals = ServerSignals()
        self.clients = {} # {ip_port_str: socket}

    def start_server(self):
        self.running = True
        threading.Thread(target=self._listen_loop, daemon=True).start()

    def _listen_loop(self):
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.bind(('0.0.0.0', self.port))
            self.server_socket.listen(10)
            self.signals.log.emit(f"Server listening on port {self.port}")

            while self.running:
                client_sock, addr = self.server_socket.accept()
                ip_id = f"{addr[0]}:{addr[1]}"
                self.clients[ip_id] = client_sock
                self.signals.client_connected.emit(ip_id, client_sock)
                self.signals.log.emit(f"New connection: {ip_id}")
                
                # Start individual client handler
                threading.Thread(target=self._handle_client, args=(client_sock, ip_id), daemon=True).start()
        except Exception as e:
            self.signals.log.emit(f"Server Error: {e}")

    def _handle_client(self, conn, ip_id):
        try:
            while self.running:
                data = recv_json(conn)
                if not data:
                    break
                
                if data.get('type') == 'response':
                    # Extract data
                    img_b64 = data.get('image', '')
                    ts = data.get('timestamp', '')
                    client_ip = data.get('client_ip', '')
                    
                    # Save to disk
                    self._save_data(client_ip, ts, img_b64)
                    
                    # Notify GUI
                    self.signals.image_received.emit(client_ip, ts, img_b64, json.dumps(data, indent=2))
        except Exception as e:
            self.signals.log.emit(f"Client {ip_id} error: {e}")
        finally:
            conn.close()
            if ip_id in self.clients:
                del self.clients[ip_id]
            self.signals.client_disconnected.emit(ip_id)
            self.signals.log.emit(f"Client disconnected: {ip_id}")

    def _save_data(self, client_ip, timestamp, img_b64):
        try:
            # Create folder structure
            clean_ip = client_ip.replace(':', '_')
            folder = os.path.join("received_data", clean_ip)
            os.makedirs(folder, exist_ok=True)
            
            # Save Image
            filename = f"{timestamp.replace(':','-')}.png"
            path = os.path.join(folder, filename)
            
            img_data = base64.b64decode(img_b64)
            with open(path, "wb") as f:
                f.write(img_data)
                
        except Exception as e:
            print(f"Failed to save data: {e}")

    def send_command(self, target_ip, command):
        payload = {"type": "query", "command": command}
        
        # If target is "BROADCAST", send to all
        if target_ip == "BROADCAST":
            for ip, sock in list(self.clients.items()):
                try:
                    send_json(sock, payload)
                except:
                    pass
            self.signals.log.emit(f"Broadcast sent: {command}")
        # Send to specific client
        elif target_ip in self.clients:
            try:
                send_json(self.clients[target_ip], payload)
                self.signals.log.emit(f"Sent to {target_ip}: {command}")
            except Exception as e:
                self.signals.log.emit(f"Send failed: {e}")
        else:
            self.signals.log.emit(f"Target {target_ip} not found.")

# --- Main GUI ---
class ServerGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Distributed Control Server")
        self.resize(1000, 700)
        
        self.server = NetworkServer()
        self.setup_ui()
        self.connect_signals()
        
        # Start Server automatically
        self.server.start_server()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # --- LEFT PANEL: Management & Query ---
        left_layout = QVBoxLayout()
        
        # 1. Client Management
        grp_clients = QGroupBox("Client Management")
        client_layout = QVBoxLayout()
        
        # Manual Add (as requested)
        add_layout = QHBoxLayout()
        self.txt_manual_ip = QLineEdit()
        self.txt_manual_ip.setPlaceholderText("Enter Client IP (Simulated)")
        btn_add = QPushButton("Add Client") # Mostly visual as connection is TCP
        add_layout.addWidget(self.txt_manual_ip)
        add_layout.addWidget(btn_add)
        
        self.list_clients = QListWidget()
        btn_remove = QPushButton("Remove Selected")
        
        client_layout.addLayout(add_layout)
        client_layout.addWidget(QLabel("Connected Clients:"))
        client_layout.addWidget(self.list_clients)
        client_layout.addWidget(btn_remove)
        grp_clients.setLayout(client_layout)
        
        # 2. Query Panel
        grp_query = QGroupBox("Query Panel")
        query_layout = QVBoxLayout()
        
        self.txt_query = QLineEdit()
        self.txt_query.setPlaceholderText("Enter Command (e.g., GET_FRAME)")
        
        btn_send = QPushButton("Send to Selected")
        btn_broadcast = QPushButton("Broadcast All")
        
        query_layout.addWidget(self.txt_query)
        query_layout.addWidget(btn_send)
        query_layout.addWidget(btn_broadcast)
        grp_query.setLayout(query_layout)
        
        # 3. Logs
        grp_log = QGroupBox("System Logs")
        log_layout = QVBoxLayout()
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        log_layout.addWidget(self.txt_log)
        grp_log.setLayout(log_layout)

        left_layout.addWidget(grp_clients)
        left_layout.addWidget(grp_query)
        left_layout.addWidget(grp_log)
        
        # --- RIGHT PANEL: Display ---
        right_layout = QVBoxLayout()
        grp_display = QGroupBox("Live Monitor")
        disp_layout = QVBoxLayout()
        
        self.lbl_image = QLabel("No Image")
        self.lbl_image.setAlignment(Qt.AlignCenter)
        self.lbl_image.setStyleSheet("border: 1px dashed gray; background: #eee;")
        self.lbl_image.setMinimumSize(400, 300)
        
        self.lbl_meta = QLabel("Metadata: Waiting...")
        self.lbl_meta.setWordWrap(True)
        
        disp_layout.addWidget(self.lbl_image, 1)
        disp_layout.addWidget(self.lbl_meta)
        grp_display.setLayout(disp_layout)
        
        right_layout.addWidget(grp_display)

        # Add to splitter
        splitter = QSplitter(Qt.Horizontal)
        left_widget = QWidget()
        left_widget.setLayout(left_layout)
        right_widget = QWidget()
        right_widget.setLayout(right_layout)
        
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([300, 700])
        
        main_layout.addWidget(splitter)
        
        # Connect Buttons
        btn_send.clicked.connect(self.on_send_clicked)
        btn_broadcast.clicked.connect(self.on_broadcast_clicked)
        btn_remove.clicked.connect(self.remove_client)
        btn_add.clicked.connect(lambda: self.log(f"Manual add not needed (Auto-discovery active)."))

    def connect_signals(self):
        self.server.signals.log.connect(self.log)
        self.server.signals.client_connected.connect(self.add_client_to_list)
        self.server.signals.client_disconnected.connect(self.remove_client_from_list)
        self.server.signals.image_received.connect(self.update_display)

    @Slot(str)
    def log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.txt_log.append(f"[{ts}] {msg}")

    @Slot(str, object)
    def add_client_to_list(self, ip_id, sock):
        self.list_clients.addItem(ip_id)

    @Slot(str)
    def remove_client_from_list(self, ip_id):
        items = self.list_clients.findItems(ip_id, Qt.MatchExactly)
        for item in items:
            self.list_clients.takeItem(self.list_clients.row(item))

    def remove_client(self):
        # This forcibly closes the connection
        current_item = self.list_clients.currentItem()
        if current_item:
            ip = current_item.text()
            if ip in self.server.clients:
                try:
                    self.server.clients[ip].close()
                except:
                    pass
                # The thread will clean up and trigger the disconnected signal

    def on_send_clicked(self):
        current = self.list_clients.currentItem()
        if not current:
            QMessageBox.warning(self, "Warning", "Select a client first")
            return
        cmd = self.txt_query.text()
        if cmd:
            self.server.send_command(current.text(), cmd)

    def on_broadcast_clicked(self):
        cmd = self.txt_query.text()
        if cmd:
            self.server.send_command("BROADCAST", cmd)

    @Slot(str, str, str, str)
    def update_display(self, ip, ts, b64_img, meta):
        # Alert
        self.log(f"ALERT: Response received from {ip}")
        
        # Update Meta
        self.lbl_meta.setText(f"<b>Source:</b> {ip}<br><b>Time:</b> {ts}")
        
        # Decode Image
        try:
            img_data = base64.b64decode(b64_img)
            qimg = QImage.fromData(img_data)
            pixmap = QPixmap.fromImage(qimg)
            self.lbl_image.setPixmap(pixmap.scaled(self.lbl_image.size(), Qt.KeepAspectRatio))
        except Exception as e:
            self.log(f"Error decoding image: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ServerGUI()
    window.show()
    sys.exit(app.exec())