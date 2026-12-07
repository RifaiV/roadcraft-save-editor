"""Detect a running RoadCraft process before writing save files.

The game rewrites CompleteSave and the per-map files when it saves or exits, so edits
made while it runs can be silently overwritten. Windows only: the process list is read
with the Toolhelp32 API through ctypes (no subprocess). On other platforms, or if the
API call fails for any reason, ``is_game_running`` returns False.
"""
import sys

# Process image names of the game (compared case-insensitively).
GAME_PROCESS_NAMES = ('Roadcraft.exe', 'Roadcraft - Retail.exe')


def is_game_running(names=GAME_PROCESS_NAMES):
    """Return True if a process with one of ``names`` is running (Windows only)."""
    if sys.platform != 'win32':
        return False
    try:
        wanted = {n.lower() for n in names}
        return any(exe.lower() in wanted for exe in _process_image_names())
    except Exception:
        return False


def _process_image_names():
    """Return the image name (e.g. 'explorer.exe') of every running process."""
    import ctypes
    from ctypes import wintypes

    TH32CS_SNAPPROCESS = 0x00000002
    INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
    MAX_PATH = 260

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ('dwSize', wintypes.DWORD),
            ('cntUsage', wintypes.DWORD),
            ('th32ProcessID', wintypes.DWORD),
            ('th32DefaultHeapID', ctypes.c_size_t),
            ('th32ModuleID', wintypes.DWORD),
            ('cntThreads', wintypes.DWORD),
            ('th32ParentProcessID', wintypes.DWORD),
            ('pcPriClassBase', wintypes.LONG),
            ('dwFlags', wintypes.DWORD),
            ('szExeFile', wintypes.WCHAR * MAX_PATH),
        ]

    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    create_snapshot = kernel32.CreateToolhelp32Snapshot
    create_snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    create_snapshot.restype = wintypes.HANDLE
    first = kernel32.Process32FirstW
    first.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    first.restype = wintypes.BOOL
    nxt = kernel32.Process32NextW
    nxt.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    nxt.restype = wintypes.BOOL
    close = kernel32.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL

    snapshot = create_snapshot(TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    names = []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = first(snapshot, ctypes.byref(entry))
        while ok:
            names.append(entry.szExeFile)
            ok = nxt(snapshot, ctypes.byref(entry))
    finally:
        close(snapshot)
    return names
