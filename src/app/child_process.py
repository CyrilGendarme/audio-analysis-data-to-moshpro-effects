"""Child processes that die with their parent.

Windows doesn't end child processes when their parent exits or is killed, so an
ffmpeg left behind keeps its network port (SRT/UDP) busy and the next start fails
with "address already in use". Children are therefore put in a Job Object that is
closed, killing them, when this process ends for any reason. On Linux the child
asks the kernel for SIGTERM when its parent dies (PR_SET_PDEATHSIG).

    proc = subprocess.Popen(cmd, **child_popen_kwargs())
    bind_to_this_process(proc)
"""

import logging
import signal
import subprocess
import sys

logger = logging.getLogger(__name__)

_job = None  # Windows Job Object handle, kept open for the life of this process


def _linux_pdeathsig():
    try:
        import ctypes

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except Exception:
        pass


def child_popen_kwargs() -> dict:
    """Extra Popen arguments (Linux: SIGTERM the child when this process dies)."""
    if sys.platform.startswith("linux"):
        return {"preexec_fn": _linux_pdeathsig}
    return {}


def _windows_job():
    global _job
    if _job is not None:
        return _job
    import ctypes
    from ctypes import wintypes

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class BASIC_LIMIT(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD),
        ]

    class EXTENDED_LIMIT(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BASIC_LIMIT), ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise OSError(ctypes.get_last_error(), "CreateJobObject failed")
    info = EXTENDED_LIMIT()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
        raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")
    _job = (kernel32, job)
    return _job


def bind_to_this_process(proc: subprocess.Popen) -> bool:
    """Make ``proc`` end when this process ends (Windows; Linux uses child_popen_kwargs)."""
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes

        kernel32, job = _windows_job()
        ok = kernel32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(int(proc._handle)))
        if not ok:
            logger.debug(f"AssignProcessToJobObject failed ({ctypes.get_last_error()})")
        return bool(ok)
    except Exception as e:  # noqa: BLE001
        logger.debug(f"Could not bind child process to this one: {e}")
        return False
