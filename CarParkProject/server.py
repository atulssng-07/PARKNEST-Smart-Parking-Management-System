"""
server.py  —  ParkNest Flask Backend
======================================
Bridges the OpenCV parking detector (main.py) with the website.

How it works:
  1. main.py runs detection and writes live slot data to a shared dict via
     a background thread (imported as a module).
  2. This server exposes REST endpoints the website polls every 2 seconds.
  3. Bookings are stored in-memory (easily swappable with a DB later).

Run order:
  1. python server.py          ← starts Flask + launches detector thread
  2. Open http://localhost:5000 in browser

Install requirements first:
  pip install flask flask-cors opencv-python cvzone numpy
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import cv2
import pickle
import numpy as np
import threading
import os
import sys
import time
import uuid
from datetime import datetime

# ─────────────────────────────────────────────────────────────
#  CONFIGURATION
# ─────────────────────────────────────────────────────────────
BASE_DIR   = r'c:\Users\atuls\OneDrive\Major Project\CarParkProject'
VIDEO_PATH = os.path.join(BASE_DIR, 'carPark.mp4')
POS_FILE   = os.path.join(BASE_DIR, 'CarParkPos')
THRESHOLD  = 850          # pixel count below → FREE
RATE_PER_HOUR = 50        # ₹ per hour

app = Flask(__name__)
CORS(app)  # Allow website (different port) to call this API

# ─────────────────────────────────────────────────────────────
#  SHARED STATE  (written by detector thread, read by API)
# ─────────────────────────────────────────────────────────────
state_lock = threading.Lock()

parking_state = {
    "slots": [],          # list of {slot_id, status, booked_by, booking_id}
    "total": 0,
    "free": 0,
    "occupied": 0,
    "last_updated": None,
    "detector_running": False
}

bookings = {}             # booking_id → booking dict

# ─────────────────────────────────────────────────────────────
#  LOAD PARKING POSITIONS
# ─────────────────────────────────────────────────────────────
def load_positions():
    if not os.path.exists(POS_FILE):
        print(f"[ERROR] '{POS_FILE}' not found. Run parkingSpacePicker.py first.")
        return []
    with open(POS_FILE, 'rb') as f:
        return pickle.load(f)

posList = load_positions()
if not posList:
    print("[WARNING] No parking positions loaded. Detection will not run.")

# Initialise slot state
with state_lock:
    parking_state["total"] = len(posList)
    parking_state["slots"] = [
        {"slot_id": i + 1, "status": "unknown",
         "booked_by": None, "booking_id": None}
        for i in range(len(posList))
    ]

# ─────────────────────────────────────────────────────────────
#  IMAGE PROCESSING
# ─────────────────────────────────────────────────────────────
def process_frame(img):
    gray    = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur    = cv2.GaussianBlur(gray, (3, 3), 1)
    thresh  = cv2.adaptiveThreshold(
                  blur, 255,
                  cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                  cv2.THRESH_BINARY_INV, 25, 16)
    median  = cv2.medianBlur(thresh, 5)
    kernel  = np.ones((3, 3), np.uint8)
    return cv2.dilate(median, kernel, iterations=1)

# ─────────────────────────────────────────────────────────────
#  DETECTOR THREAD  (runs main.py logic in background)
# ─────────────────────────────────────────────────────────────
def run_detector():
    global parking_state

    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        print(f"[DETECTOR] Cannot open video: {VIDEO_PATH}")
        return

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"[DETECTOR] Started — {len(posList)} slots, {total_frames} frames")

    with state_lock:
        parking_state["detector_running"] = True

    img_h_cap = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    img_w_cap = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))

    while True:
        current = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
        if total_frames > 0 and current >= total_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        success, img = cap.read()
        if not success or img is None:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            success, img = cap.read()
            if not success:
                print("[DETECTOR] Video stream failed. Stopping.")
                break

        imgPro = process_frame(img)
        img_h, img_w = imgPro.shape[:2]

        new_slots = []
        free_count = 0

        for idx, pos in enumerate(posList):
            x, y, w, h = pos if len(pos) == 4 else (*pos, 107, 48)

            if x < 0 or y < 0 or x + w > img_w or y + h > img_h:
                continue

            count  = cv2.countNonZero(imgPro[y:y + h, x:x + w])
            cv_status = "free" if count < THRESHOLD else "occupied"

            # Respect manual bookings — booked slot stays occupied on website
            with state_lock:
                existing = parking_state["slots"][idx] if idx < len(parking_state["slots"]) else {}
                booking_id = existing.get("booking_id")
                booked_by  = existing.get("booked_by")

            # If website booked it, keep it occupied regardless of CV
            final_status = "occupied" if booking_id else cv_status
            if final_status == "free":
                free_count += 1

            new_slots.append({
                "slot_id"   : idx + 1,
                "status"    : final_status,
                "booked_by" : booked_by,
                "booking_id": booking_id,
                "pixel_count": int(count)
            })

        with state_lock:
            parking_state["slots"]        = new_slots
            parking_state["free"]         = free_count
            parking_state["occupied"]     = len(new_slots) - free_count
            parking_state["total"]        = len(new_slots)
            parking_state["last_updated"] = datetime.now().strftime("%H:%M:%S")

        # Show OpenCV window (optional — comment out if running headless)
        for slot in new_slots:
            idx = slot["slot_id"] - 1
            pos = posList[idx]
            x, y, w, h = pos if len(pos) == 4 else (*pos, 107, 48)
            color = (0, 255, 0) if slot["status"] == "free" else (0, 0, 255)
            cv2.rectangle(img, (x, y), (x + w, y + h), color,
                          4 if slot["status"] == "free" else 2)
            cv2.putText(img, str(slot["slot_id"]),
                        (x + 2, y + h - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

        free_now = parking_state["free"]
        total_now = parking_state["total"]
        label = f'Free: {free_now}/{total_now}'
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 1, 2)
        cv2.rectangle(img, (90, 25), (110 + tw, 65), (0, 150, 0), -1)
        cv2.putText(img, label, (100, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

        cv2.imshow("ParkNest — Live Detection", img)
        if cv2.waitKey(10) & 0xFF in (ord('q'), ord('Q')):
            break

        time.sleep(0.03)   # ~30 fps cap

    cap.release()
    cv2.destroyAllWindows()
    with state_lock:
        parking_state["detector_running"] = False
    print("[DETECTOR] Stopped.")

# ─────────────────────────────────────────────────────────────
#  REST API ENDPOINTS
# ─────────────────────────────────────────────────────────────

# ---------- GET /api/status ----------
@app.route('/api/status', methods=['GET'])
def get_status():
    """Return live parking state — polled by website every 2 s."""
    with state_lock:
        return jsonify({
            "success": True,
            "total"  : parking_state["total"],
            "free"   : parking_state["free"],
            "occupied": parking_state["occupied"],
            "slots"  : parking_state["slots"],
            "last_updated": parking_state["last_updated"],
            "detector_running": parking_state["detector_running"]
        })

# ---------- POST /api/book ----------
@app.route('/api/book', methods=['POST'])
def book_slot():
    """Book a free slot."""
    data = request.get_json()
    slot_id      = data.get("slot_id")
    vehicle_no   = data.get("vehicle_no", "").strip().upper()
    duration_hrs = int(data.get("duration_hrs", 1))
    user_name    = data.get("user_name", "User")

    if not slot_id or not vehicle_no:
        return jsonify({"success": False, "message": "slot_id and vehicle_no required"}), 400

    with state_lock:
        slot = next((s for s in parking_state["slots"] if s["slot_id"] == slot_id), None)
        if not slot:
            return jsonify({"success": False, "message": f"Slot {slot_id} not found"}), 404
        if slot["status"] == "occupied":
            return jsonify({"success": False, "message": f"Slot {slot_id} is already occupied"}), 409

        booking_id = str(uuid.uuid4())[:8].upper()
        amount     = duration_hrs * RATE_PER_HOUR
        booked_at  = datetime.now().strftime("%d %b %Y, %H:%M")

        booking = {
            "booking_id"  : booking_id,
            "slot_id"     : slot_id,
            "vehicle_no"  : vehicle_no,
            "user_name"   : user_name,
            "duration_hrs": duration_hrs,
            "amount"       : amount,
            "booked_at"   : booked_at,
            "status"      : "active"
        }
        bookings[booking_id] = booking

        # Mark slot occupied
        slot["status"]     = "occupied"
        slot["booked_by"]  = vehicle_no
        slot["booking_id"] = booking_id
        parking_state["free"]     -= 1
        parking_state["occupied"] += 1

    return jsonify({"success": True, "booking": booking})

# ---------- POST /api/release ----------
@app.route('/api/release', methods=['POST'])
def release_slot():
    """Release / check-out a booked slot."""
    data = request.get_json()
    booking_id = data.get("booking_id", "").upper()

    if not booking_id or booking_id not in bookings:
        return jsonify({"success": False, "message": "Booking not found"}), 404

    booking = bookings[booking_id]
    slot_id = booking["slot_id"]
    booking["status"] = "completed"

    with state_lock:
        slot = next((s for s in parking_state["slots"] if s["slot_id"] == slot_id), None)
        if slot:
            slot["status"]     = "free"
            slot["booked_by"]  = None
            slot["booking_id"] = None
            parking_state["free"]     += 1
            parking_state["occupied"] -= 1

    return jsonify({"success": True, "message": f"Slot {slot_id} released", "booking": booking})

# ---------- GET /api/bookings ----------
@app.route('/api/bookings', methods=['GET'])
def get_bookings():
    """Return all bookings (optionally filter by vehicle_no)."""
    vehicle = request.args.get("vehicle_no", "").upper()
    result = [b for b in bookings.values()
              if not vehicle or b["vehicle_no"] == vehicle]
    return jsonify({"success": True, "bookings": result})

# ---------- GET /api/bill ----------
@app.route('/api/bill', methods=['GET'])
def get_bill():
    """Calculate bill for given hours."""
    hours  = int(request.args.get("hours", 1))
    amount = hours * RATE_PER_HOUR
    return jsonify({"success": True, "hours": hours,
                    "rate_per_hour": RATE_PER_HOUR, "total": amount})

# ─────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────
if __name__ == '__main__':
    if posList:
        detector_thread = threading.Thread(target=run_detector, daemon=True)
        detector_thread.start()
    else:
        print("[WARNING] Detector not started — no parking positions loaded.")

    print("\n" + "="*55)
    print("  ParkNest Server running at http://localhost:5000")
    print("  Open home.html in your browser to use the portal")
    print("="*55 + "\n")

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)