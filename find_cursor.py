# -*- coding: utf-8 -*-
"""
FindCursor - 轻点 Ctrl 键，高亮鼠标位置。
纯 Win32 API 实现，零第三方依赖，可直接用 PyInstaller 打包成单文件 exe。
"""
import ctypes
import json
import math
import os
import struct
import sys
import threading
import time
import traceback
from ctypes import wintypes

# ---------------------------------------------------------------------------
# 基础类型与常量
# ---------------------------------------------------------------------------
LONG = ctypes.c_long
DWORD = ctypes.c_ulong
UINT = ctypes.c_uint
BOOL = ctypes.c_int
WORD = ctypes.c_ushort
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
LRESULT = ctypes.c_ssize_t
HANDLE = ctypes.c_void_p
HWND = HANDLE
HINSTANCE = HANDLE
HICON = HANDLE
HCURSOR = HANDLE
HBRUSH = HANDLE
HDC = HANDLE
HMENU = HANDLE
HGDIOBJ = HANDLE
HPEN = HANDLE
LPVOID = ctypes.c_void_p
ATOM = ctypes.c_ushort

FALSE, TRUE = 0, 1

WM_NULL = 0x0000
WM_QUIT = 0x0012
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_PAINT = 0x000F
WM_COMMAND = 0x0111
WM_TIMER = 0x0113
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_USER = 0x0400
WM_TRAY = WM_USER + 1
WM_APP_SHOW = WM_USER + 2
WM_APP_QUIT = WM_USER + 3

WH_KEYBOARD_LL = 13
HC_ACTION = 0

WS_OVERLAPPED = 0x00000000
WS_POPUP = 0x80000000
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080

CS_HREDRAW = 0x0002
CS_VREDRAW = 0x0001

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

HWND_TOPMOST = HANDLE(-1)

LWA_COLORKEY = 0x00000001
ULW_ALPHA = 0x00000002

PS_SOLID = 0
TRANSPARENT = 1

VN = 0x00030000
LR_DEFAULTCOLOR = 0x0000
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0008
IDI_APPLICATION = 32512
IDC_ARROW = 32512

CB_ADDSTRING = 0x0143
CB_RESETCONTENT = 0x014B
CB_GETCURSEL = 0x0147
CB_GETLBTEXT = 0x0148
CB_SETCURSEL = 0x014E
BM_GETCHECK = 0x00F0
BM_SETCHECK = 0x00F1
SW_SHOW = 5


def MAKEINTRESOURCE(value):
    return ctypes.cast(ctypes.c_void_p(value), wintypes.LPCWSTR)

MF_STRING = 0x00000000
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100

VK_LSHIFT, VK_RSHIFT, VK_SHIFT = 0xA0, 0xA1, 0x10
VK_LCONTROL, VK_RCONTROL, VK_CONTROL = 0xA2, 0xA3, 0x11
VK_LMENU, VK_RMENU, VK_MENU = 0xA4, 0xA5, 0x12

NIM_ADD, NIM_DELETE = 0x00000000, 0x00000002
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x00000001, 0x00000002, 0x00000004

BST_CHECKED = 1
BN_CLICKED = 0
CBS_DROPDOWNLIST = 0x0003
ES_AUTOHSCROLL = 0x0080
WS_TABSTOP = 0x00010000
WS_BORDER = 0x00800000

HKEY_CURRENT_USER = HANDLE(0x80000001)
KEY_QUERY_VALUE = 0x0001
KEY_SET_VALUE = 0x0002
REG_SZ = 1

APPNAME = "FindCursor"
APPDIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APPNAME)
CONFIG_PATH = os.path.join(APPDIR, "config.json")
LOG_PATH = os.path.join(APPDIR, "error.log")
os.makedirs(APPDIR, exist_ok=True)

# 控制 ID
ID_SHOW, ID_SETTINGS, ID_PAUSE, ID_QUIT = 101, 102, 103, 104
IDC_TRIGGER, IDC_MODE, IDC_DURATION, IDC_SIZE, IDC_COLOR, IDC_AUTOSTART = 201, 202, 203, 204, 205, 206
IDC_SPEED, IDC_SPEED_HINT = 207, 208
IDC_SAVE, IDC_CLOSE, IDC_EXIT = 211, 212, 213
CBN_SELCHANGE = 1
ID_TIMER_OVERLAY, ID_TIMER_QUIT = 1, 99

COLOR_KEY = 0x030201  # RGB(1,2,3) 作为透明色
BI_RGB = 0
DIB_RGB_COLORS = 0
AC_SRC_OVER = 0
AC_SRC_ALPHA = 1
VK_LBUTTON, VK_RBUTTON, VK_MBUTTON = 0x01, 0x02, 0x04
DIM_ALPHA = 115          # 遮罩暗度（0-255）
MOVE_THRESHOLD = 4       # 鼠标移动多少像素后消失
# 动画速度：按"像素/秒"定义而非固定时长，这样不同分辨率/屏幕尺寸下
# 圆孔边缘的移动速度一致（大屏走的距离远、自动变慢，小屏自动变快）。
# 基准：标准档约 6800 px/s（直径方向），对应 2560x1440 上约 0.40 秒。
ANIM_SPEED_LEVELS = {"缓慢": 0.6, "标准": 1.0, "快速": 1.6, "极快": 2.4}
ANIM_SPEED_NAMES = list(ANIM_SPEED_LEVELS.keys())
ANIM_BASE_PX_PER_SEC = 6800.0
ANIM_MIN_SEC = 0.12      # 时长下限，避免小屏/极快档一闪而过
ANIM_MAX_SEC = 1.20      # 时长上限，避免大屏/缓慢档拖太久
TIMER_ANIM_MS = 16       # 动画帧间隔（约 60fps）
TIMER_IDLE_MS = 40       # 静止阶段检测间隔


def rgb(r, g, b):
    return (r & 0xFF) | ((g & 0xFF) << 8) | ((b & 0xFF) << 16)


ACCENTS = {
    # COLORREF 格式为 0x00BBGGRR
    "青色": 0xFFE500,
    "橙色": 0x0099FF,
    "绿色": 0x50C878,
    "白色": 0xFFFFFF,
    "粉色": 0x8A5BFF,
}
COLOR_NAMES = list(ACCENTS.keys())

