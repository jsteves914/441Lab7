# file: led_server.py
from flask import Flask, request, render_template_string
import os

# ---------------- Hardware setup ----------------
PIN_MAP = [14, 15, 18]  # LED1, LED2, LED3 GPIO (BCM numbering)

class _MockPWM:
    def __init__(self, pin): self.value = 0.0
    def close(self): pass

try:
    # Use real hardware unless MOCK_GPIO is set
    if os.getenv("MOCK_GPIO"): raise ImportError
    from gpiozero import PWMLED
    _LEDClass = PWMLED
except Exception:
    _LEDClass = _MockPWM

leds = [_LEDClass(pin) for pin in PIN_MAP]

# Store brightness as integers 0–100 so state persists across requests
brightness = [0, 0, 0]
selected_idx = 0

def set_led_percent(idx: int, pct: int):
    pct = max(0, min(100, int(pct)))
    brightness[idx] = pct
    # gpiozero PWMLED.value expects 0.0–1.0
    leds[idx].value = pct / 100.0

# ---------------- Web app ----------------
app = Flask(__name__)

TEMPLATE = """
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>LED Brightness Control</title>
    <style>
      body { font-family: system-ui, sans-serif; margin: 2rem; }
      form { width: 320px; padding: 1rem; border: 1px solid #ccc; border-radius: .5rem; }
      fieldset { border: none; padding: 0; margin: 1rem 0 0 0; }
      .muted { color: #555; font-size: .9rem; }
      button { margin-top: 1rem; padding: .5rem .75rem; }
      label { display: block; margin: .25rem 0; }
    </style>
  </head>
  <body>
    <form method="POST">
      <div class="muted">Brightness level:</div>
      <input type="range" name="level" min="0" max="100" value="{{ slider_value }}">
      <fieldset>
        <legend>Select LED:</legend>
        {% for i in range(3) %}
          <label>
            <input type="radio" name="led" value="{{ i }}" {% if i == selected %}checked{% endif %}>
            LED {{ i+1 }} ({{ levels[i] }}%)
          </label>
        {% endfor %}
      </fieldset>
      <button type="submit">Change Brightness</button>
    </form>
  </body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    global selected_idx
    slider_value = brightness[selected_idx]
    if request.method == "POST":
        try:
            led = int(request.form.get("led", selected_idx))
            lvl = int(request.form.get("level", brightness[led]))
        except ValueError:
            led, lvl = selected_idx, brightness[selected_idx]
        set_led_percent(led, lvl)
        selected_idx = led
        slider_value = lvl  # reflect what the user just set
    return render_template_string(
        TEMPLATE,
        levels=brightness,
        selected=selected_idx,
        slider_value=slider_value
    )

if __name__ == "__main__":
    try:
        app.run(host="0.0.0.0", port=8000)
    finally:
        for led in leds:
            try: led.close()
            except Exception: pass
