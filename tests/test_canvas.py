import json
import threading
import time

from playwright.sync_api import Page, sync_playwright

try:
    from canvas_detector import wait_for_green_target
except ImportError:
    from tests.canvas_detector import wait_for_green_target

APP_URL = "http://127.0.0.1:8000"


def fibonacci_delay():
    """Generate Fibonacci delays in milliseconds, capped at 8000 ms."""
    a, b = 1, 1

    while True:
        yield min(a * 1000, 8000)
        a, b = b, a + b


def wait_until(page: Page, predicate, timeout_ms: int = 5000, poll_ms: int = 50) -> None:
    """Poll a Python predicate while pumping Playwright's event loop."""
    deadline = time.perf_counter() + (timeout_ms / 1000)

    while time.perf_counter() < deadline:
        if predicate():
            return
        page.wait_for_timeout(poll_ms)

    raise AssertionError(f"Condition was not met within {timeout_ms} ms.")


def open_canvas_page(playwright, ws_handler=None, headless: bool = False):
    """Launch Chromium, attach WebSocket/console hooks, and wait for WS connection."""
    browser = playwright.chromium.launch(headless=headless)
    page = browser.new_page()
    console_messages = []

    page.on("console", lambda msg: console_messages.append(msg.text))

    if ws_handler is not None:
        page.route_web_socket("**/ws", ws_handler)

    page.goto(APP_URL)
    page.locator("#connection-status").wait_for()
    page.wait_for_function(
        "() => document.getElementById('connection-status').textContent === 'WebSocket Connected'"
    )

    return browser, page, console_messages


def get_canvas_metrics(page: Page) -> dict:
    """Collect Canvas internal, bounding-rect, client, and computed CSS dimensions."""
    canvas_info = page.locator("#gameCanvas").evaluate(
        """element => {
            const rect = element.getBoundingClientRect();
            const computed = window.getComputedStyle(element);

            return {
                width: element.width,
                height: element.height,
                rectWidth: rect.width,
                rectHeight: rect.height,
                left: rect.left + element.clientLeft,
                top: rect.top + element.clientTop,
                clientLeft: element.clientLeft,
                clientTop: element.clientTop,
                cssWidth: element.clientWidth,
                cssHeight: element.clientHeight,
                computedWidth: computed.width,
                computedHeight: computed.height
            };
        }"""
    )

    canvas_info["scale_x"] = canvas_info["cssWidth"] / canvas_info["width"]
    canvas_info["scale_y"] = canvas_info["cssHeight"] / canvas_info["height"]
    return canvas_info


def perform_hover_drag_click(page: Page, start_x: float, start_y: float, end_x: float, end_y: float):
    """Execute hover -> drag -> release -> click and capture logical state right after drag."""
    execution_start = time.perf_counter()

    page.mouse.move(start_x, start_y)
    page.mouse.down()
    page.mouse.move(end_x, end_y, steps=1)
    page.mouse.up()

    new_state = page.evaluate("() => ({x: currentState.x, y: currentState.y})")

    page.mouse.click(end_x, end_y)

    execution_time_ms = (time.perf_counter() - execution_start) * 1000
    return new_state, execution_time_ms


def test_fibonacci_delay_sequence():
    """Verify the Fibonacci delay generator sequence capped at 8000 ms."""
    generator = fibonacci_delay()
    observed = [next(generator) for _ in range(8)]
    expected = [1000, 1000, 2000, 3000, 5000, 8000, 8000, 8000]

    assert observed == expected, f"Expected {expected}, got {observed}"
    print("[PASS] Fibonacci delay sequence verified:", observed)


def test_startup_stale_state_self_test():
    """Verify the startup stale-state simulation logs expected accept/reject behavior."""
    with sync_playwright() as p:
        browser, page, console_messages = open_canvas_page(p)
        try:
            wait_until(
                page,
                lambda: "----- STALE STATE TEST END -----" in console_messages,
                timeout_ms=5000,
            )

            expected_logs = [
                "----- STALE STATE TEST START -----",
                "Test accepted: 10",
                "Test accepted: 12",
                "Stale state rejected: 11",
                "Test accepted: 13",
                "Stale state rejected: 12",
                "Final sequence: 13",
                "----- STALE STATE TEST END -----",
                "Application state restored.",
            ]

            for entry in expected_logs:
                assert entry in console_messages, f"Missing startup self-test log: {entry}"

            print("[PASS] Startup stale-state self-test logs verified.")
        finally:
            browser.close()


