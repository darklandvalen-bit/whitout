import cv2
import numpy as np
import pyautogui
import time
import random
import sys
import threading
import platform

if platform.system() != "Windows":
    print("⚠ Overlay HUD only works on Windows for always-on-top")
    sys.exit(1)

import win32gui
import win32con

# ---------------- SAFETY ----------------
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0
# ---------------------------------------

# ---------------- CONFIG ----------------
ANCHOR_TEMPLATE = "Templates/Anchors/37anchor.PNG"
LOOT_TEMPLATE   = "Templates/Loot/loot.png"
BOOTS_TEMPLATE  = "Templates/Loot/boots.PNG"
BOOTS2_TEMPLATE = "Templates/Loot/boots.2.PNG"

ANCHOR_CONFIDENCE = 0.80
LOOT_CONFIDENCE   = 0.82

CHEST_OFFSET_X = 90
CHEST_OFFSET_Y = 70

POST_ATTACK_WAIT = (7, 8)
ANCHOR_BEFORE_LOOT = (9, 11)

ROTATE_TIME = (0.5, 1.0)
LOOT_ATTEMPTS = (1, 3)

EXCLUDE_W = 280
EXCLUDE_H = 70

# ---------------- GLOBAL STATE FOR A KEY ----------------
a_press_count = 0
max_a_presses = 28
post_a_press_operation_time = 20 * 60  # 20 minutes
post_a_press_start_time = None

# ---------------- LOAD TEMPLATES ----------------
anchor_template = cv2.imread(ANCHOR_TEMPLATE, cv2.IMREAD_GRAYSCALE)
loot_template   = cv2.imread(LOOT_TEMPLATE, cv2.IMREAD_GRAYSCALE)
boots_template  = cv2.imread(BOOTS_TEMPLATE, cv2.IMREAD_GRAYSCALE)
boots2_template = cv2.imread(BOOTS2_TEMPLATE, cv2.IMREAD_GRAYSCALE)

if any(t is None for t in [anchor_template, loot_template, boots_template, boots2_template]):
    print("❌ Failed to load templates")
    sys.exit(1)

print("✔ Templates loaded")

# ---------------- UTILS ----------------
def screenshot_rgb():
    return np.array(pyautogui.screenshot())

def screenshot_gray():
    return cv2.cvtColor(screenshot_rgb(), cv2.COLOR_RGB2GRAY)

def find_template(gray, template, confidence, exclude=None):
    search_img = gray.copy()
    if exclude:
        ex, ey, ew, eh = exclude
        search_img[ey:ey+eh, ex:ex+ew] = 0
    h, w = template.shape
    res = cv2.matchTemplate(search_img, template, cv2.TM_CCOEFF_NORMED)
    yloc, xloc = np.where(res >= confidence)
    for (x, y) in zip(xloc, yloc):
        return (x, y, w, h)
    return None

def human_click(x, y):
    pyautogui.moveTo(
        x + random.randint(-2, 2),
        y + random.randint(-2, 2),
        duration=random.uniform(0.08, 0.15)
    )
    time.sleep(random.uniform(0.02, 0.05))
    pyautogui.mouseDown()
    time.sleep(random.uniform(0.03, 0.06))
    pyautogui.mouseUp()

def rotate_screen_random():
    global current_phase
    current_phase = "Rotating"
    key = random.choice(['left', 'right'])
    pyautogui.keyDown(key)
    time.sleep(random.uniform(*ROTATE_TIME))
    pyautogui.keyUp(key)

def set_anchor_exclusion(anchor):
    global last_anchor_exclusion
    x, y, _, _ = anchor
    last_anchor_exclusion = (x, y, EXCLUDE_W, EXCLUDE_H)

# ---------------- ACTIONS ----------------
def attack_anchor(anchor):
    global current_phase
    current_phase = "Attacking Anchors"
    x, y, w, h = anchor
    cx = x + w // 2 + CHEST_OFFSET_X
    cy = y + h // 2 + CHEST_OFFSET_Y
    human_click(cx, cy)

