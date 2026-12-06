"""Probe Widevine's native initialization stages from an x64 Windows process."""

import argparse
import ctypes as C
from datetime import datetime, timezone
import faulthandler
import heapq
from itertools import count
import json
import math
import os
from pathlib import Path
import queue
import sys
import sysconfig
from threading import Lock
import time

from helpers.project import artifacts_directory, widevine_dll_path


KEY_SYSTEM = b"com.widevine.alpha"
PTR = C.c_void_p
U32 = C.c_uint32
BOOL = C.c_bool
GET_HOST = C.CFUNCTYPE(PTR, C.c_int, PTR)

# MSVC x64 vtable positions shared by ContentDecryptionModule_10 and _11.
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


def call_virtual(instance, slot, argument_types=(), arguments=()):
    table = C.cast(instance, C.POINTER(C.POINTER(PTR))).contents
    method = C.CFUNCTYPE(None, PTR, *argument_types)(table[slot])
    method(instance, *arguments)


class DiagnosticHost:
    """Stand in for Chromium's native host during Widevine initialization.

    Widevine calls the Host_10 or Host_11 callbacks to request host services
    and report its initialization result. This host provides the services
    needed for the probe and reports unavailable services, such as display
    protection status. Callback logging gives the experiment timestamps
    for those interactions.
    """

    def __init__(self, interface, record):
        self.interface = interface
        self.record = record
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
        ]
        if interface == 11:
            methods.append(("ReportMetrics", None, (U32, C.c_uint64), None))
        for name, result, arguments, handler in methods:
            self.callbacks.append(self._callback(name, result, arguments, handler))
        self.vtable = (PTR * len(self.callbacks))(
            *(C.cast(callback, PTR).value for callback in self.callbacks)
        )
        self.host_vptr = C.cast(self.vtable, PTR)
        self.address = C.addressof(self.host_vptr)

    def _get_host(self, version, user_data):
        accepted = version == self.interface and user_data == self.address
        self.record("GetCdmHost", version=version, accepted=accepted)
        if accepted:
            return self.address
        return None

    def _callback(self, name, result, arguments, handler):
        @C.CFUNCTYPE(result, PTR, *arguments)
        def invoke(_host, *values):
            if name != "GetCurrentWallTime":
                self.record("host_callback", method=name, arguments=values)
            if handler is not None:
                return handler(*values)
            return None

        return invoke

    def _on_initialized(self, success):
        self.initialized = success

    def _schedule(self, delay, slot, types, arguments):
        self.incoming.put((time.monotonic() + delay, slot, types, arguments))

    def _set_timer(self, delay_ms, context):
        self._schedule(max(0, delay_ms) / 1000, TIMER_EXPIRED, (PTR,), (context,))

    def _reject_challenge(self, *_challenge):
        response = C.pointer(PlatformChallengeResponse())
        self._schedule(0, PLATFORM_CHALLENGE_RESPONSE, (type(response),), (response,))

    def _report_protection_unavailable(self):
        self._schedule(0, QUERY_OUTPUT_PROTECTION_RESPONSE, (U32, U32, U32),
                       (QUERY_FAILED, 0, 0))

    def _report_storage_unavailable(self, version):
        self._schedule(0, STORAGE_ID_RESPONSE, (U32, PTR, U32), (version, None, 0))

    def observe(self, instance, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            while not self.incoming.empty():
                due, slot, types, arguments = self.incoming.get_nowait()
                heapq.heappush(self.pending, (due, next(self.order), slot, types, arguments))
            now = time.monotonic()
            if self.pending and self.pending[0][0] <= now:
                _, _, slot, types, arguments = heapq.heappop(self.pending)
                call_virtual(instance, slot, types, arguments)
                continue
            wake = deadline
            if self.pending:
                wake = min(wake, self.pending[0][0])
            time.sleep(max(0, min(0.02, wake - now)))


def probe(path, args, record):
    record("begin", stage="LoadLibrary", dll=str(path))
    dll = C.CDLL(str(path))
    record("end", stage="LoadLibrary")
    time.sleep(args.pause)

    module_init = dll.InitializeCdmModule_4
    module_deinit = dll.DeinitializeCdmModule
    version = dll.GetCdmVersion
    create = dll.CreateCdmInstance
    module_init.argtypes = module_deinit.argtypes = version.argtypes = []
    module_init.restype = module_deinit.restype = None
    version.restype = C.c_char_p
    create.argtypes = [C.c_int, C.c_char_p, U32, GET_HOST, PTR]
    create.restype = PTR

    record("begin", stage="InitializeCdmModule_4")
    module_init()
    record("end", stage="InitializeCdmModule_4")
    try:
        time.sleep(args.pause)
        dll_version = version()
        record("cdm_version", version=dll_version.decode("ascii") if dll_version else None)
        host = DiagnosticHost(args.interface, record)
        record("begin", stage="CreateCdmInstance", interface=args.interface)
        instance = create(args.interface, KEY_SYSTEM, len(KEY_SYSTEM), host.get_host, host.address)
        record("end", stage="CreateCdmInstance", created=bool(instance))
        if not instance:
            raise RuntimeError("CreateCdmInstance returned NULL")
        try:
            time.sleep(args.pause)
            record("begin", stage="CDM.Initialize", distinctive_identifier=False,
                   persistent_state=False, hardware_secure_codecs=False)
            call_virtual(instance, INITIALIZE, (BOOL, BOOL, BOOL), (False, False, False))
            record("end", stage="CDM.Initialize")
            host.observe(instance, args.observe)
            record("observation_end", initialized=host.initialized)
            if host.initialized is not True:
                raise RuntimeError("CDM initialization failed or gave no success callback")
        finally:
            record("begin", stage="CDM.Destroy")
            call_virtual(instance, DESTROY)
            record("end", stage="CDM.Destroy")
    finally:
        record("begin", stage="DeinitializeCdmModule")
        module_deinit()
        record("end", stage="DeinitializeCdmModule")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", choices=(10, 11), type=int, default=11,
                        help="native CDM and host interface version (default: 11)")
    parser.add_argument("--pause", type=float, default=3.0,
                        help="seconds between native startup stages (default: 3)")
    parser.add_argument("--observe", type=float, default=5.0,
                        help="seconds to service callbacks after Initialize (default: 5)")
    parser.add_argument("--output-dir", type=Path,
                        help="existing run directory under this experiment's artifacts")
    parser.add_argument("--wait-for-enter", action="store_true",
                        help="show the probe PID and wait before loading Widevine")
    args = parser.parse_args()
    if not math.isfinite(args.pause) or args.pause < 0:
        parser.error("--pause must be finite and nonnegative")
    if not math.isfinite(args.observe) or args.observe <= 0:
        parser.error("--observe must be finite and positive")
    if sys.platform != "win32" or sys.version_info < (3, 10):
        parser.error("requires Windows and CPython 3.10 or newer")
    if sysconfig.get_platform() != "win-amd64" or sys.implementation.name != "cpython":
        parser.error("requires x64 CPython")

    artifacts = artifacts_directory()
    output_dir = args.output_dir.resolve() if args.output_dir else artifacts
    if not output_dir.is_relative_to(artifacts) or not output_dir.is_dir():
        parser.error("--output-dir must be an existing directory under artifacts")
    if args.wait_for_enter:
        input(f"Probe PID {os.getpid()}. Press Enter to start: ")
    run_id = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    log_path = output_dir / f"{run_id}_{os.getpid()}_initialize.jsonl"
    print(f"Log: {log_path}", flush=True)
    with log_path.open("x", encoding="utf-8") as log:
        write_lock = Lock()

        def record(event, **fields):
            with write_lock:
                line = json.dumps({"utc": datetime.now(timezone.utc).isoformat(),
                                   "event": event, **fields})
                print(line, file=log, flush=True)
                print(line, flush=True)

        faulthandler.enable()
        try:
            probe(widevine_dll_path(), args, record)
        except (AttributeError, OSError, RuntimeError, ValueError) as error:
            record("error", message=str(error))
            return 1
        finally:
            faulthandler.disable()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