def test_websocket_out_of_order_and_stale_rejection():
    """Demonstrate real out-of-order WebSocket delivery and stale-state rejection."""
    scenario_done = threading.Event()
    held_messages = []
    injected_sequence_test = False

    def handle_websocket(ws):
        server = ws.connect_to_server()

        def handle_incoming_message(message):
            nonlocal injected_sequence_test

            if scenario_done.is_set():
                return

            payload = json.loads(message)

            # Hold the first loading message (seq 1) so seq 2 arrives first (out of order)
            if payload.get("sequence") == 1:
                held_messages.append(message)
                return

            if payload.get("sequence") == 2 and not injected_sequence_test:
                injected_sequence_test = True

                # 1. Deliver newer seq 2 first, then delayed seq 1
                ws.send(message)
                for delayed_msg in held_messages:
                    ws.send(delayed_msg)

                # 2. Deliver explicit out-of-order / duplicate sequence stream
                test_stream = [
                    {"sequence": 10, "status": "active", "x": 120, "y": 130, "balance": 1000},
                    {"sequence": 12, "status": "active", "x": 210, "y": 140, "balance": 1500},
                    {"sequence": 11, "status": "active", "x": 111, "y": 111, "balance": 999},
                    {"sequence": 13, "status": "active", "x": 310, "y": 220, "balance": 2000},
                    {"sequence": 13, "status": "active", "x": 444, "y": 444, "balance": 1},
                    {"sequence": 12, "status": "active", "x": 250, "y": 250, "balance": 500},
                ]
                for item in test_stream:
                    ws.send(json.dumps(item))

        server.on_message(handle_incoming_message)

    with sync_playwright() as p:
        browser, page, console_messages = open_canvas_page(p, ws_handler=handle_websocket)
        try:
            wait_until(
                page,
                lambda: (
                    "Accepted state: 13" in console_messages
                    and console_messages.count("Stale state rejected: 12") >= 2
                    and "Stale state rejected: 13" in console_messages
                ),
                timeout_ms=10000,
            )
            scenario_done.set()

            state_snapshot = page.evaluate(
                "() => ({ lastSequence, currentState, statusText: document.getElementById('state-info').textContent })"
            )

            assert "Accepted state: 2" in console_messages
            assert "Stale state rejected: 1" in console_messages
            assert "Accepted state: 10" in console_messages
            assert "Accepted state: 12" in console_messages
            assert console_messages.count("Stale state rejected: 11") >= 2
            assert "Accepted state: 13" in console_messages
            assert "Stale state rejected: 13" in console_messages
            assert console_messages.count("Stale state rejected: 12") >= 2

            assert state_snapshot["lastSequence"] == 13
            assert state_snapshot["currentState"] == {
                "sequence": 13,
                "status": "active",
                "x": 310,
                "y": 220,
                "balance": 2000,
            }
            assert (
                state_snapshot["statusText"]
                == "State: active | Balance: 2000 | Sequence: 13"
            )

            print("[PASS] Out-of-order WebSocket messages rejected stale state and preserved seq 13.")
        finally:
            scenario_done.set()
            browser.close()


