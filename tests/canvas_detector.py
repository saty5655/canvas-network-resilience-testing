
from playwright.sync_api import Page


def wait_for_green_target(page: Page, timeout_ms: int = 5000):
    """
    Continuously monitor Canvas frames using requestAnimationFrame.
    Return the coordinates of the first detected green pixel.
    """

    result = page.evaluate(
        """(timeoutMs) => {
            return new Promise((resolve, reject) => {

                const canvas = document.getElementById("gameCanvas");

                if (!canvas) {
                    reject(new Error("Canvas not found"));
                    return;
                }

                const ctx = canvas.getContext("2d", {
    willReadFrequently: true
});

                const width = canvas.width;
                const height = canvas.height;

                let frameCount = 0;
                const startTime = performance.now();

                function detect() {

                    frameCount++;

                    const pixels = ctx.getImageData(
                        0, 0, width, height
                    ).data;

                    for (let y = 0; y < height; y++) {

                        for (let x = 0; x < width; x++) {

                            const index = (y * width + x) * 4;

                            const red = pixels[index];
                            const green = pixels[index + 1];
                            const blue = pixels[index + 2];

                            if (
                                red === 0 &&
                                (green === 255 || green === 204) &&
                                 blue === 0
                            ) {
                                resolve({
                                    detected: true,
                                    x: x,
                                    y: y,
                                    frames: frameCount,
                                    elapsed_ms:
                                        performance.now() - startTime
                                });

                                return;
                            }
                        }
                    }

                    if (performance.now() - startTime >= timeoutMs) {

                        resolve({
                            detected: false,
                            x: null,
                            y: null,
                            frames: frameCount,
                            elapsed_ms:
                                performance.now() - startTime
                        });

                        return;
                    }

                    requestAnimationFrame(detect);
                }

                requestAnimationFrame(detect);
            });
        }""",
        timeout_ms
    )

    return result
