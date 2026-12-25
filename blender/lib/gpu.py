"""Cycles on the RTX 4090 through OptiX, and nothing else.

The machine also has an AMD integrated adapter and a 12-core CPU; saved preferences are not trusted.
Any script that calls enable_optix() and then renders or bakes must be started with the GPU lock:

    node tools/blender.mjs --gpu <script.py>
"""
import os

import bpy

DEVICE_NAME = os.environ.get("SJSU_GPU_NAME") or "NVIDIA GeForce RTX 4090"   # tools/atlas sets it on the second machine


def enable_optix(scene=None, name=DEVICE_NAME, require_lock=True):
    """Select Cycles + OptiX, enable only the device called `name`, and print what will render.

    Raises if the device is missing, so a job can never fall back silently to the CPU or the AMD adapter.
    """
    scene = scene or bpy.context.scene
    if require_lock and not under_gpu_lock():
        raise RuntimeError("GPU work must hold the lock: start with `node tools/blender.mjs --gpu <script>`")
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    if hasattr(prefs, "refresh_devices"):
        prefs.refresh_devices()
    else:
        prefs.get_devices()
    chosen = []
    for d in prefs.devices:
        d.use = (d.type == "OPTIX" and d.name == name)
        if d.use:
            chosen.append(d)
    if len(chosen) != 1:
        seen = [(d.name, d.type) for d in prefs.devices]
        raise RuntimeError('OptiX device "%s" not found (or not unique). Devices: %s' % (name, seen))
    scene.cycles.device = "GPU"
    enabled = [(d.name, d.type) for d in prefs.devices if d.use]
    print("[gpu] Cycles compute_device_type=%s scene.device=%s enabled=%s" % (prefs.compute_device_type, scene.cycles.device, enabled))
    assert enabled == [(name, "OPTIX")], enabled
    return chosen[0]


def under_gpu_lock():
    """True when this process was started below tools/lock-run.mjs gpu (it owns %TEMP%/sjsu-campus-gpu.lock)."""
    if os.environ.get("SJSU_GPU_LOCKED") == "1":  # set by lock-run.mjs; several jobs may hold a slot
        return True
    import json
    import tempfile
    info = os.path.join(tempfile.gettempdir(), "sjsu-campus-gpu.lock", "owner.json")
    try:
        with open(info, encoding="utf-8") as f:
            owner = json.load(f)
    except (OSError, ValueError):
        return False
    pid = int(owner.get("pid", 0))
    return pid in _ancestors()


def _ancestors():
    """PIDs of this process's parents (Windows and POSIX), without third-party modules."""
    out = set()
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PROCESSENTRY32(ctypes.Structure):
                _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)), ("th32ModuleID", wintypes.DWORD),
                            ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                            ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_char * 260)]

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
            k32.Process32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
            k32.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32)]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            snap = k32.CreateToolhelp32Snapshot(0x2, 0)
            parents = {}
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            ok = k32.Process32First(snap, ctypes.byref(entry))
            while ok:
                parents[entry.th32ProcessID] = entry.th32ParentProcessID
                ok = k32.Process32Next(snap, ctypes.byref(entry))
            k32.CloseHandle(snap)
        else:
            import subprocess
            parents = {}
            for line in subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines():
                a = line.split()
                if len(a) == 2:
                    parents[int(a[0])] = int(a[1])
        pid = os.getpid()
        for _ in range(24):
            pid = parents.get(pid)
            if not pid or pid in out:
                break
            out.add(pid)
    except Exception as e:  # never block a job on the lookup itself
        print("[gpu] could not read the process tree:", e)
    return out
