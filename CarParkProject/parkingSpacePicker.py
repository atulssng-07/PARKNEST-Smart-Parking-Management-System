import cv2
import pickle
import os

# ============================================================
#  PARKING SPACE PICKER
#  - LEFT CLICK + DRAG  → draw a parking slot rectangle
#  - RIGHT CLICK        → delete a slot under the cursor
#  - Press Q            → quit and save
# ============================================================

# ---------------- PATHS (shared with main.py) ----------------
BASE_DIR   = r'c:\Users\atuls\OneDrive\Major Project\CarParkProject'
POS_FILE   = os.path.join(BASE_DIR, 'CarParkPos')      # ← same name used by main.py
IMAGE_FILE = os.path.join(BASE_DIR, 'carParkImg.png')  # static reference image

# ---------------- LOAD EXISTING POSITIONS ----------------
if os.path.exists(POS_FILE):
    with open(POS_FILE, 'rb') as f:
        posList = pickle.load(f)
    print(f"[INFO] Loaded {len(posList)} existing parking slots from '{POS_FILE}'")
else:
    posList = []
    print("[INFO] No existing slots found. Starting fresh.")

# ---------------- VALIDATE IMAGE ----------------
if not os.path.exists(IMAGE_FILE):
    print(f"[ERROR] Reference image not found: {IMAGE_FILE}")
    print("        Place 'carParkImg.png' in the CarParkProject folder and re-run.")
    exit(1)

# ---------------- GLOBALS ----------------
drawing = False
ix, iy  = -1, -1
img     = None   # current display frame


# ---------------- SAVE HELPER ----------------
def save_positions():
    with open(POS_FILE, 'wb') as f:
        pickle.dump(posList, f)
    print(f"  [SAVED] {len(posList)} slots → '{POS_FILE}'")


# ---------------- DRAW ALL SLOTS ----------------
def draw_slots(base_img):
    """Return a fresh copy of base_img with all slot rectangles drawn."""
    frame = base_img.copy()
    for i, (x, y, w, h) in enumerate(posList):
        cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 255), 2)
        cv2.putText(frame, str(i + 1), (x + 2, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
    # HUD
    cv2.putText(frame, f"Slots: {len(posList)}  |  L-drag=Add  R-click=Del  Q=Quit",
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
    return frame


# ---------------- MOUSE CALLBACK ----------------
def mouse_handler(event, x, y, flags, param):
    global ix, iy, drawing, img, posList

    # ---- LEFT BUTTON DOWN: start drawing ----
    if event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        ix, iy  = x, y

    # ---- MOUSE MOVE: show live rubber-band rectangle ----
    elif event == cv2.EVENT_MOUSEMOVE and drawing:
        preview = draw_slots(base_img)
        cv2.rectangle(preview, (ix, iy), (x, y), (0, 200, 255), 2)
        cv2.imshow(WINDOW, preview)

    # ---- LEFT BUTTON UP: finalise rectangle ----
    elif event == cv2.EVENT_LBUTTONUP and drawing:
        drawing = False
        w = abs(x - ix)
        h = abs(y - iy)
        if w > 5 and h > 5:          # ignore accidental tiny clicks
            pos = (min(ix, x), min(iy, y), w, h)
            posList.append(pos)
            save_positions()
            print(f"  [ADD]  Slot {len(posList)}: {pos}")
        else:
            print("  [SKIP] Rectangle too small – ignored.")

    # ---- RIGHT CLICK: delete slot under cursor ----
    if event == cv2.EVENT_RBUTTONDOWN:
        for i, (x1, y1, w, h) in enumerate(posList):
            if x1 <= x <= x1 + w and y1 <= y <= y1 + h:
                print(f"  [DEL]  Slot {i + 1}: {posList[i]}")
                posList.pop(i)
                save_positions()
                break


# ---------------- MAIN LOOP ----------------
WINDOW   = "Parking Space Picker"
base_img = cv2.imread(IMAGE_FILE)

if base_img is None:
    print(f"[ERROR] cv2.imread failed for '{IMAGE_FILE}'. File may be corrupt.")
    exit(1)

print("\n========== PARKING SPACE PICKER ==========")
print("  LEFT-DRAG  → draw a parking slot")
print("  RIGHT-CLICK → delete a slot")
print("  Q          → quit & save")
print("==========================================\n")

cv2.namedWindow(WINDOW)
cv2.setMouseCallback(WINDOW, mouse_handler)

while True:
    img = draw_slots(base_img)
    cv2.imshow(WINDOW, img)

    key = cv2.waitKey(20) & 0xFF
    if key in (ord('q'), ord('Q')):
        print(f"\n[INFO] Quitting. {len(posList)} slots saved to '{POS_FILE}'.")
        break

cv2.destroyAllWindows()