def test_invalid_websocket_payloads_rejected():
    """Verify invalid sequences, coordinates, balances, and malformed JSON are rejected."""
    scenario_done = threading.Event()
    sent_payloads = False

    def handle_websocket(ws):
        server = ws.connect_to_server()

        def handle_incoming_message(message):
            nonlocal sent_payloads

            if scenario_done.is_set() or sent_payloads:
                return

            sent_payloads = True

            # Establish valid baseline state
            ws.send(
                json.dumps(
                    {
                        "sequence": 5,
                        "status": "active",
                        "x": 250,
                        "y": 180,
                        "balance": 1000,
                    }
                )
            )

            invalid_raw_messages = [
                "{invalid-json",
                "null",
                "[1, 2, 3]",
                json.dumps({"sequence": None, "status": "active", "x": 100, "y": 100, "balance": 500}),
                json.dumps({"sequence": "10", "status": "active", "x": 100, "y": 100, "balance": 500}),
                json.dumps({"sequence": 1.5, "status": "active", "x": 100, "y": 100, "balance": 500}),
                json.dumps({"sequence": -1, "status": "active", "x": 100, "y": 100, "balance": 500}),
                json.dumps({"status": "active", "x": 100, "y": 100, "balance": 500}),
                json.dumps({"sequence": 6, "status": "active", "x": None, "y": 100, "balance": 500}),
                json.dumps({"sequence": 6, "status": "active", "x": 100, "y": "200", "balance": 500}),
                json.dumps({"sequence": 6, "status": "active", "x": 100, "y": 100, "balance": None}),
                json.dumps({"sequence": 6, "status": "active", "x": 100, "y": 100, "balance": "1000"}),
            ]

            for raw in invalid_raw_messages:
                ws.send(raw)

        server.on_message(handle_incoming_message)

    with sync_playwright() as p:
        browser, page, console_messages = open_canvas_page(p, ws_handler=handle_websocket)
        try:
            wait_until(
                page,
                lambda: (
                    "Accepted state: 5" in console_messages
                    and sum(1 for m in console_messages if m.startswith("Invalid ")) >= 12
                ),
                timeout_ms=10000,
            )
            scenario_done.set()

            state_snapshot = page.evaluate("() => ({ lastSequence, currentState })")

            assert any(m.startswith("Invalid JSON payload:") for m in console_messages)
            assert sum(1 for m in console_messages if m.startswith("Invalid message payload:")) >= 2
            assert sum(1 for m in console_messages if m.startswith("Invalid sequence number:")) >= 5
            assert sum(1 for m in console_messages if m.startswith("Invalid Canvas state:")) >= 4

            assert state_snapshot["lastSequence"] == 5
            assert state_snapshot["currentState"] == {
                "sequence": 5,
                "status": "active",
                "x": 250,
                "y": 180,
                "balance": 1000,
            }

            print("[PASS] Invalid WebSocket sequences, coordinates, balances, and JSON rejected.")
        finally:
            scenario_done.set()
            browser.close()