TRIGGERS = {
    "左 Ctrl": {VK_LCONTROL},
    "右 Ctrl": {VK_RCONTROL},
    "任意 Ctrl": {VK_LCONTROL, VK_RCONTROL, VK_CONTROL},
    "Alt": {VK_LMENU, VK_RMENU, VK_MENU},
    "Shift": {VK_LSHIFT, VK_RSHIFT, VK_SHIFT},
}
TRIGGER_NAMES = list(TRIGGERS.keys())
MODES = {"轻点一次": "single", "连按两次": "double"}
MODE_NAMES = list(MODES.keys())

DEFAULT_CONFIG = {
    "trigger": "任意 Ctrl",
    "mode": "轻点一次",
    "duration": 6.0,
    "size": 220,
    "color": "白色",
    "anim_speed": "标准",
    "autostart": False,
    "version": 2,
}

# ---------------------------------------------------------------------------
# ctypes 结构体
# ---------------------------------------------------------------------------
class POINT(ctypes.Structure):
    _fields_ = [("x", LONG), ("y", LONG)]


class RECT(ctypes.Structure):
    _fields_ = [("left", LONG), ("top", LONG), ("right", LONG), ("bottom", LONG)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", HWND), ("message", UINT), ("wParam", WPARAM), ("lParam", LPARAM),
        ("time", DWORD), ("pt", POINT),
    ]


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [
        ("hdc", HDC), ("fErase", BOOL), ("rcPaint", RECT),
        ("fRestore", BOOL), ("fIncUpdate", BOOL), ("rgbReserved", ctypes.c_byte * 32),
    ]


WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, UINT, WPARAM, LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", UINT), ("style", UINT), ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
        ("hInstance", HINSTANCE), ("hIcon", HICON), ("hCursor", HCURSOR),
        ("hbrBackground", HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", HICON),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", DWORD), ("scanCode", DWORD), ("flags", DWORD),
        ("time", DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", DWORD), ("hWnd", HWND), ("uID", UINT), ("uFlags", UINT),
        ("uCallbackMessage", UINT), ("hIcon", HICON), ("szTip", wintypes.WCHAR * 128),
        ("dwState", DWORD), ("dwStateMask", DWORD), ("szInfo", wintypes.WCHAR * 256),
        ("uTimeoutOrVersion", UINT), ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", DWORD), ("guidItem", ctypes.c_ubyte * 16),
        ("hBalloonIcon", HICON),
    ]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", LONG), ("cy", LONG)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", DWORD), ("biWidth", LONG), ("biHeight", LONG),
        ("biPlanes", WORD), ("biBitCount", WORD), ("biCompression", DWORD),
        ("biSizeImage", DWORD), ("biXPelsPerMeter", LONG), ("biYPelsPerMeter", LONG),
        ("biClrUsed", DWORD), ("biClrImportant", DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", DWORD * 3)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


# ---------------------------------------------------------------------------
# Win32 API 声明
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)


def _decl(func, argtypes, restype):
    func.argtypes = argtypes
    func.restype = restype
    return func


_decl(user32.RegisterClassExW, [ctypes.POINTER(WNDCLASSEXW)], ATOM)
_decl(user32.CreateWindowExW, [DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, DWORD,
                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                               HWND, HMENU, HINSTANCE, LPVOID], HWND)
_decl(user32.DefWindowProcW, [HWND, UINT, WPARAM, LPARAM], LRESULT)
_decl(user32.LoadCursorW, [HINSTANCE, wintypes.LPCWSTR], HCURSOR)
_decl(user32.ShowWindow, [HWND, ctypes.c_int], BOOL)
_decl(user32.SetWindowPos, [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_int, UINT], BOOL)
_decl(user32.InvalidateRect, [HWND, ctypes.POINTER(RECT), BOOL], BOOL)
_decl(user32.SetTimer, [HWND, ctypes.c_uint, UINT, LPVOID], ctypes.c_uint)
_decl(user32.KillTimer, [HWND, ctypes.c_uint], BOOL)
_decl(user32.BeginPaint, [HWND, ctypes.POINTER(PAINTSTRUCT)], HDC)
_decl(user32.EndPaint, [HWND, ctypes.POINTER(PAINTSTRUCT)], BOOL)
_decl(user32.FillRect, [HDC, ctypes.POINTER(RECT), HBRUSH], ctypes.c_int)
_decl(gdi32.CreateSolidBrush, [DWORD], HBRUSH)
_decl(gdi32.CreatePen, [ctypes.c_int, ctypes.c_int, DWORD], HPEN)
_decl(gdi32.SelectObject, [HDC, HGDIOBJ], HGDIOBJ)
_decl(gdi32.DeleteObject, [HGDIOBJ], BOOL)
_decl(gdi32.Ellipse, [HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int], BOOL)
_decl(gdi32.MoveToEx, [HDC, ctypes.c_int, ctypes.c_int, LPVOID], BOOL)
_decl(gdi32.LineTo, [HDC, ctypes.c_int, ctypes.c_int], BOOL)
_decl(gdi32.GetStockObject, [ctypes.c_int], HGDIOBJ)
_decl(gdi32.SetBkMode, [HDC, ctypes.c_int], ctypes.c_int)
_decl(gdi32.SetTextColor, [HDC, DWORD], DWORD)
_decl(gdi32.CreateFontW, [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_int, DWORD, DWORD, DWORD, DWORD, DWORD,
                            DWORD, DWORD, ctypes.c_int, wintypes.LPCWSTR], HGDIOBJ)
