"""Run standalone Widevine initialization with a WinDbg attach prompt."""

import ctypes as C
import heapq
from itertools import count
import os
import queue
import sys
import sysconfig
import time

from helpers.project import widevine_dll_path


INTERFACE = 11
KEY_SYSTEM = b"com.widevine.alpha"
PTR = C.c_void_p
U32 = C.c_uint32
BOOL = C.c_bool
GET_HOST = C.CFUNCTYPE(PTR, C.c_int, PTR)

# MSVC x64 ContentDecryptionModule_11 vtable positions.
INITIALIZE = 0
TIMER_EXPIRED = 8
PLATFORM_CHALLENGE_RESPONSE = 16
QUERY_OUTPUT_PROTECTION_RESPONSE = 17
STORAGE_ID_RESPONSE = 18
DESTROY = 19
QUERY_FAILED = 1


class PlatformChallengeResponse(C.Structure):
    _fields_ = [
        ("signed_data", PTR), ("signed_data_length", U32),
        ("signature", PTR), ("signature_length", U32),
        ("certificate", PTR), ("certificate_length", U32),
    ]


def call_virtual(instance, slot, name, argument_types=(), arguments=()):
    print(name, flush=True)
    table = C.cast(instance, C.POINTER(C.POINTER(PTR))).contents
    method = C.CFUNCTYPE(None, PTR, *argument_types)(table[slot])
    method(instance, *arguments)


