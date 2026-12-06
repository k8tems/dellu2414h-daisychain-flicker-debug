"""Capture Procmon logs during widevinecdm.dll initialization on x64 Windows.

Use --procmon to capture activity across the Widevine startup sequence.
The JSONL stage log timestamps each native call, including the CDM
instance's Initialize() call.
"""

import argparse
from contextlib import contextmanager, nullcontext
import ctypes as C
from datetime import datetime, timezone
import faulthandler
import heapq
from itertools import count
import json
import os
from pathlib import Path
import queue
import sys
import sysconfig
from threading import Lock
import time

from helpers.project import artifacts_directory, widevine_dll_path
from procmon_capture import capture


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
INITIALIZATION_TIMEOUT_SECONDS = 5.0


class StageLog:
    def __init__(self, stream):
        self.stream = stream
        self.lock = Lock()

    def record(self, event, **fields):
        with self.lock:
            line = json.dumps({"utc": datetime.now(timezone.utc).isoformat(),
                               "event": event, **fields})
            print(line, file=self.stream, flush=True)
            print(line, flush=True)

    @contextmanager
    def stage(self, name, **fields):
        self.record("begin", stage=name, **fields)
        result = {}
        try:
            yield result
        except BaseException as error:
            self.record("error", stage=name, message=str(error))
            raise
        else:
            self.record("end", stage=name, **result)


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

    def __init__(self, interface, log):
        self.interface = interface
        self.log = log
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
        self.log.record("GetCdmHost", version=version, accepted=accepted)
        if accepted:
            return self.address
        return None

    def _callback(self, name, result, arguments, handler):
        @C.CFUNCTYPE(result, PTR, *arguments)
        def invoke(_host, *values):
            if name != "GetCurrentWallTime":
                self.log.record("host_callback", method=name, arguments=values)
            if handler is not None:
                return handler(*values)
            return None

        return invoke

    def _on_initialized(self, success):
        self.initialized = success
        self.incoming.put(None)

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

    def finish_initialization(self, instance):
        deadline = time.monotonic() + INITIALIZATION_TIMEOUT_SECONDS

        def schedule(item):
            if item is not None:
                due, slot, types, arguments = item
                heapq.heappush(self.pending, (due, next(self.order), slot, types, arguments))

        while True:
            try:
                while True:
                    schedule(self.incoming.get_nowait())
            except queue.Empty:
                pass
            now = time.monotonic()
            if self.initialized is False:
                raise RuntimeError("CDM reported unsuccessful initialization")
            if now >= deadline:
                raise RuntimeError("Timed out servicing CDM initialization callbacks")
            if self.pending and self.pending[0][0] <= now:
                _, _, slot, types, arguments = heapq.heappop(self.pending)
                with self.log.stage("CDM.HostResponse", slot=slot):
                    call_virtual(instance, slot, types, arguments)
                continue
            if self.initialized is True:
                return
            wake = min(deadline, self.pending[0][0]) if self.pending else deadline
            try:
                schedule(self.incoming.get(timeout=max(0, wake - now)))
            except queue.Empty:
                continue


def probe(path, interface, log):
    with log.stage("LoadLibrary", dll=str(path)):
        dll = C.CDLL(str(path))

    module_init = dll.InitializeCdmModule_4
    module_deinit = dll.DeinitializeCdmModule
    version = dll.GetCdmVersion
    create = dll.CreateCdmInstance
    module_init.argtypes = module_deinit.argtypes = version.argtypes = []
    module_init.restype = module_deinit.restype = None
    version.restype = C.c_char_p
    create.argtypes = [C.c_int, C.c_char_p, U32, GET_HOST, PTR]
    create.restype = PTR

    with log.stage("InitializeCdmModule_4"):
        module_init()
    try:
        with log.stage("GetCdmVersion"):
            dll_version = version()
        log.record("cdm_version", version=dll_version.decode("ascii") if dll_version else None)
        host = DiagnosticHost(interface, log)
        with log.stage("CreateCdmInstance", interface=interface) as result:
            instance = create(interface, KEY_SYSTEM, len(KEY_SYSTEM), host.get_host, host.address)
            result["created"] = bool(instance)
            if not instance:
                raise RuntimeError("CreateCdmInstance returned NULL")
        try:
            with log.stage("CDM.Initialize", distinctive_identifier=False,
                           persistent_state=False, hardware_secure_codecs=False):
                call_virtual(instance, INITIALIZE, (BOOL, BOOL, BOOL), (False, False, False))
            host.finish_initialization(instance)
        finally:
            with log.stage("CDM.Destroy"):
                call_virtual(instance, DESTROY)
    finally:
        with log.stage("DeinitializeCdmModule"):
            module_deinit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", choices=(10, 11), type=int, default=11,
                        help="native CDM and host interface version (default: 11)")
    parser.add_argument("--output-dir", type=Path,
                        help="existing run directory under this experiment's artifacts")
    parser.add_argument("--procmon", type=Path,
                        help="Procmon executable for a native PML capture")
    parser.add_argument("--export", choices=("none", "csv", "xml"), default="none",
                        help="optional Procmon export alongside PML (XML includes call stacks)")
    parser.add_argument("--mode", choices=("test", "real"), default="test",
                        help="output layout for a Procmon capture (default: test)")
    parser.add_argument("--wait-for-enter", action="store_true",
                        help="show the probe PID and wait before loading Widevine")
    args = parser.parse_args()
    if args.export != "none" and not args.procmon:
        parser.error("--export requires --procmon")
    if sys.platform != "win32" or sys.version_info < (3, 10):
        parser.error("requires Windows and CPython 3.10 or newer")
    if sysconfig.get_platform() != "win-amd64" or sys.implementation.name != "cpython":
        parser.error("requires x64 CPython")

    artifacts = artifacts_directory()
    run_id = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    output_dir = args.output_dir.resolve() if args.output_dir else artifacts
    if args.procmon:
        if args.output_dir:
            parser.error("--output-dir cannot be combined with --procmon")
        if not args.procmon.is_file():
            parser.error("--procmon must point to the Procmon executable")
        output_dir = artifacts / args.mode
        if args.mode == "test":
            output_dir /= run_id
        output_dir.mkdir(parents=True, exist_ok=args.mode == "real")
    if not output_dir.is_relative_to(artifacts) or not output_dir.is_dir():
        parser.error("--output-dir must be an existing directory under artifacts")
    if args.wait_for_enter:
        input(f"Probe PID {os.getpid()}. Press Enter to start: ")
    log_path = output_dir / f"{run_id}_{os.getpid()}_initialize.jsonl"
    pml_path = output_dir / f"{run_id}_procmon.pml"
    capture_context = (
        capture(pml_path, executable=args.procmon, export_format=args.export)
        if args.procmon else nullcontext()
    )
    print(f"Log: {log_path}", flush=True)
    with log_path.open("x", encoding="utf-8") as stream:
        log = StageLog(stream)
        faulthandler.enable()
        try:
            path = widevine_dll_path()
            with capture_context:
                log.record("probe_start", pid=os.getpid(),
                           elevated=bool(C.windll.shell32.IsUserAnAdmin()))
                probe(path, args.interface, log)
        except (AttributeError, OSError, RuntimeError, ValueError) as error:
            log.record("error", message=str(error))
            return 1
        finally:
            faulthandler.disable()
    if args.procmon:
        print(f"PML: {pml_path}\nPML size: {pml_path.stat().st_size} bytes")
    if args.export != "none":
        print(f"Export: {pml_path.with_suffix('.' + args.export)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