_decl(user32.GetCursorPos, [ctypes.POINTER(POINT)], BOOL)
_decl(user32.GetClientRect, [HWND, ctypes.POINTER(RECT)], BOOL)
_decl(user32.SetWindowTextW, [HWND, wintypes.LPCWSTR], BOOL)
_decl(user32.SetLayeredWindowAttributes, [HWND, DWORD, ctypes.c_ubyte, DWORD], BOOL)
_decl(user32.SetWindowsHookExW, [ctypes.c_int, HOOKPROC, HINSTANCE, DWORD], HANDLE)
_decl(user32.UnhookWindowsHookEx, [HANDLE], BOOL)
_decl(user32.CallNextHookEx, [HANDLE, ctypes.c_int, WPARAM, LPARAM], LRESULT)
_decl(user32.GetMessageW, [ctypes.POINTER(MSG), HWND, UINT, UINT], BOOL)
_decl(user32.TranslateMessage, [ctypes.POINTER(MSG)], BOOL)
_decl(user32.DispatchMessageW, [ctypes.POINTER(MSG)], LRESULT)
_decl(user32.PostMessageW, [HWND, UINT, WPARAM, LPARAM], BOOL)
_decl(user32.PostThreadMessageW, [DWORD, UINT, WPARAM, LPARAM], BOOL)
_decl(kernel32.GetModuleHandleW, [wintypes.LPCWSTR], HINSTANCE)
_decl(kernel32.GetCurrentThreadId, [], DWORD)
_decl(user32.PostQuitMessage, [ctypes.c_int], None)
_decl(user32.CreatePopupMenu, [], HMENU)
_decl(user32.AppendMenuW, [HMENU, UINT, ctypes.c_uint, wintypes.LPCWSTR], BOOL)
_decl(user32.TrackPopupMenu, [HMENU, UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                              HWND, ctypes.POINTER(RECT)], ctypes.c_int)
_decl(user32.DestroyMenu, [HMENU], BOOL)
_decl(user32.SetForegroundWindow, [HWND], BOOL)
_decl(user32.GetWindowTextW, [HWND, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int)
_decl(user32.SendMessageW, [HWND, UINT, WPARAM, LPARAM], LRESULT)
_decl(user32.CreateIconFromResourceEx, [ctypes.POINTER(ctypes.c_byte), DWORD, BOOL,
                                        DWORD, UINT, UINT, UINT], HICON)
_decl(user32.DestroyIcon, [HICON], BOOL)
_decl(shell32.Shell_NotifyIconW, [DWORD, ctypes.POINTER(NOTIFYICONDATAW)], BOOL)
_decl(advapi32.RegOpenKeyExW, [HANDLE, wintypes.LPCWSTR, DWORD, DWORD,
                               ctypes.POINTER(HANDLE)], ctypes.c_long)
_decl(advapi32.RegSetValueExW, [HANDLE, wintypes.LPCWSTR, DWORD, DWORD, LPVOID, DWORD], ctypes.c_long)
_decl(advapi32.RegDeleteValueW, [HANDLE, wintypes.LPCWSTR], ctypes.c_long)
_decl(advapi32.RegCloseKey, [HANDLE], ctypes.c_long)
_decl(user32.GetAsyncKeyState, [ctypes.c_int], ctypes.c_short)
_decl(user32.GetSystemMetrics, [ctypes.c_int], ctypes.c_int)
_decl(user32.GetDC, [HWND], HDC)
_decl(user32.ReleaseDC, [HWND, HDC], ctypes.c_int)
_decl(user32.UpdateLayeredWindow, [HWND, HDC, ctypes.POINTER(POINT), ctypes.POINTER(SIZE),
                                   HDC, ctypes.POINTER(POINT), DWORD,
                                   ctypes.POINTER(BLENDFUNCTION), DWORD], BOOL)
_decl(gdi32.CreateCompatibleDC, [HDC], HDC)
_decl(gdi32.DeleteDC, [HDC], BOOL)
_decl(gdi32.CreateDIBSection, [HDC, ctypes.POINTER(BITMAPINFO), UINT,
                               ctypes.POINTER(LPVOID), HANDLE, DWORD], HANDLE)


# ---------------------------------------------------------------------------
# 全局状态
# ---------------------------------------------------------------------------
cfg = dict(DEFAULT_CONFIG)
hwnd_msg = None
hwnd_overlay = None
hwnd_settings = None
hinst = None
hicon = None
hmenu = None
nid = None
hhook = None
hook_tid = None
stop_event = threading.Event()
pressed = set()
trigger_vks = set()
enabled = True
allow_injected = os.environ.get("FIND_CURSOR_ALLOW_INJECTED") == "1"
last_trigger = 0.0
last_show = 0.0
overlay_start = 0.0
overlay_duration = 6.0
overlay_phase = "hidden"   # hidden / fade_in / hold / fade_out
anim_start = 0.0
overlay_alpha = 0
fadeout_from = 255
fadeout_from_diameter = 220
current_diameter = 220
anim_in_duration = 0.40
anim_out_duration = 0.32
spot_diameter = 220
spot_accent = ACCENTS["白色"]
anchor_x = 0
anchor_y = 0
screen_w = 0
screen_h = 0
mem_dc = None
dib_bitmap = None
dark_frame = None
work_ptr = None
prev_hole_box = None
controls = {}
next_label_id = 500
ui_font = None
wndproc_ref = None
hookproc_ref = None


def log_exc():
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S]\n"))
            f.write(traceback.format_exc())
            f.write("\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
def load_config():
    global cfg
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") != 2:
            # 旧版视觉参数迁移为新默认值，保留触发键等习惯设置
            for key in ("duration", "size", "color"):
                data[key] = DEFAULT_CONFIG[key]
            data["version"] = 2
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        cfg.update({k: data[k] for k in DEFAULT_CONFIG if k in data})
    except Exception:
        pass
    apply_config()


def save_config(new_cfg):
    global cfg
    cfg = dict(new_cfg)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    apply_config()
    set_autostart(bool(cfg["autostart"]))


def apply_config():
    global trigger_vks
    trigger_vks = set(TRIGGERS.get(cfg.get("trigger"), TRIGGERS["任意 Ctrl"]))


def exe_command():
    if getattr(sys, "frozen", False):
        return '"' + os.path.abspath(sys.executable) + '"'
    return '"' + os.path.abspath(sys.executable) + '" "' + os.path.abspath(__file__) + '"'


def set_autostart(on):
    hkey = HANDLE()
    try:
        path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        if advapi32.RegOpenKeyExW(HKEY_CURRENT_USER, path, 0,
                                  KEY_QUERY_VALUE | KEY_SET_VALUE, ctypes.byref(hkey)) != 0:
            return
        if on:
            data = exe_command().encode("utf-16-le")
            buf = ctypes.create_string_buffer(data)
            advapi32.RegSetValueExW(hkey, APPNAME, 0, REG_SZ,
                                    ctypes.cast(buf, LPVOID), len(data))
        else:
            advapi32.RegDeleteValueW(hkey, APPNAME)
    except Exception:
        log_exc()
    finally:
        if hkey:
            advapi32.RegCloseKey(hkey)


# ---------------------------------------------------------------------------
# 图标（内存生成，无需外部文件）
# ---------------------------------------------------------------------------
def build_icon_image(size=32):
    c = (size - 1) / 2.0
    px = bytearray(size * size * 4)  # BGRA, 完全透明
    accent = ACCENTS["青色"]
    r, g, b = accent & 0xFF, (accent >> 8) & 0xFF, (accent >> 16) & 0xFF
    for y in range(size):
        for x in range(size):
            dx, dy = x - c, y - c
            d = math.hypot(dx, dy)
            a = 0
            cr = cg = cb = 0
            if abs(d - 10) < 1.6 or (3 <= d <= 14 and (abs(dx) < 0.9 or abs(dy) < 0.9)):
                cr, cg, cb, a = r, g, b, 255
            if d <= 2.6:
                cr, cg, cb, a = 255, 255, 255, 255
            if a:
                row = size - 1 - y  # DIB 自下而上
                off = (row * size + x) * 4
                px[off:off + 4] = bytes((cb, cg, cr, a))
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    mask = bytes(size * size // 8)
    return header + bytes(px) + mask


def write_ico(path):
    img = build_icon_image(32)
    data = struct.pack("<HHH", 0, 1, 1)
    data += struct.pack("<BBBBHHII", 32, 32, 0, 0, 1, 32, len(img), 22)
    data += img
    with open(path, "wb") as f:
        f.write(data)


def load_tray_icon():
    global hicon
    img = build_icon_image(32)
    buf = (ctypes.c_byte * len(img)).from_buffer_copy(img)
    hicon = user32.CreateIconFromResourceEx(ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)),
                                            len(img), TRUE, VN, 32, 32, LR_DEFAULTCOLOR)
    if not hicon:
        hicon = ctypes.cast(user32.LoadCursorW(None, MAKEINTRESOURCE(IDI_APPLICATION)), HICON)


