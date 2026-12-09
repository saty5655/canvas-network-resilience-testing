
const canvas = document.getElementById("gameCanvas");
const ctx = canvas.getContext("2d", {
    willReadFrequently: true
});

const connectionStatus = document.getElementById("connection-status");
const stateInfo = document.getElementById("state-info");

let currentState = {
    status: "loading",
    x: 400,
    y: 225,
    balance: 0
};

let lastSequence = -1;

// Mouse interaction state
let isDragging = false;
let isHovering = false;
let dragOffsetX = 0;
let dragOffsetY = 0;

// TEMPORARY TEST: stale-state validation
function testStaleStateDetection() {
    console.log("----- STALE STATE TEST START -----");

    const testMessages = [
        { sequence: 10, status: "active", x: 100, y: 100, balance: 1000 },
        { sequence: 12, status: "active", x: 200, y: 200, balance: 1000 },
        { sequence: 11, status: "active", x: 150, y: 150, balance: 1000 },
        { sequence: 13, status: "active", x: 300, y: 300, balance: 1000 },
        { sequence: 12, status: "active", x: 250, y: 250, balance: 1000 }
    ];

    testMessages.forEach(data => {
        if (data.sequence <= lastSequence) {
            console.warn("Stale state rejected:", data.sequence);
            return;
        }

        lastSequence = data.sequence;
        currentState = data;

        console.log("Test accepted:", data.sequence);
    });

    console.log("Final sequence:", lastSequence);
    console.log("----- STALE STATE TEST END -----");

    lastSequence = -1;

    currentState = {
        status: "loading",
        x: 400,
        y: 225,
        balance: 0
    };

    console.log("Application state restored.");
}

// WebSocket connection
const ws = new WebSocket("ws://127.0.0.1:8000/ws");

ws.onopen = () => {
    connectionStatus.textContent = "WebSocket Connected";
};

ws.onmessage = (event) => {
    let data;

    try {
        data = JSON.parse(event.data);
    } catch (error) {
        console.warn("Invalid JSON payload:", event.data);
        return;
    }

    if (!data || typeof data !== "object" || Array.isArray(data)) {
        console.warn("Invalid message payload:", data);
        return;
    }

    if (!Number.isInteger(data.sequence) || data.sequence < 0) {
        console.warn("Invalid sequence number:", data);
        return;
    }

    if (data.sequence <= lastSequence) {
        console.warn("Stale state rejected:", data.sequence);
        return;
    }

    if (
        !Number.isFinite(data.x) ||
        !Number.isFinite(data.y) ||
        !Number.isFinite(data.balance)
    ) {
        console.warn("Invalid Canvas state:", data);
        return;
    }

    lastSequence = data.sequence;
    currentState = data;

    console.log("Accepted state:", data.sequence);

    stateInfo.textContent =
        `State: ${data.status} | Balance: ${data.balance} | Sequence: ${data.sequence}`;
};

// Convert browser coordinates into Canvas coordinates

function getCanvasPosition(event) {
    const rect = canvas.getBoundingClientRect();

    return {
        x: (event.clientX - rect.left - canvas.clientLeft)
            * canvas.width / canvas.clientWidth,

        y: (event.clientY - rect.top - canvas.clientTop)
            * canvas.height / canvas.clientHeight
    };
}

// Check whether pointer is inside target
function isInsideTarget(x, y) {
    return (
        x >= currentState.x &&
        x <= currentState.x + 60 &&
        y >= currentState.y &&
        y <= currentState.y + 60
    );
}

// Hover
canvas.addEventListener("mousemove", (event) => {
    const pos = getCanvasPosition(event);

    if (isDragging) {
        currentState.x = pos.x - dragOffsetX;
        currentState.y = pos.y - dragOffsetY;
        return;
    }

    const hovering = isInsideTarget(pos.x, pos.y);

    if (hovering && !isHovering) {
        console.log("Target hovered.");
    }

    isHovering = hovering;
});

// Begin dragging
canvas.addEventListener("mousedown", (event) => {
    const pos = getCanvasPosition(event);

    if (isInsideTarget(pos.x, pos.y)) {
        isDragging = true;

        dragOffsetX = pos.x - currentState.x;
        dragOffsetY = pos.y - currentState.y;

        console.log("Drag started.");
    }
});

// Finish dragging
canvas.addEventListener("mouseup", () => {
    if (isDragging) {
        isDragging = false;
        console.log("Drag completed.");
    }
});

// Click
canvas.addEventListener("click", (event) => {
    const pos = getCanvasPosition(event);

    if (isInsideTarget(pos.x, pos.y)) {
        console.log("Target clicked.");
    }
});

ws.onclose = () => {
    connectionStatus.textContent = "WebSocket Disconnected";
};

ws.onerror = () => {
    connectionStatus.textContent = "WebSocket Error";
};

// Canvas rendering
function render() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.fillStyle = "#242936";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.fillStyle = isDragging ? "#ffff00" :
        isHovering ? "#00cc00" :
        currentState.status === "active" ? "#00ff00" : "#808080";

    ctx.fillRect(
        currentState.x,
        currentState.y,
        60,
        60
    );

    requestAnimationFrame(render);
}

render();
testStaleStateDetection();
