import cv2
import pickle
import cvzone
import numpy as np
import os
import sys

# ============================================================
#  PARKING LOT DETECTION  –  main.py
#  Reads slot positions saved by parkingSpacePicker.py and
#  runs real-time free/occupied detection on carPark.mp4
# ============================================================

# ---------------- PATHS  (must match parkingSpacePicker.py) ----------------
BASE_DIR    = r'c:\Users\atuls\OneDrive\Major Project\CarParkProject'
VIDEO_PATH  = os.path.join(BASE_DIR, 'carPark.mp4')
POS_FILE    = os.path.join(BASE_DIR, 'CarParkPos')   # ← same name as picker

os.chdir(BASE_DIR)   # makes relative file references safe

# ---------------- THRESHOLD (tune if needed) ----------------
THRESHOLD = 855   # non-zero pixel count below this → FREE slot

# ================================================================
#  LOAD PARKING POSITIONS
# ================================================================
if not os.path.exists(POS_FILE):
    print(f"[ERROR] '{POS_FILE}' not found.")
    print("        Run parkingSpacePicker.py first to mark the slots.")
    sys.exit(1)

with open(POS_FILE, 'rb') as f:
    posList = pickle.load(f)

if not posList:
    print("[ERROR] CarParkPos file is empty. Mark slots with parkingSpacePicker.py.")
    sys.exit(1)

print(f"[OK] Loaded {len(posList)} parking slots from '{POS_FILE}'")

# ================================================================
#  OPEN VIDEO
# ================================================================
cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    print(f"[ERROR] Cannot open video: '{VIDEO_PATH}'")
    print("        Check that 'carPark.mp4' is in the CarParkProject folder.")
    sys.exit(1)

TOTAL_FRAMES = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print(f"[OK] Video opened: '{VIDEO_PATH}'  ({TOTAL_FRAMES} frames)")


# ================================================================
#  IMAGE PROCESSING PIPELINE
# ================================================================
def process_frame(img):
    """Convert BGR frame to binary image ready for pixel counting."""
    gray    = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur    = cv2.GaussianBlur(gray, (3, 3), 1)
    thresh  = cv2.adaptiveThreshold(
                  blur, 255,
                  cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                  cv2.THRESH_BINARY_INV,
                  25, 16)
    median  = cv2.medianBlur(thresh, 5)
    kernel  = np.ones((3, 3), np.uint8)
    dilated = cv2.dilate(median, kernel, iterations=1)
    return dilated


# ================================================================
#  PARKING SPACE CHECKER
# ================================================================
def check_parking_spaces(imgPro, img):
    """
    Draws coloured rectangles on img and counts free spaces.
    Returns (free_count, slot_detail_list).
    """
    img_h, img_w = imgPro.shape[:2]
    free_count   = 0
    details      = []

    for idx, pos in enumerate(posList):

        # unpack – picker always saves 4-tuples (x, y, w, h)
        if len(pos) == 4:
            x, y, w, h = pos
        else:
            # legacy 2-tuple fallback
            x, y = pos
            w, h = 107, 48

        # boundary guard – skip slots outside frame
        if x < 0 or y < 0 or x + w > img_w or y + h > img_h:
            continue

        # count foreground pixels in this slot
        crop  = imgPro[y:y + h, x:x + w]
        count = cv2.countNonZero(crop)

        if count < THRESHOLD:
            status    = "free"
            color     = (0, 255, 0)   # green
            thickness = 4
            free_count += 1
        else:
            status    = "occupied"
            color     = (0, 0, 255)   # red
            thickness = 2

        # draw slot rectangle
        cv2.rectangle(img, (x, y), (x + w, y + h), color, thickness)

        # slot number label
        cv2.putText(img, str(idx + 1),
                    (x + 2, y + h - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (255, 255, 255), 1)

        details.append({
            "slot_id"    : idx + 1,
            "x"          : x, "y": y,
            "width"      : w, "height": h,
            "pixel_count": count,
            "status"     : status
        })

    # HUD overlay
    cvzone.putTextRect(
        img,
        f'Free: {free_count}/{len(posList)}',
        (100, 50),
        scale=2, thickness=3, offset=10,
        colorR=(0, 180, 0)
    )

    return free_count, details


# ================================================================
#  MAIN LOOP
# ================================================================
print("[INFO] Detection running … press Q to quit.\n")

while True:

    # loop video when it ends
    current = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
    if TOTAL_FRAMES > 0 and current >= TOTAL_FRAMES:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    success, img = cap.read()

    # graceful recovery if a frame read fails
    if not success or img is None:
        print("[WARNING] Frame read failed – rewinding video…")
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        success, img = cap.read()
        if not success:
            print("[ERROR] Cannot read any frame. Exiting.")
            break

    # process and detect
    imgPro = process_frame(img)
    free_spaces, slot_data = check_parking_spaces(imgPro, img)

    # console log every 30 frames to reduce spam
    if current % 30 == 0:
        print(f"  Frame {current:5d} | Free: {free_spaces}/{len(posList)}")

    cv2.imshow("Parking Detection", img)

    key = cv2.waitKey(10) & 0xFF
    if key in (ord('q'), ord('Q')):
        print("\n[INFO] Quit signal received.")
        break

cap.release()
cv2.destroyAllWindows()
print("[INFO] Done.")