# ---------------------------------------------------------------------------
# 高亮窗口：PowerToys 风格暗化遮罩 + 圆形透孔
# ---------------------------------------------------------------------------
def ease_out_cubic(t):
    """缓出：起步快、结尾慢，用于遮罩淡入。"""
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t):
    """缓入：起步慢、结尾快，用于淡出。"""
    return t ** 3


def ease_out_back_soft(t):
    """带轻微回弹的缓出，让圆孔展开更有弹性。"""
    c1 = 1.15
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * u ** 3 + c1 * u ** 2


def ease_in_out_cubic(t):
    """慢-快-慢，用于圆孔从全屏收缩到光圈。"""
    if t < 0.5:
        return 4.0 * t ** 3
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def full_screen_diameter():
    """能完全盖住屏幕的圆孔直径（以鼠标点到最远屏幕角的距离为半径）。"""
    corners = ((0, 0), (screen_w, 0), (0, screen_h), (screen_w, screen_h))
    radius = max(math.hypot(anchor_x - x, anchor_y - y) for x, y in corners)
    return int(radius * 2) + 4


def anim_duration(travel_px, speed_name=None):
    """按圆孔要移动的距离换算动画时长，使视觉速度不受分辨率影响。

    travel_px：直径方向要变化的总像素数（如 2940-220）。
    speed_name：速度档位；None 时取当前配置。
    """
    name = speed_name if speed_name is not None else cfg.get("anim_speed", "标准")
    factor = ANIM_SPEED_LEVELS.get(name, 1.0)
    seconds = travel_px / (ANIM_BASE_PX_PER_SEC * factor)
    return max(ANIM_MIN_SEC, min(ANIM_MAX_SEC, seconds))


def estimate_anim_seconds(speed_name=None):
    """估算当前屏幕、当前光圈大小下的动画时长（设置窗口预览用）。"""
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    corners = ((0, 0), (w, 0), (0, h), (w, h))
    radius = max(math.hypot(w / 2 - x, h / 2 - y) for x, y in corners)
    size = int(max(80, min(600, float(cfg.get("size", 220)))))
    return anim_duration(radius * 2 + 4 - size, speed_name)


def prepare_surface():
    """创建全屏 32bpp DIB，作为分层窗口的绘制表面。"""
    global screen_w, screen_h, mem_dc, dib_bitmap, dark_frame, work_ptr
    if work_ptr and dark_frame:
        return True
    screen_w = user32.GetSystemMetrics(0)
    screen_h = user32.GetSystemMetrics(1)
    sd = user32.GetDC(None)
    mem_dc = gdi32.CreateCompatibleDC(sd)
    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = screen_w
    bi.bmiHeader.biHeight = -screen_h  # 自顶向下，坐标更好算
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = BI_RGB
    bits = LPVOID()
    dib_bitmap = gdi32.CreateDIBSection(sd, ctypes.byref(bi), DIB_RGB_COLORS,
                                        ctypes.byref(bits), None, 0)
    user32.ReleaseDC(None, sd)
    if not dib_bitmap or not bits:
        return False
    gdi32.SelectObject(mem_dc, dib_bitmap)
    work_ptr = bits
    # BGRA：黑色 + 半透明 alpha
    dark_frame = (bytes((0, 0, 0, DIM_ALPHA))) * (screen_w * screen_h)
    return True


def release_surface():
    """释放全屏绘图表面（DIB/DC/底帧），使动画结束后的内存回落到常驻水平。"""
    global mem_dc, dib_bitmap, dark_frame, work_ptr, prev_hole_box
    if dib_bitmap:
        gdi32.DeleteObject(dib_bitmap)
        dib_bitmap = None
    if mem_dc:
        gdi32.DeleteDC(mem_dc)
        mem_dc = None
    work_ptr = None
    dark_frame = None
    prev_hole_box = None


