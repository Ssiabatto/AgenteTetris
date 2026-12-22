import win32gui

def enum(hwnd, lParam):
    try:
        txt = win32gui.GetWindowText(hwnd)
        if txt and win32gui.IsWindowVisible(hwnd):
            print(hwnd, ":", txt)
    except Exception:
        pass

if __name__ == '__main__':
    win32gui.EnumWindows(enum, None)