def search_boots_phase():
    global current_phase
    current_phase = "Searching Boots"
    gray = screenshot_gray()
    clicked_any = False

    for template in [boots_template, boots2_template]:
        res = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
        yloc, xloc = np.where(res >= LOOT_CONFIDENCE)
        for (x, y) in zip(xloc, yloc):
            h, w = template.shape
            human_click(x + w // 2, y + h // 2)
            clicked_any = True
            time.sleep(0.5)

    if clicked_any:
        time.sleep(2)
    return clicked_any

def pickup_loot():
    global current_phase
    current_phase = "Looting"
    gray = screenshot_gray()
    for template in [boots_template, boots2_template, loot_template]:
        loot = find_template(gray, template, LOOT_CONFIDENCE)
        if loot:
            x, y, w, h = loot
            human_click(x + w // 2 + 5, y + h // 2 + 5)
            return True
    return False

# ---------------- PERIODIC A KEY ----------------
def periodic_a_key():
    global a_press_count, post_a_press_start_time, current_phase
    while True:
        # After max presses, start the post-operation timer
        if a_press_count >= max_a_presses:
            if post_a_press_start_time is None:
                post_a_press_start_time = time.time()
            elif time.time() - post_a_press_start_time > post_a_press_operation_time:
                print("🛑 Ending bot after 20 minutes post A key presses")
                sys.exit(0)

        time.sleep(600)  # 10 minutes = 600 seconds

        # Press A key manually-like (human) 
        pyautogui.keyDown('a')
        time.sleep(random.uniform(0.05, 0.12))
        pyautogui.keyUp('a')

        a_press_count += 1
        current_phase = f"Pressed A {a_press_count} times"

# ---------------- OVERLAY ----------------
def make_overlay_on_top(window_name="Bot HUD"):
    hwnd = win32gui.FindWindow(None, window_name)
    if hwnd:
        win32gui.SetWindowPos(
            hwnd, win32con.HWND_TOPMOST,
            0, 0, 0, 0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
        )

def overlay_thread():
    global current_phase
    width, height = 288, 192
    screen_width, screen_height = pyautogui.size()
    window_x = screen_width - width - 10
    window_y = screen_height - height - 50

    cv2.namedWindow("Bot HUD", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Bot HUD", width, height)
    cv2.moveWindow("Bot HUD", window_x, window_y)

    while True:
        overlay = np.zeros((height, width, 3), dtype=np.uint8)
        overlay[:] = 20
        cv2.putText(
            overlay,
            f"Phase: {current_phase}",
            (10, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )
        cv2.imshow("Bot HUD", overlay)
        make_overlay_on_top("Bot HUD")
        if cv2.waitKey(50) & 0xFF == 27:
            break
    cv2.destroyAllWindows()

# ---------------- THREADS ----------------
threading.Thread(target=overlay_thread, daemon=True).start()
threading.Thread(target=periodic_a_key, daemon=True).start()

# ---------------- MAIN LOOP ----------------
anchor_hits = 0
anchor_target = random.randint(*ANCHOR_BEFORE_LOOT)
state_cooldown = 0
current_phase = "Starting"
last_anchor_exclusion = None

print("🤖 Bot running (Ctrl+C to stop)")

try:
    while True:
        if time.time() < state_cooldown:
            time.sleep(0.05)
            continue

        current_phase = "Searching Anchors"
        gray = screenshot_gray()

        anchor = find_template(
            gray,
            anchor_template,
            ANCHOR_CONFIDENCE,
            exclude=last_anchor_exclusion
        )

        if anchor:
            set_anchor_exclusion(anchor)
            attack_anchor(anchor)

            anchor_hits += 1
            state_cooldown = time.time() + random.uniform(*POST_ATTACK_WAIT)

            if anchor_hits >= anchor_target:
                search_boots_phase()
                for _ in range(random.randint(*LOOT_ATTEMPTS)):
                    pickup_loot()
                    time.sleep(1.5)
                search_boots_phase()
                time.sleep(2)
                anchor_hits = 0
                anchor_target = random.randint(*ANCHOR_BEFORE_LOOT)
        else:
            rotate_screen_random()

        time.sleep(0.1)

except KeyboardInterrupt:
    print("\n🛑 Bot stopped")
    cv2.destroyAllWindows()
