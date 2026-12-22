import os
import cv2
import numpy as np
import win32gui, win32ui, win32con
import ctypes
from ctypes import wintypes


def capture_desktop_image():
    hwnd = win32gui.GetDesktopWindow()
    left, top, right, bot = win32gui.GetWindowRect(hwnd)
    w = right - left
    h = bot - top

    wDC = win32gui.GetWindowDC(hwnd)
    dcObj = win32ui.CreateDCFromHandle(wDC)
    cDC = dcObj.CreateCompatibleDC()
    dataBitMap = win32ui.CreateBitmap()
    dataBitMap.CreateCompatibleBitmap(dcObj, w, h)
    cDC.SelectObject(dataBitMap)
    cDC.BitBlt((0, 0), (w, h), dcObj, (0, 0), win32con.SRCCOPY)

    signedIntsArray = dataBitMap.GetBitmapBits(True)
    img = np.frombuffer(signedIntsArray, dtype='uint8')
    img.shape = (h, w, 4)

    # free resources
    dcObj.DeleteDC()
    cDC.DeleteDC()
    win32gui.ReleaseDC(hwnd, wDC)
    win32gui.DeleteObject(dataBitMap.GetHandle())

    img = img[..., :3]
    img = np.ascontiguousarray(img)
    return img


def capture_window_image(hwnd, use_printwindow=True):
    """Try to capture the given window using PrintWindow (works even if occluded
    in many cases). Falls back to a desktop crop if PrintWindow fails.
    Returns BGR image or None on failure.
    """
    try:
        left, top, right, bot = win32gui.GetWindowRect(hwnd)
        w = max(1, right - left)
        h = max(1, bot - top)

        # create DCs and a bitmap
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, w, h)
        saveDC.SelectObject(saveBitMap)

        printed = False
        if use_printwindow:
            try:
                PW = ctypes.windll.user32.PrintWindow
                res = PW(hwnd, saveDC.GetSafeHdc(), 0)
                printed = (res == 1)
            except Exception:
                printed = False

        if not printed:
            # fallback: copy from the desktop and crop to window rect
            desktop_hwnd = win32gui.GetDesktopWindow()
            desktop_dc = win32gui.GetWindowDC(desktop_hwnd)
            desktop_mfc = win32ui.CreateDCFromHandle(desktop_dc)
            saveDC.BitBlt((0, 0), (w, h), desktop_mfc, (left, top), win32con.SRCCOPY)
            desktop_mfc.DeleteDC()

        signedIntsArray = saveBitMap.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (h, w, 4)

        # free resources
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        win32gui.DeleteObject(saveBitMap.GetHandle())

        img = img[..., :3]
        return np.ascontiguousarray(img), (left, top)
    except Exception:
        return None, (0, 0)