def render_spotlight(cx, cy, diameter, accent):
    """在暗色背景上挖圆孔，边缘用 1px alpha 过渡抗锯齿；只重绘上一帧附近。"""
    global prev_hole_box
    if not work_ptr or not dark_frame:
        return
    base = ctypes.cast(work_ptr, ctypes.c_void_p).value
    r = max(0.0, diameter / 2.0)  # 浮点半径，边缘抗锯齿需要

    # 先把上一帧圆孔区域还原成暗色
    if prev_hole_box:
        x1, y1, x2, y2 = prev_hole_box
        width = x2 - x1 + 1
        dark_row = bytes((0, 0, 0, DIM_ALPHA)) * width
        for y in range(y1, y2 + 1):
            addr = base + (y * screen_w + x1) * 4
            ctypes.memmove(ctypes.c_void_p(addr), dark_row, width * 4)

    zeros = bytes((0, 0, 0, 0)) * (screen_w + 8)
    r_in = r - 0.5   # 到此距离以内完全透明
    r_out = r + 0.5  # 到此距离以外完全暗色，之间是抗锯齿过渡
    y_lo = max(0, int(cy - r_out) - 1)
    y_hi = min(screen_h - 1, int(cy + r_out) + 1)

    for y in range(y_lo, y_hi + 1):
        dy = y - cy
        ady = abs(dy)
        if ady >= r_out:
            continue
        # 圆内整段快速挖空
        inner = math.sqrt(max(0.0, r_in * r_in - dy * dy)) if ady < r_in else 0.0
        il = max(0, int(math.ceil(cx - inner)))
        ir = min(screen_w - 1, int(math.floor(cx + inner)))
        if il <= ir:
            addr = base + (y * screen_w + il) * 4
            ctypes.memmove(ctypes.c_void_p(addr), zeros, (ir - il + 1) * 4)
        # 边缘过渡带：只处理圆内整段两侧的几个像素，按到圆心的距离插值 alpha
        outer = math.sqrt(max(0.0, r_out * r_out - dy * dy))
        edge_l = max(0, int(math.ceil(cx - outer)))
        edge_r = min(screen_w - 1, int(math.floor(cx + outer)))
        for x in range(edge_l, min(edge_r, il - 1) + 1):
            cov = r_out - math.hypot(x - cx, dy)
            if cov > 0.0:
                ctypes.c_ubyte.from_address(base + (y * screen_w + x) * 4 + 3).value = \
                    int(DIM_ALPHA * (1.0 - min(1.0, cov)))
        for x in range(max(edge_l, ir + 1), edge_r + 1):
            cov = r_out - math.hypot(x - cx, dy)
            if cov > 0.0:
                ctypes.c_ubyte.from_address(base + (y * screen_w + x) * 4 + 3).value = \
                    int(DIM_ALPHA * (1.0 - min(1.0, cov)))

    pad = min(int(r_out), max(screen_w, screen_h)) + 2
    prev_hole_box = (max(0, cx - pad), max(0, cy - pad),
                     min(screen_w - 1, cx + pad), min(screen_h - 1, cy + pad))


def push_layer(alpha=255):
    """把当前 DIB 推到分层窗口；alpha 控制整体淡入/淡出。"""
    global overlay_alpha
    if not hwnd_overlay or not mem_dc:
        return
    overlay_alpha = max(0, min(255, int(alpha)))
    sd = user32.GetDC(None)
    sz = SIZE(screen_w, screen_h)
    src = POINT(0, 0)
    blend = BLENDFUNCTION(AC_SRC_OVER, 0, overlay_alpha, AC_SRC_ALPHA)
    user32.UpdateLayeredWindow(hwnd_overlay, sd, None, ctypes.byref(sz),
                               mem_dc, ctypes.byref(src), 0,
                               ctypes.byref(blend), ULW_ALPHA)
    user32.ReleaseDC(None, sd)


def hide_overlay():
    global overlay_phase
    overlay_phase = "hidden"
    if hwnd_overlay:
        user32.KillTimer(hwnd_overlay, ID_TIMER_OVERLAY)
        user32.ShowWindow(hwnd_overlay, SW_HIDE)
    # 动画结束即释放绘图表面，下次触发由 prepare_surface 重建
    release_surface()


def start_fadeout(now):
    """从当前圆孔直径向外扩大到全屏，避免中途打断时跳变。"""
    global overlay_phase, fadeout_from_diameter, anim_start, anim_out_duration
    overlay_phase = "fade_out"
    # 从这一刻实际的圆孔大小接着往外扩；遮罩保持不透明，靠圆孔扩大让暗色退去
    fadeout_from_diameter = current_diameter
    # 按剩余要走的像素距离换算时长，屏幕越大/档位越慢持续时间越长
    travel = max(1.0, full_screen_diameter() - current_diameter)
    anim_out_duration = anim_duration(travel)
    anim_start = now
    user32.KillTimer(hwnd_overlay, ID_TIMER_OVERLAY)
    user32.SetTimer(hwnd_overlay, ID_TIMER_OVERLAY, TIMER_ANIM_MS, None)


def show_overlay():
    global overlay_start, overlay_duration, anchor_x, anchor_y
    global overlay_phase, anim_start, spot_diameter, spot_accent, prev_hole_box
    global current_diameter, anim_in_duration
    if not hwnd_overlay or not prepare_surface():
        return
    pos = POINT()
    user32.GetCursorPos(ctypes.byref(pos))
    anchor_x, anchor_y = pos.x, pos.y
    overlay_start = time.monotonic()
    overlay_duration = max(0.5, min(30.0, float(cfg.get("duration", 6.0))))
    spot_diameter = int(max(80, min(600, float(cfg.get("size", 220)))))
    spot_accent = ACCENTS.get(cfg.get("color"), ACCENTS["白色"])
    overlay_phase = "fade_in"
    anim_start = overlay_start
    # 按屏幕尺寸与速度档位换算出现动画时长
    travel = max(1.0, full_screen_diameter() - spot_diameter)
    anim_in_duration = anim_duration(travel)
    # 起始帧：圆孔半径覆盖整个屏幕（画面看起来完全正常），随后收缩到光圈
    ctypes.memmove(work_ptr, dark_frame, len(dark_frame))
    prev_hole_box = None
    current_diameter = full_screen_diameter()
    render_spotlight(anchor_x, anchor_y, int(current_diameter), spot_accent)
    push_layer(255)
    user32.ShowWindow(hwnd_overlay, SW_SHOWNOACTIVATE)
    user32.SetWindowPos(hwnd_overlay, HWND_TOPMOST, 0, 0, screen_w, screen_h,
                        SWP_NOACTIVATE | SWP_SHOWWINDOW)
    user32.SetTimer(hwnd_overlay, ID_TIMER_OVERLAY, TIMER_ANIM_MS, None)


def cursor_moved():
    pos = POINT()
    user32.GetCursorPos(ctypes.byref(pos))
    return (abs(pos.x - anchor_x) > MOVE_THRESHOLD or
            abs(pos.y - anchor_y) > MOVE_THRESHOLD)


def mouse_clicked():
    return any(user32.GetAsyncKeyState(vk) & 0x8000
               for vk in (VK_LBUTTON, VK_RBUTTON, VK_MBUTTON))