def test_canvas_pixel_detection():
    """End-to-end test: Fibonacci latency, pixel detection, exact 15-unit drag, click, and stale-state protection."""
    delay_generator = fibonacci_delay()
    lock_target_state = threading.Event()
    test_completed = threading.Event()
    ws_holder = {"ws": None}

    def handle_websocket(ws):
        print("WebSocket interception activated.")
        ws_holder["ws"] = ws

        server = ws.connect_to_server()

        def handle_incoming_message(message):
            if test_completed.is_set():
                return

            payload = json.loads(message)

            # Hold subsequent target broadcasts once the initial active target is under test
            # so background server ticks do not overwrite the dragged target mid-validation.
            if lock_target_state.is_set() and payload.get("target_id", 0) > 1:
                return

            delay_ms = next(delay_generator)

            print("Incoming server message intercepted.")
            print(f"Injected delay: {delay_ms} ms")

            time.sleep(delay_ms / 1000)

            ws.send(message)
            print("Message forwarded to browser.")

            if payload.get("target_id") == 1 and payload.get("status") == "active":
                lock_target_state.set()

        server.on_message(handle_incoming_message)

    with sync_playwright() as p:
        browser, page, console_messages = open_canvas_page(p, ws_handler=handle_websocket)
        try:
            print("Canvas application opened.")

            # Step 1: Detect green target using pixel detection
            target = wait_for_green_target(page, timeout_ms=15000)

            if not target["detected"]:
                raise AssertionError("Green target was not detected.")

            print("\nGreen target detected!")
            print("X coordinate:", target["x"])
            print("Y coordinate:", target["y"])
            print("Frames checked:", target["frames"])
            print("Detection time:", target["elapsed_ms"], "ms")

            # Step 2: Validate Canvas dimensions and coordinate scaling
            canvas_info = get_canvas_metrics(page)
            css_per_canvas_x = canvas_info["scale_x"]
            css_per_canvas_y = canvas_info["scale_y"]

            print("\n----- CANVAS COORDINATE CONVERSION -----")
            print("Canvas internal dimensions:", canvas_info["width"], "x", canvas_info["height"])
            print("getBoundingClientRect() dimensions:", canvas_info["rectWidth"], "x", canvas_info["rectHeight"])
            print("clientWidth x clientHeight:", canvas_info["cssWidth"], "x", canvas_info["cssHeight"])
            print("clientLeft / clientTop:", canvas_info["clientLeft"], "/", canvas_info["clientTop"])
            print("Computed CSS dimensions:", canvas_info["computedWidth"], "x", canvas_info["computedHeight"])
            print("scale_x (CSS per Canvas X):", css_per_canvas_x)
            print("scale_y (CSS per Canvas Y):", css_per_canvas_y)

            assert canvas_info["width"] == 800
            assert canvas_info["height"] == 450
            assert canvas_info["cssWidth"] == 800
            assert canvas_info["cssHeight"] == 450
            assert canvas_info["clientLeft"] == 2
            assert canvas_info["clientTop"] == 2
            assert css_per_canvas_x == 1.0
            assert css_per_canvas_y == 1.0

            start_x = canvas_info["left"] + (target["x"] + 30) * css_per_canvas_x
            start_y = canvas_info["top"] + (target["y"] + 30) * css_per_canvas_y

            drag_distance = 15
            browser_drag_distance = drag_distance * css_per_canvas_x
            end_x = start_x + browser_drag_distance
            end_y = start_y

            print("Desired Canvas movement:", drag_distance)
            print("Browser movement:", browser_drag_distance)
            print("\n----- RACE INJECTION TEST START -----")

            # Step 3: Capture original logical position
            original_state = page.evaluate("() => ({x: currentState.x, y: currentState.y})")
            print("Original logical position:", original_state)

            # Steps 4-8: Hover, drag, release, capture state, and click
            new_state, execution_time_ms = perform_hover_drag_click(
                page, start_x, start_y, end_x, end_y
            )

            # Step 9: Validate exact logical displacement
            actual_dx = new_state["x"] - original_state["x"]
            actual_dy = new_state["y"] - original_state["y"]

            print("\n----- LOGICAL POSITION VALIDATION -----")
            print("Original:", original_state)
            print("New:", new_state)
            print("Actual X displacement:", actual_dx)
            print("Actual Y displacement:", actual_dy)

            assert abs(actual_dx - 15) < 0.001, (
                f"Expected 15 Canvas units of movement, got {actual_dx}"
            )
            assert abs(actual_dy) < 0.001, (
                f"Expected 0 vertical movement, got {actual_dy}"
            )

            print("[PASS] Exact logical displacement verified.")
            print("Hover completed.")
            print("Drag distance:", drag_distance, "Canvas units")
            print("Click completed.")
            print(f"Total execution time: {execution_time_ms:.2f} ms")
            print("----- RACE INJECTION TEST END -----")

            # Step 10: Detect target again after dragging
            moved_target = wait_for_green_target(page, timeout_ms=5000)

            if not moved_target["detected"]:
                raise AssertionError("Target not detected after dragging.")

            print("\n----- DRAG POSITION VALIDATION -----")
            print("Original detected position:", target["x"], target["y"])
            print("New detected position:", moved_target["x"], moved_target["y"])
            print("Logical X displacement:", actual_dx)
            print("Logical Y displacement:", actual_dy)

            assert moved_target["x"] == target["x"] + 15
            assert moved_target["y"] == target["y"]
            print("[PASS] Target moved exactly 15 Canvas units.")

            # Step 11: Verify delayed stale WebSocket message cannot overwrite dragged state
            stale_seq = page.evaluate("() => lastSequence") - 1
            ws_holder["ws"].send(
                json.dumps(
                    {
                        "status": "loading",
                        "x": 50,
                        "y": 50,
                        "balance": 0,
                        "sequence": stale_seq,
                        "target_id": 1,
                    }
                )
            )
            wait_until(
                page,
                lambda: f"Stale state rejected: {stale_seq}" in console_messages,
                timeout_ms=3000,
            )
            preserved_state = page.evaluate("() => ({x: currentState.x, y: currentState.y})")
            assert preserved_state == new_state, (
                f"Stale state overwrote dragged position: {preserved_state} != {new_state}"
            )
            print(f"[PASS] Delayed stale state (seq {stale_seq}) rejected; dragged position preserved.")

            # Step 12: Verify expected interaction events
            expected_events = [
                "Target hovered.",
                "Drag started.",
                "Drag completed.",
                "Target clicked.",
            ]

            print("\n----- INTERACTION VALIDATION -----")
            for event in expected_events:
                assert event in console_messages, f"Missing Canvas interaction: {event}"
                print("[PASS]", event)

            print("\nAll interaction events verified.")
        finally:
            test_completed.set()
            browser.close()


if __name__ == "__main__":
    test_fibonacci_delay_sequence()
    test_startup_stale_state_self_test()
    test_websocket_out_of_order_and_stale_rejection()
    test_invalid_websocket_payloads_rejected()
    test_canvas_pixel_detection()
    print("\nALL TESTS PASSED.")
