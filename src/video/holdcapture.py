from .capture_base import BaseWindowCapture
from .roi_detector import find_template_on_desktop
import os


class WindowCapture(BaseWindowCapture):
    # fallback defaults
    w = 80
    h = 50
    cropped_x = 315
    cropped_y = 390

    def __init__(self, window_name=None):
        try:
            repo_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            tpl = os.path.join(repo_root, 'detection', 'hold.png')
            found = find_template_on_desktop(tpl)
            if found:
                (x, y), tw, th = found
                self.cropped_x = x
                self.cropped_y = y
                self.w = tw
                self.h = th
        except Exception:
            pass
        super().__init__(window_name)