def overlay_proc(hwnd, msg, wparam, lparam):
    global overlay_phase, anim_start, current_diameter
    if msg == WM_TIMER:
        if wparam == ID_TIMER_OVERLAY:
            now = time.monotonic()

            if overlay_phase == "fade_in":
                t = min(1.0, (now - anim_start) / anim_in_duration)
                # 动画期间也响应移动/点击，避免"按完就动"时卡住半秒
                if cursor_moved() or mouse_clicked():
                    start_fadeout(now)
                    return 0
                # 圆孔从"覆盖全屏"收缩到目标光圈，遮罩保持不透明
                diameter = int(full_screen_diameter() +
                               (spot_diameter - full_screen_diameter()) *
                               ease_in_out_cubic(t))
                current_diameter = diameter
                render_spotlight(anchor_x, anchor_y, diameter, spot_accent)
                push_layer(255)
                if t >= 1.0:
                    overlay_phase = "hold"
                    user32.KillTimer(hwnd, ID_TIMER_OVERLAY)
                    user32.SetTimer(hwnd, ID_TIMER_OVERLAY, TIMER_IDLE_MS, None)
                return 0

            if overlay_phase == "fade_out":
                t = min(1.0, (now - anim_start) / anim_out_duration)
                # 圆孔从当前直径向外扩大到覆盖全屏，暗色从中心向四周退去
                diameter = int(fadeout_from_diameter +
                               (full_screen_diameter() - fadeout_from_diameter) *
                               ease_in_out_cubic(t))
                current_diameter = diameter
                render_spotlight(anchor_x, anchor_y, diameter, spot_accent)
                push_layer(255)
                if t >= 1.0:
                    hide_overlay()
                return 0

            if overlay_phase == "hold":
                if (cursor_moved() or mouse_clicked() or
                        now - overlay_start >= overlay_duration):
                    start_fadeout(now)
                return 0
        return 0
    if msg == WM_PAINT:
        return 0
    if msg == WM_DESTROY:
        user32.KillTimer(hwnd, ID_TIMER_OVERLAY)
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


# ---------------------------------------------------------------------------
# 键盘钩子
# ---------------------------------------------------------------------------
def hook_proc(ncode, wparam, lparam):
    try:
        if ncode >= 0 and enabled and not stop_event.is_set():
            kbd = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            vk = kbd.vkCode
            injected = bool(kbd.flags & 0x00000001)
            if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                if vk not in pressed:
                    pressed.add(vk)
                    if (not injected or allow_injected) and vk in trigger_vks and len(pressed) == 1:
                        on_trigger()
            elif wparam in (WM_KEYUP, WM_SYSKEYUP):
                pressed.discard(vk)
    except Exception:
        log_exc()
    return user32.CallNextHookEx(hhook, ncode, wparam, lparam)


def on_trigger():
    global last_trigger, last_show
    now = time.monotonic()
    if cfg.get("mode") == "连按两次":
        if now - last_trigger <= 0.45:
            last_trigger = 0.0
            if now - last_show >= 0.15:
                last_show = now
                user32.PostMessageW(hwnd_msg, WM_APP_SHOW, 0, 0)
        else:
            last_trigger = now
    else:
        if now - last_show >= 0.25:
            last_show = now
            user32.PostMessageW(hwnd_msg, WM_APP_SHOW, 0, 0)


def hook_thread():
    global hhook, hook_tid
    hook_tid = kernel32.GetCurrentThreadId()
    hhook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, hookproc_ref, hinst, 0)
    if not hhook:
        log_exc()
    msg = MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    if hhook:
        user32.UnhookWindowsHookEx(hhook)
        hhook = None


# ---------------------------------------------------------------------------
# 托盘与设置窗口
# ---------------------------------------------------------------------------
def get_combo_text(control_id):
    hwnd = controls.get(control_id)
    if not hwnd:
        return ""
    idx = user32.SendMessageW(hwnd, CB_GETCURSEL, 0, 0)
    if idx < 0:
        return ""
    buf = ctypes.create_unicode_buffer(128)
    user32.SendMessageW(hwnd, CB_GETLBTEXT, idx,
                        ctypes.cast(buf, ctypes.c_void_p).value)
    return buf.value


def get_edit_text(control_id):
    hwnd = controls.get(control_id)
    buf = ctypes.create_unicode_buffer(64)
    if hwnd:
        user32.GetWindowTextW(hwnd, buf, 64)
    return buf.value.strip()


def read_settings():
    def to_float(text, default, lo, hi):
        try:
            return max(lo, min(hi, float(text)))
        except Exception:
            return default

    return {
        "trigger": get_combo_text(IDC_TRIGGER) or DEFAULT_CONFIG["trigger"],
        "mode": get_combo_text(IDC_MODE) or DEFAULT_CONFIG["mode"],
        "duration": to_float(get_edit_text(IDC_DURATION), 6.0, 0.5, 30.0),
        "size": int(to_float(get_edit_text(IDC_SIZE), 220, 80, 600)),
        "color": get_combo_text(IDC_COLOR) or DEFAULT_CONFIG["color"],
        "anim_speed": get_combo_text(IDC_SPEED) or DEFAULT_CONFIG["anim_speed"],
        "autostart": user32.SendMessageW(controls.get(IDC_AUTOSTART, HANDLE()), BM_GETCHECK, 0, 0) == BST_CHECKED,
    }


def handle_menu(cmd):
    if cmd == ID_SHOW:
        user32.PostMessageW(hwnd_msg, WM_APP_SHOW, 0, 0)
    elif cmd == ID_SETTINGS:
        show_settings()
    elif cmd == ID_PAUSE:
        global enabled
        enabled = not enabled
        notify("已暂停" if not enabled else "已启用")
    elif cmd == ID_QUIT:
        user32.PostMessageW(hwnd_msg, WM_APP_QUIT, 0, 0)


def notify(text):
    if not nid:
        return
    nid.uFlags = 0x00000010  # NIF_INFO
    nid.szInfo = text
    nid.szInfoTitle = APPNAME
    nid.dwInfoFlags = 0
    shell32.Shell_NotifyIconW(0x00000001, ctypes.byref(nid))  # NIM_MODIFY


