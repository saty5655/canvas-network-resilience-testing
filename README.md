# Canvas Network Resilience & Race Condition Testing

A Python-based browser automation and network resilience testing framework that evaluates how a real-time HTML5 Canvas application behaves under simulated network latency, out-of-order WebSocket messages, and asynchronous state updates.

## Overview

This project implements a real-time Canvas testbed using FastAPI, WebSockets, JavaScript, and Playwright.

It simulates unreliable network conditions and tests whether the frontend correctly handles delayed messages, stale states, and race conditions while maintaining accurate Canvas interactions.

The project also uses computer vision-style pixel detection to identify a green target rendered on the HTML5 Canvas.

## Key Features

- **FastAPI Backend:** Provides the application server and WebSocket communication.
- **WebSocket Communication:** Enables real-time state updates between the backend and frontend.
- **Network Latency Simulation:** Introduces artificial message delays to simulate network jitter.
- **Fibonacci Backoff:** Implements Fibonacci-based delays capped at 8,000 ms.
- **Sequence Number Validation:** Rejects outdated WebSocket messages to prevent stale-state updates.
- **Canvas Pixel Detection:** Uses JavaScript `requestAnimationFrame()` and `getImageData()` to detect a green target.
- **Playwright Automation:** Automates browser interactions and retrieves target coordinates.
- **Race Condition Testing:** Tests asynchronous Canvas interactions under network delays.

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend and automation |
| FastAPI | Application server |
| WebSockets | Real-time communication |
| JavaScript | Canvas rendering and pixel detection |
| HTML5 Canvas | Visual test environment |
| Playwright | Browser automation |
| Pytest | Testing framework |

## Project Structure

```text
Q1_Canvas_Automation/
│
├── app/
│   ├── server.py
│   ├── canvas.js
│   ├── index.html
│   └── style.css
│
├── tests/
│   ├── canvas_detector.py
│   └── test_canvas.py
│
├── requirements.txt
├── README.md
└── .gitignore
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/saty5655/canvas-network-resilience-testing.git
cd canvas-network-resilience-testing
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Install Playwright Chromium

```bash
playwright install chromium
```

## Running the Application

Start the FastAPI server:

```bash
python app/server.py
```

Open the application:

```text
http://127.0.0.1:8000
```

## Running Tests

Execute the Canvas automation test:

```bash
python tests/test_canvas.py
```

## Engineering Concepts Demonstrated

- Asynchronous programming
- WebSocket communication
- Network jitter simulation
- Fibonacci-based retry delays
- Sequence-number-based state synchronization
- Race condition detection
- Browser automation
- Canvas pixel-level analysis

## Author

**Saty5655**

GitHub: https://github.com/saty5655

---

Developed as part of the Frugal Testing – AI-Native Software Engineer Intern Assignment (Q1).