class DiagnosticHost:
    """Provide the host callbacks used by the standalone initialization probe."""

    def __init__(self):
        self.initialized = None
        self.incoming = queue.SimpleQueue()
        self.pending = []
        self.order = count()
        self.callbacks = []
        self.get_host = GET_HOST(self._get_host)

        # Keep these in CDM header order. Pointers to buffers are opaque here.
        methods = [
            ("Allocate", PTR, (U32,), None),
            ("SetTimer", None, (C.c_int64, PTR), self._set_timer),
            ("GetCurrentWallTime", C.c_double, (), time.time),
            ("OnInitialized", None, (BOOL,), self._on_initialized),
            ("OnResolveKeyStatusPromise", None, (U32, U32), None),
            ("OnResolveNewSessionPromise", None, (U32, PTR, U32), None),
            ("OnResolvePromise", None, (U32,), None),
            ("OnRejectPromise", None, (U32, U32, U32, PTR, U32), None),
            ("OnSessionMessage", None, (PTR, U32, U32, PTR, U32), None),
            ("OnSessionKeysChange", None, (PTR, U32, BOOL, PTR, U32), None),
            ("OnExpirationChange", None, (PTR, U32, C.c_double), None),
            ("OnSessionClosed", None, (PTR, U32), None),
            ("SendPlatformChallenge", None, (PTR, U32, PTR, U32), self._reject_challenge),
            ("EnableOutputProtection", None, (U32,), None),
            ("QueryOutputProtectionStatus", None, (), self._report_protection_unavailable),
            ("OnDeferredInitializationDone", None, (U32, U32), None),
            ("CreateFileIO", PTR, (PTR,), None),
            ("RequestStorageId", None, (U32,), self._report_storage_unavailable),
            ("ReportMetrics", None, (U32, C.c_uint64), None),
        ]
        for name, result, arguments, handler in methods:
            self.callbacks.append(self._callback(name, result, arguments, handler))
        self.vtable = (PTR * len(self.callbacks))(
            *(C.cast(callback, PTR).value for callback in self.callbacks)
        )
        self.host_vptr = C.cast(self.vtable, PTR)
        self.address = C.addressof(self.host_vptr)

    def _get_host(self, version, user_data):
        accepted = version == INTERFACE and user_data == self.address
        status = "accepted" if accepted else "rejected"
        print(f"GetCdmHost({version}) -> {status}", flush=True)
        if accepted:
            return self.address
        return None

    def _callback(self, name, result, arguments, handler):
        @C.CFUNCTYPE(result, PTR, *arguments)
        def invoke(_host, *values):
            if name != "OnInitialized":
                print(f"Host.{name}", flush=True)
            if handler is not None:
                return handler(*values)
            return None

        return invoke

    def _on_initialized(self, success):
        print(f"Host.OnInitialized({success})", flush=True)
        self.initialized = success

    def _schedule(self, delay, slot, name, types, arguments):
        self.incoming.put((time.monotonic() + delay, slot, name, types, arguments))

    def _set_timer(self, delay_ms, context):
        self._schedule(max(0, delay_ms) / 1000, TIMER_EXPIRED, "CDM.TimerExpired", (PTR,), (context,))

    def _reject_challenge(self, *_challenge):
        response = C.pointer(PlatformChallengeResponse())
        self._schedule(0, PLATFORM_CHALLENGE_RESPONSE, "CDM.OnPlatformChallengeResponse",
                       (type(response),), (response,))

    def _report_protection_unavailable(self):
        self._schedule(0, QUERY_OUTPUT_PROTECTION_RESPONSE, "CDM.OnQueryOutputProtectionStatus",
                       (U32, U32, U32), (QUERY_FAILED, 0, 0))

    def _report_storage_unavailable(self, version):
        self._schedule(0, STORAGE_ID_RESPONSE, "CDM.OnStorageId",
                       (U32, PTR, U32), (version, None, 0))

    def observe(self, instance, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            while not self.incoming.empty():
                due, slot, name, types, arguments = self.incoming.get_nowait()
                heapq.heappush(self.pending, (due, next(self.order), slot, types, arguments))
            now = time.monotonic()
            if self.pending and self.pending[0][0] <= now:
                _, _, slot, name, types, arguments = heapq.heappop(self.pending)
                call_virtual(instance, slot, name, types, arguments)
                continue
            wake = deadline
            if self.pending:
                wake = min(wake, self.pending[0][0])
            time.sleep(max(0, min(0.02, wake - now)))


def probe(path):
    print(f"LoadLibrary({path})", flush=True)
    dll = C.CDLL(str(path))
    module_init = dll.InitializeCdmModule_4
    module_deinit = dll.DeinitializeCdmModule
    create = dll.CreateCdmInstance
    module_init.argtypes = module_deinit.argtypes = []
    module_init.restype = module_deinit.restype = None
    create.argtypes = [C.c_int, C.c_char_p, U32, GET_HOST, PTR]
    create.restype = PTR
    host = DiagnosticHost()

    print("InitializeCdmModule_4", flush=True)
    module_init()
    try:
        print(f"CreateCdmInstance({INTERFACE})", flush=True)
        instance = create(INTERFACE, KEY_SYSTEM, len(KEY_SYSTEM), host.get_host, host.address)
        if not instance:
            raise RuntimeError("CreateCdmInstance returned NULL")
        try:
            input(f"PID {os.getpid()}. Attach WinDbg, set breakpoints, resume, then press Enter. ")
            call_virtual(instance, INITIALIZE, "CDM.Initialize", (BOOL, BOOL, BOOL),
                         (False, False, False))
            print("CDM.Initialize returned", flush=True)
            host.observe(instance, seconds=5.0)
            if host.initialized is not True:
                raise RuntimeError("CDM initialization failed or gave no success callback")
        finally:
            call_virtual(instance, DESTROY, "CDM.Destroy")
    finally:
        print("DeinitializeCdmModule", flush=True)
        module_deinit()


def main():
    if (sys.platform != "win32" or sys.version_info < (3, 10)
            or sysconfig.get_platform() != "win-amd64" or sys.implementation.name != "cpython"):
        print("Requires x64 Windows CPython 3.10 or newer.", file=sys.stderr)
        return 1
    try:
        probe(widevine_dll_path())
    except (AttributeError, EOFError, OSError, RuntimeError, ValueError) as error:
        print(f"Probe stopped: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