def msg_proc(hwnd, msg, wparam, lparam):
    if msg == WM_APP_SHOW:
        show_overlay()
        return 0
    if msg == WM_APP_QUIT:
        cleanup()
        user32.PostQuitMessage(0)
        return 0
    if msg == WM_TRAY:
        mouse = lparam & 0xFFFFFFFF
        if mouse == WM_RBUTTONUP:
            pos = POINT()
            user32.GetCursorPos(ctypes.byref(pos))
            user32.SetForegroundWindow(hwnd)
            cmd = user32.TrackPopupMenu(hmenu, TPM_RIGHTBUTTON | TPM_RETURNCMD,
                                        pos.x, pos.y, 0, hwnd, None)
            user32.PostMessageW(hwnd, WM_NULL, 0, 0)
            if cmd:
                handle_menu(cmd)
        elif mouse == WM_LBUTTONUP:
            user32.PostMessageW(hwnd, WM_APP_SHOW, 0, 0)
        return 0
    if msg == WM_TIMER and wparam == ID_TIMER_QUIT:
        user32.PostMessageW(hwnd, WM_APP_QUIT, 0, 0)
        return 0
    if msg == WM_DESTROY:
        cleanup()
        user32.PostQuitMessage(0)
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def settings_proc(hwnd, msg, wparam, lparam):
    if msg == 0x0138:  # WM_CTLCOLORSTATIC
        gdi32.SetBkMode(wparam, 1)      # TRANSPARENT
        gdi32.SetTextColor(wparam, 0x202020)  # 深灰文字
        return gdi32.GetStockObject(5)   # HOLLOW_BRUSH
    if msg == 0x0127 and lparam == controls.get(IDC_AUTOSTART):  # WM_CTLCOLORBTN
        gdi32.SetBkMode(wparam, 1)
        return gdi32.GetStockObject(5)
    if msg == WM_COMMAND:
        cid = wparam & 0xFFFF
        code = (wparam >> 16) & 0xFFFF
        if cid == IDC_SPEED and code == CBN_SELCHANGE:
            refresh_speed_hint()
            return 0
        if cid == IDC_SIZE and code == 0x100:  # EN_CHANGE，光圈大小影响时长
            refresh_speed_hint()
            return 0
        if cid == IDC_SAVE:
            try:
                save_config(read_settings())
                sync_controls()
                notify("设置已保存")
            except Exception:
                log_exc()
            user32.ShowWindow(hwnd, SW_HIDE)
            return 0
        if cid == IDC_CLOSE:
            user32.ShowWindow(hwnd, SW_HIDE)
            return 0
        if cid == IDC_EXIT:
            user32.PostMessageW(hwnd_msg, WM_APP_QUIT, 0, 0)
            return 0
        return 0
    if msg == WM_CLOSE:
        user32.ShowWindow(hwnd, SW_HIDE)
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def wnd_proc(hwnd, msg, wparam, lparam):
    try:
        if hwnd == hwnd_overlay:
            return overlay_proc(hwnd, msg, wparam, lparam)
        if hwnd == hwnd_settings:
            return settings_proc(hwnd, msg, wparam, lparam)
        return msg_proc(hwnd, msg, wparam, lparam)
    except Exception:
        log_exc()
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def create_ui_font():
    """创建支持中文的界面字体，避免默认英文字体导致中文乱码。"""
    global ui_font
    if ui_font:
        return ui_font
    for face in ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"):
        font = gdi32.CreateFontW(-14, 0, 0, 0, 400, 0, 0, 0,
                                 1, 0, 0, 5, 0, face)  # 9pt, ClearType
        if font:
            ui_font = font
            return font
    ui_font = gdi32.GetStockObject(17)
    return ui_font


def add_control(parent, cls, text, x, y, w, h, style, cid):
    hwnd = user32.CreateWindowExW(0, cls, text,
                                  WS_CHILD | WS_VISIBLE | style,
                                  x, y, w, h, parent, HANDLE(cid), hinst, None)
    controls[cid] = hwnd
    font = create_ui_font()
    if font:
        user32.SendMessageW(hwnd, 0x0030, font, TRUE)  # WM_SETFONT
    return hwnd


def add_combo(parent, cid, items, x, y, w):
    hwnd = add_control(parent, "ComboBox", None, x, y, w, 22,
                       CBS_DROPDOWNLIST | WS_TABSTOP, cid)
    for item in items:
        buf = ctypes.c_wchar_p(item)  # 保持引用直到消息返回
        user32.SendMessageW(hwnd, CB_ADDSTRING, 0,
                            ctypes.cast(buf, ctypes.c_void_p).value)
    return hwnd


def add_label(parent, text, x, y, w):
    global next_label_id
    cid = next_label_id
    next_label_id += 1
    return add_control(parent, "Static", text, x, y, w, 20, 0, cid)


def refresh_speed_hint():
    """按当前档位与屏幕分辨率刷新"约 X 秒"预览文字。"""
    hwnd = controls.get(IDC_SPEED_HINT)
    if not hwnd:
        return
    name = get_combo_text(IDC_SPEED) or cfg.get("anim_speed", "标准")
    secs = estimate_anim_seconds(name)
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    text = f"{w}×{h} 下约 {secs:.2f} 秒"
    user32.SetWindowTextW(hwnd, text)


def sync_controls():
    def set_combo(cid, items, value):
        hwnd = controls.get(cid)
        if not hwnd:
            return
        user32.SendMessageW(hwnd, CB_RESETCONTENT, 0, 0)
        for item in items:
            buf = ctypes.c_wchar_p(item)  # 保持引用直到消息返回
            user32.SendMessageW(hwnd, CB_ADDSTRING, 0,
                                ctypes.cast(buf, ctypes.c_void_p).value)
        try:
            idx = items.index(value)
        except ValueError:
            idx = 0
        user32.SendMessageW(hwnd, CB_SETCURSEL, idx, 0)
    set_combo(IDC_TRIGGER, TRIGGER_NAMES, cfg["trigger"])
    set_combo(IDC_MODE, MODE_NAMES, cfg["mode"])
    set_combo(IDC_COLOR, COLOR_NAMES, cfg["color"])
    set_combo(IDC_SPEED, ANIM_SPEED_NAMES, cfg.get("anim_speed", "标准"))
    refresh_speed_hint()
    for cid, text in ((IDC_DURATION, str(cfg["duration"])), (IDC_SIZE, str(cfg["size"]))):
        hwnd = controls.get(cid)
        if hwnd:
            user32.SetWindowTextW(hwnd, text)
    user32.SendMessageW(controls[IDC_AUTOSTART], BM_SETCHECK,
                        BST_CHECKED if cfg["autostart"] else 0, 0)


