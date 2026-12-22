import os
import sys
# Ensure project root (AgenteTetris) is on sys.path so `src` package can be imported
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
from src.video.roi_detector import capture_window_image
import pygetwindow as gw
import cv2

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'IterationsTimings')
os.makedirs(OUT_DIR, exist_ok=True)
OUT_PATH = os.path.join(OUT_DIR, 'printwindow_capture.png')

# Use pygetwindow to find the Brave window reliably
windows = gw.getWindowsWithTitle('TETR.IO')
hwnd = None
if windows:
    w = windows[0]
    try:
        hwnd = w._hWnd
    except Exception:
        hwnd = None

if not hwnd:
    print('No TETR.IO window handle found (pygetwindow)')
    sys.exit(2)

img, (x, y) = capture_window_image(hwnd, use_printwindow=True)
if img is None:
    print('capture failed')
    sys.exit(1)

cv2.imwrite(OUT_PATH, img)
print('Wrote', OUT_PATH, 'size', img.shape)