def find_template_on_desktop(template_path, threshold=0.8, window_title=None, scales=None, debug_out=None):
    """Find the best match for a template either on the desktop or inside a
    specific window (by title). Supports multi-scale matching for DPI/scaling.

    Returns ((x,y), w, h, score) where (x,y) are desktop coords of top-left
    or None on failure.
    """
    if not os.path.exists(template_path):
        return None
    tpl_orig = cv2.imread(template_path)
    if tpl_orig is None:
        return None

    # scales to try (relative to template). Default: try small variations.
    if scales is None:
        scales = [0.6, 0.75, 0.9, 1.0, 1.1, 1.25, 1.4]

    # get search image: either the specified window or full desktop
    search_img = None
    offset = (0, 0)
    if window_title:
        # find window by title substring
        hwnd = None
        def _enum(hwnd_try, lparam):
            nonlocal hwnd
            try:
                text = win32gui.GetWindowText(hwnd_try)
                if window_title.lower() in text.lower():
                    hwnd = hwnd_try
                    return False
            except Exception:
                pass
            return True
        try:
            win32gui.EnumWindows(_enum, None)
        except Exception:
            pass
        if hwnd:
            img, (ox, oy) = capture_window_image(hwnd, use_printwindow=True)
            if img is not None:
                search_img = img
                offset = (ox, oy)

    if search_img is None:
        search_img = capture_desktop_image()

    best = None  # (score, (x,y), w, h, scale)
    try:
        for s in scales:
            if abs(s - 1.0) < 1e-6:
                tpl = tpl_orig
            else:
                neww = max(1, int(tpl_orig.shape[1] * s))
                newh = max(1, int(tpl_orig.shape[0] * s))
                tpl = cv2.resize(tpl_orig, (neww, newh), interpolation=cv2.INTER_AREA)

            if tpl.shape[0] >= search_img.shape[0] or tpl.shape[1] >= search_img.shape[1]:
                continue

            res = cv2.matchTemplate(search_img, tpl, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)
            if best is None or max_val > best[0]:
                best = (max_val, max_loc, tpl.shape[1], tpl.shape[0], s)

        if best and best[0] >= threshold:
            score, top_left, tw, th, scale = best
            x = int(top_left[0] + offset[0])
            y = int(top_left[1] + offset[1])
            # optional debug output
            if debug_out:
                try:
                    dbg_dir = os.path.dirname(debug_out)
                    os.makedirs(dbg_dir, exist_ok=True)
                    vis = search_img.copy()
                    cv2.rectangle(vis, top_left, (top_left[0]+tw, top_left[1]+th), (0,255,0), 2)
                    cv2.putText(vis, f"score={score:.3f} scale={scale}", (10,30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)
                    cv2.imwrite(debug_out, vis)
                except Exception:
                    pass
            return (x, y), tw, th, score
        else:
            # Try ORB feature-match fallback (more robust to scaling/occlusion)
            try:
                orb_res = _try_orb_match(search_img, tpl_orig)
                if orb_res is not None:
                    (tx, ty, tw, th, inlier_ratio, corners) = orb_res
                    # translate by offset (window capture)
                    x = int(tx + offset[0])
                    y = int(ty + offset[1])
                    if debug_out:
                        try:
                            vis = search_img.copy()
                            # draw polygon
                            pts = corners.reshape(-1,2).astype(int)
                            cv2.polylines(vis, [pts], True, (255,0,0), 3)
                            cv2.putText(vis, f"orb_inlier={inlier_ratio:.2f}", (10,60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,0,0), 2)
                            cv2.imwrite(debug_out.replace('.png','_orb.png'), vis)
                        except Exception:
                            pass
                    return (x, y), tw, th, float(inlier_ratio)
            except Exception:
                pass
            return None
    except Exception:
        return None


def _try_orb_match(search_img, tpl_img, min_matches=8):
    """Attempt ORB feature matching between tpl_img and search_img.
    Returns (x,y,w,h,inlier_ratio,corners) or None.
    """
    try:
        # convert to gray
        gray_search = cv2.cvtColor(search_img, cv2.COLOR_BGR2GRAY)
        gray_tpl = cv2.cvtColor(tpl_img, cv2.COLOR_BGR2GRAY)

        orb = cv2.ORB_create(2000)
        kp1, des1 = orb.detectAndCompute(gray_tpl, None)
        kp2, des2 = orb.detectAndCompute(gray_search, None)
        if des1 is None or des2 is None or len(kp1) < 4 or len(kp2) < 4:
            return None

        # BFMatcher with Hamming for ORB
        bf = cv2.BFMatcher(cv2.NORM_HAMMING)
        matches = bf.knnMatch(des1, des2, k=2)

        # ratio test
        good = []
        for m,n in matches:
            if m.distance < 0.75 * n.distance:
                good.append(m)

        if len(good) < min_matches:
            return None

        src_pts = np.float32([ kp1[m.queryIdx].pt for m in good ]).reshape(-1,1,2)
        dst_pts = np.float32([ kp2[m.trainIdx].pt for m in good ]).reshape(-1,1,2)

        M, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
        if M is None:
            return None

        matches_mask = mask.ravel().tolist()
        inliers = sum(matches_mask)
        inlier_ratio = inliers / float(len(good)) if len(good)>0 else 0.0

        h, w = gray_tpl.shape
        pts = np.float32([[0,0],[w,0],[w,h],[0,h]]).reshape(-1,1,2)
        dst = cv2.perspectiveTransform(pts, M)
        dst_flat = dst.reshape(-1,2)
        x_min = int(np.min(dst_flat[:,0]))
        y_min = int(np.min(dst_flat[:,1]))
        x_max = int(np.max(dst_flat[:,0]))
        y_max = int(np.max(dst_flat[:,1]))
        w_rect = max(1, x_max - x_min)
        h_rect = max(1, y_max - y_min)
        return (x_min, y_min, w_rect, h_rect, inlier_ratio, dst_flat)
    except Exception:
        return None


def compute_board_roi_from_template(template_path):
    """Return (x,y,w,h) for a detected template. For board templates we
    expand the region upward to include 2 extra logical rows (approx).
    """
    # allow passing a window title via env var to prefer window-captured image
    found = find_template_on_desktop(template_path)
    if not found:
        return None
    (x, y), tw, th, score = found
    # Estimate single row height assuming template covers 20 visible rows
    try:
        row_h = max(1, int(th / 20))
    except Exception:
        row_h = 0
    extra = row_h * 2
    new_y = max(0, y - extra)
    new_h = th + extra
    return (x, new_y, tw, new_h)
