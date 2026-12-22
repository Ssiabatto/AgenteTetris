from .capture_base import BaseWindowCapture
from .roi_detector import compute_board_roi_from_template
import os


class WindowCapture(BaseWindowCapture):
    # fallback defaults (used if detection not available)
    w = 164
    h = 358
    cropped_x = 375
    cropped_y = 400

    def __init__(self, window_name=None):
        # try to auto-detect using provided detection/board.png template
        try:
            repo_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            tpl = os.path.join(repo_root, 'detection', 'board.png')
            roi = compute_board_roi_from_template(tpl)
            if roi:
                x, y, tw, th = roi
                self.cropped_x = x
                self.cropped_y = y
                self.w = tw
                self.h = th
        except Exception:
            pass
        super().__init__(window_name)