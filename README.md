# Distributed Image Streaming & Control System

## Overview

This project implements a TCP-based client-server architecture designed for remote monitoring and control. It consists of a **GUI-based Server** (built with PySide6) that manages connections and visualizes data, and a **Headless Client** (using OpenCV) that simulates a networked camera device.

The system facilitates real-time image streaming from the client to the server and allows the server to issue text-based commands back to specific clients or broadcast them to the entire network.

## Project Structure

* **`server.py`**: The central control unit.
* **GUI**: Built with PySide6, featuring a live monitor, client management list, logs, and a command interface.
* **Networking**: Multithreaded TCP server listening on port `5000`.
* **Features**: Handles image reception, saves received frames to disk, manages a blacklist for blocking IPs, and broadcasts JSON commands.


* **`client.py`**: A simulated edge device.
* **Networking**: Connects to the server and handles auto-reconnection logic.
* **Simulation**: Uses OpenCV (`cv2`) and NumPy to generate synthetic video frames with timestamp/IP overlays.
* **Operation**: Sends an image frame every 1 second and listens for incoming server commands (non-blocking).


* **`Makefile`**: A helper script to quickly launch the client and server using specific Python executables.

## Prerequisites

Ensure you have Python installed (the Makefile defaults to `python3.13.exe`, but this can be adjusted). You will need the following dependencies:

```bash
pip install PySide6 opencv-python numpy

```

## Configuration

### Connection Settings

By default, the system is configured for local testing. You can modify the connection constants at the top of the scripts:

* **Server Port**: `5000` (Defined in both `server.py` and `client.py`)
* **Server IP**: `127.0.0.1` (Defined in `client.py`)
* **Client Identity**: `192.168.1.101` (Simulated Device IP in `client.py`)

## Usage

### 1. Starting the Server

Start the server first to listen for incoming connections.

```bash
python server.py
```

*The GUI window will open, showing the "Live Monitor" and control panels.*

### 2. Starting the Client

Open a new terminal and start the client.

```bash
python client.py
```

*The client will attempt to connect to localhost:5000. Once connected, it will begin streaming generated images.*

## Features

### 📡 Live Monitoring

* The **Client** generates a dynamic image with a timestamp and a random color block.
* The **Server** decodes the Base64 image data and displays it in the "Live Monitor" panel along with source metadata.

### 💾 Data Persistence

* Received images are automatically saved to a local folder named `received_data/`, organized by client IP addresses.

### 💬 Two-Way Communication

* **Client -> Server**: Sends JSON packets containing image data and timestamps.
* **Server -> Client**: Can send text commands (e.g., "GET_FRAME").
* Select a client in the list and click **"Send to Selected"**.
* Or click **"Broadcast All"** to send to everyone.
* The Client prints received commands to its console.



### 🛡️ Access Control (Blacklisting)

* **Ban**: Select a connected client and click "Ban & Remove Selected" to disconnect them and add their IP to a blacklist.
* **Blocking**: Future connection attempts from blacklisted IPs are automatically rejected by the server.
* **Unban**: IPs can be removed from the blacklist via the "Blacklist Management" panel.

### 🔄 Robustness

* The client includes a "watchdog" style loop that attempts to reconnect every 3 seconds if the server goes down or the connection is lost.

## Troubleshooting

* **Connection Refused**: Ensure the server is running before starting the client.
* **Module Not Found**: Ensure you have installed `PySide6`, `opencv-python`, and `numpy`.
* **Images not showing**: The server logs will indicate if there is a "decoding error." Ensure the client is sending valid Base64 strings.