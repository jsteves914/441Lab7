# file: led_server_ajax.py
from flask import Flask, request, jsonify, render_template_string
import os

# ---------------- Hardware setup ----------------
PIN_MAP = [17, 27, 22]  # LED1, LED2, LED3 (BCM numbering)

class _MockPWM:
    def __init__(self, pin): self.value = 0.0
    def close(self): pass

try:
    if os.getenv("MOCK_GPIO"): raise ImportError
    from gpiozero import PWMLED
    _LED = PWMLED
except Exception:
    _LED = _MockPWM

leds = [_LED(pin) for pin in PIN_MAP]
levels = [0, 0, 0]  # percent 0–100, persisted in memory


def set_led(idx: int, pct: int):
    pct = max(0, min(100, int(pct)))
    levels[idx] = pct
    leds[idx].value = pct / 100.0


# ---------------- Web app ----------------
app = Flask(__name__)

PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>LED Controller (Live Sliders)</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    :root { font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
    .card { width: 420px; padding: 1rem 1.25rem; border: 1px solid #d0d0d0; border-radius: .6rem; }
    .row { display: grid; grid-template-columns: 5rem 1fr 3rem; gap: .75rem; align-items: center; margin:.65rem 0; }
    .name { font-weight: 600; }
    .val { text-align: right; width: 3rem; }
    input[type=range] { width: 100%; }
    .muted { color: #666; font-size: .9rem; margin-bottom: .25rem; }
  </style>
</head>
<body>
  <div class="card">
    <div class="muted">Drag any slider to change brightness. Values sync instantly.</div>

    {% for i in range(3) %}
      <div class="row">
        <div class="name">LED{{ i+1 }}</div>
        <input class="slider" type="range" min="0" max="100" value="{{ levels[i] }}" data-idx="{{ i }}">
        <div class="val" id="v{{ i }}">{{ levels[i] }}</div>
      </div>
    {% endfor %}
  </div>

  <script>
    // Debounce helper so we don't spam the server while sliding
    function debounce(fn, ms) {
      let t; 
      return function(...args) {
        clearTimeout(t); 
        t = setTimeout(() => fn.apply(this, args), ms);
      }
    }

    const sliders = document.querySelectorAll('.slider');

    // Update the numeric label next to a slider immediately
    function paintNumber(idx, val){
      document.getElementById('v' + idx).textContent = String(val);
    }

    // After the server confirms, refresh displayed state from server truth
    async function refreshState(){
      try{
        const r = await fetch('/api/state');
        const data = await r.json();
        if(Array.isArray(data.levels)){
          data.levels.forEach((pct, i) => {
            const s = document.querySelector('.slider[data-idx="'+i+'"]');
            if(s){ s.value = pct; }
            paintNumber(i, pct);
          });
        }
      }catch(e){ /* ignore for now */ }
    }

    // Post an update for one LED
    const postUpdate = debounce(async function(idx, value){
      try{
        await fetch('/api/brightness', {
          method: 'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({ led: idx, level: Number(value) })
        });
        // Pull the authoritative state back (covers bounds-clamping)
        refreshState();
      }catch(e){
        // Optional: show a toast/message
        console.error(e);
      }
    }, 80); // ~12 req/s max while dragging

    // Wire up sliders
    sliders.forEach(s => {
      const idx = Number(s.dataset.idx);
      s.addEventListener('input', e => {
        const val = e.target.value;
        paintNumber(idx, val); // instant visual feedback
        postUpdate(idx, val);  // send to server (debounced)
      });
    });

    // Sync with server on first paint
    refreshState();
  </script>
</body>
</html>
"""

@app.route("/", methods=["GET"])
def page():
    # Send full HTML + JS to the client
    return render_template_string(PAGE, levels=levels)

@app.route("/api/state", methods=["GET"])
def api_state():
    return jsonify({"levels": levels})

@app.route("/api/brightness", methods=["POST"])
def api_brightness():
    data = request.get_json(silent=True) or {}
    try:
        idx = int(data.get("led", 0))
        lvl = int(data.get("level", 0))
        if not 0 <= idx < 3:
            return jsonify({"error": "invalid LED index"}), 400
        set_led(idx, lvl)
        return jsonify({"ok": True, "levels": levels})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

if __name__ == "__main__":
    try:
        app.run(host="0.0.0.0", port=8000, debug=False)
    finally:
        for led in leds:
            try: led.close()
            except Exception: pass