def create_settings_window():
    global hwnd_settings
    hwnd_settings = user32.CreateWindowExW(0, "FindCursorWindow", "找鼠标 - 设置",
                                           WS_OVERLAPPEDWINDOW,
                                           200, 150, 440, 428, None, None, hinst, None)
    font = create_ui_font()
    if font:
        user32.SendMessageW(hwnd_settings, 0x0030, font, TRUE)

    add_label(hwnd_settings, "触发键：", 24, 28, 100)
    add_combo(hwnd_settings, IDC_TRIGGER, TRIGGER_NAMES, 140, 25, 240)
    add_label(hwnd_settings, "触发方式：", 24, 68, 100)
    add_combo(hwnd_settings, IDC_MODE, MODE_NAMES, 140, 65, 240)
    add_label(hwnd_settings, "最长显示：", 24, 108, 110)
    add_control(hwnd_settings, "Edit", "", 300, 105, 70, 24,
                WS_BORDER | ES_AUTOHSCROLL, IDC_DURATION)
    add_label(hwnd_settings, "秒", 378, 108, 36)
    add_label(hwnd_settings, "光圈直径：", 24, 148, 110)
    add_control(hwnd_settings, "Edit", "", 300, 145, 70, 24,
                WS_BORDER | ES_AUTOHSCROLL, IDC_SIZE)
    add_label(hwnd_settings, "像素", 378, 148, 40)
    add_label(hwnd_settings, "高亮颜色：", 24, 188, 100)
    add_combo(hwnd_settings, IDC_COLOR, COLOR_NAMES, 140, 185, 240)
    add_label(hwnd_settings, "动画速度：", 24, 228, 100)
    add_combo(hwnd_settings, IDC_SPEED, ANIM_SPEED_NAMES, 140, 225, 130)
    add_control(hwnd_settings, "Static", "", 280, 228, 150, 20, 0, IDC_SPEED_HINT)
    add_control(hwnd_settings, "Button", "开机自动启动", 24, 268, 130, 26,
                0x0003, IDC_AUTOSTART)  # BS_AUTOCHECKBOX
    add_label(hwnd_settings, "提示：动画速度按屏幕尺寸自动换算，大屏更慢小屏更快", 24, 306, 395)
    add_control(hwnd_settings, "Button", "保存设置", 24, 342, 116, 34, WS_TABSTOP, IDC_SAVE)
    add_control(hwnd_settings, "Button", "关闭窗口", 156, 342, 116, 34, WS_TABSTOP, IDC_CLOSE)
    add_control(hwnd_settings, "Button", "退出程序", 288, 342, 116, 34, WS_TABSTOP, IDC_EXIT)
    sync_controls()


def show_settings():
    rect = RECT()
    user32.GetWindowRect(hwnd_settings, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    x = max(0, (user32.GetSystemMetrics(0) - w) // 2)
    y = max(0, (user32.GetSystemMetrics(1) - h) // 2)
    user32.SetWindowPos(hwnd_settings, None, x, y, w, h, SWP_NOZORDER)
    user32.ShowWindow(hwnd_settings, SW_SHOW)
    user32.SetForegroundWindow(hwnd_settings)


def create_tray():
    global nid, hmenu
    load_tray_icon()
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
    nid.hWnd = hwnd_msg
    nid.uID = 1
    nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
    nid.uCallbackMessage = WM_TRAY
    nid.hIcon = hicon
    nid.szTip = "按 Ctrl 找鼠标（右键菜单）"
    shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
    hmenu = user32.CreatePopupMenu()
    user32.AppendMenuW(hmenu, MF_STRING, ID_SHOW, "立即显示光标")
    user32.AppendMenuW(hmenu, MF_STRING, ID_SETTINGS, "设置...")
    user32.AppendMenuW(hmenu, MF_STRING, ID_PAUSE, "暂停 / 继续")
    user32.AppendMenuW(hmenu, MF_STRING, ID_QUIT, "退出")


def cleanup():
    global hhook
    try:
        if nid:
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
    except Exception:
        pass
    release_surface()
    if hmenu:
        user32.DestroyMenu(hmenu)
    if hicon:
        user32.DestroyIcon(hicon)
    if hhook:
        user32.UnhookWindowsHookEx(hhook)
        hhook = None
    stop_event.set()
    if hook_tid:
        try:
            user32.PostThreadMessageW(hook_tid, WM_QUIT, 0, 0)
        except Exception:
            pass


def register_class():
    global wndproc_ref
    wndproc_ref = WNDPROC(wnd_proc)
    wc = WNDCLASSEXW()
    wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
    wc.style = CS_HREDRAW | CS_VREDRAW
    wc.lpfnWndProc = wndproc_ref
    wc.hInstance = hinst
    wc.hCursor = user32.LoadCursorW(None, MAKEINTRESOURCE(IDC_ARROW))
    wc.lpszClassName = "FindCursorWindow"
    atom = user32.RegisterClassExW(ctypes.byref(wc))
    if not atom and ctypes.get_last_error() != 1410:  # ERROR_CLASS_ALREADY_EXISTS
        raise ctypes.WinError(ctypes.get_last_error())


def main():
    global hinst, hwnd_msg, hwnd_overlay, hookproc_ref
    hinst = kernel32.GetModuleHandleW(None)
    register_class()
    hwnd_msg = user32.CreateWindowExW(0, "FindCursorWindow", APPNAME,
                                      WS_OVERLAPPEDWINDOW, 0, 0, 0, 0,
                                      None, None, hinst, None)
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    hwnd_overlay = user32.CreateWindowExW(
        WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE,
        "FindCursorWindow", "", WS_POPUP,
        0, 0, sw, sh, None, None, hinst, None)

    load_config()
    create_settings_window()
    create_tray()

    hookproc_ref = HOOKPROC(hook_proc)
    threading.Thread(target=hook_thread, daemon=True).start()

    selftest = "--selftest" in sys.argv
    if selftest:
        print("selftest: tray/hook/window created", flush=True)
        show_overlay()
        user32.SetTimer(hwnd_msg, ID_TIMER_QUIT, 1500, None)
    if "--settings" in sys.argv:
        show_settings()

    msg = MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    if selftest:
        print("selftest: finished cleanly", flush=True)


if __name__ == "__main__":
    if "--make-ico" in sys.argv:
        write_ico(os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico"))
        print("app.ico created")
    else:
        try:
            main()
        except Exception:
            log_exc()
            raise
