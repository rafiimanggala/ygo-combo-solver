"""Low-level ctypes binding to libocgcore (edo9300/ygopro-core, OCG_* C API).

This module is a thin, faithful mirror of ocgapi.h / ocgapi_types.h. It exposes the
raw structs, callback signatures and function prototypes. Higher-level orchestration
(card reader, script reader, message loop) lives in engine.py / duel.py.
"""
from __future__ import annotations

import ctypes as C
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
DYLIB = _ROOT / "vendor" / "ygopro-core" / "build-manual" / "libocgcore.dylib"

# --- structs (ocgapi_types.h) ------------------------------------------------


class OCG_CardData(C.Structure):
    _fields_ = [
        ("code", C.c_uint32),
        ("alias", C.c_uint32),
        ("setcodes", C.POINTER(C.c_uint16)),  # null-terminated array
        ("type", C.c_uint32),
        ("level", C.c_uint32),
        ("attribute", C.c_uint32),
        ("race", C.c_uint64),
        ("attack", C.c_int32),
        ("defense", C.c_int32),
        ("lscale", C.c_uint32),
        ("rscale", C.c_uint32),
        ("link_marker", C.c_uint32),
    ]


class OCG_Player(C.Structure):
    _fields_ = [
        ("startingLP", C.c_uint32),
        ("startingDrawCount", C.c_uint32),
        ("drawCountPerTurn", C.c_uint32),
    ]


# Callback signatures. Keep instances of these alive for the duel lifetime.
OCG_DataReader = C.CFUNCTYPE(None, C.c_void_p, C.c_uint32, C.POINTER(OCG_CardData))
OCG_DataReaderDone = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(OCG_CardData))
OCG_ScriptReader = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_char_p)
OCG_LogHandler = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_int)


class OCG_DuelOptions(C.Structure):
    _fields_ = [
        ("seed", C.c_uint64 * 4),
        ("flags", C.c_uint64),
        ("team1", OCG_Player),
        ("team2", OCG_Player),
        ("cardReader", OCG_DataReader),
        ("payload1", C.c_void_p),
        ("scriptReader", OCG_ScriptReader),
        ("payload2", C.c_void_p),
        ("logHandler", OCG_LogHandler),
        ("payload3", C.c_void_p),
        ("cardReaderDone", OCG_DataReaderDone),
        ("payload4", C.c_void_p),
        ("enableUnsafeLibraries", C.c_uint8),
    ]


class OCG_NewCardInfo(C.Structure):
    _fields_ = [
        ("team", C.c_uint8),
        ("duelist", C.c_uint8),
        ("code", C.c_uint32),
        ("con", C.c_uint8),
        ("loc", C.c_uint32),
        ("seq", C.c_uint32),
        ("pos", C.c_uint32),
    ]


class OCG_QueryInfo(C.Structure):
    _fields_ = [
        ("flags", C.c_uint32),
        ("con", C.c_uint8),
        ("loc", C.c_uint32),
        ("seq", C.c_uint32),
        ("overlay_seq", C.c_uint32),
    ]


# Duel creation status enum (ocgapi_types.h)
OCG_DUEL_CREATION_SUCCESS = 0

# Duel process status enum
OCG_DUEL_STATUS_END = 0
OCG_DUEL_STATUS_AWAITING = 1
OCG_DUEL_STATUS_CONTINUE = 2


def _load() -> C.CDLL:
    if not DYLIB.exists():
        raise FileNotFoundError(
            f"libocgcore not built at {DYLIB}. Run vendor/ygopro-core/build-manual.sh"
        )
    lib = C.CDLL(str(DYLIB))

    lib.OCG_GetVersion.argtypes = [C.POINTER(C.c_int), C.POINTER(C.c_int)]
    lib.OCG_GetVersion.restype = None

    lib.OCG_CreateDuel.argtypes = [C.POINTER(C.c_void_p), C.POINTER(OCG_DuelOptions)]
    lib.OCG_CreateDuel.restype = C.c_int

    lib.OCG_DestroyDuel.argtypes = [C.c_void_p]
    lib.OCG_DestroyDuel.restype = None

    lib.OCG_DuelNewCard.argtypes = [C.c_void_p, C.POINTER(OCG_NewCardInfo)]
    lib.OCG_DuelNewCard.restype = None

    lib.OCG_StartDuel.argtypes = [C.c_void_p]
    lib.OCG_StartDuel.restype = None

    lib.OCG_DuelProcess.argtypes = [C.c_void_p]
    lib.OCG_DuelProcess.restype = C.c_int

    lib.OCG_DuelGetMessage.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    lib.OCG_DuelGetMessage.restype = C.c_void_p

    lib.OCG_DuelSetResponse.argtypes = [C.c_void_p, C.c_void_p, C.c_uint32]
    lib.OCG_DuelSetResponse.restype = None

    lib.OCG_LoadScript.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32, C.c_char_p]
    lib.OCG_LoadScript.restype = C.c_int

    lib.OCG_DuelQueryCount.argtypes = [C.c_void_p, C.c_uint8, C.c_uint32]
    lib.OCG_DuelQueryCount.restype = C.c_uint32

    lib.OCG_DuelQuery.argtypes = [C.c_void_p, C.POINTER(C.c_uint32), C.POINTER(OCG_QueryInfo)]
    lib.OCG_DuelQuery.restype = C.c_void_p

    lib.OCG_DuelQueryLocation.argtypes = [C.c_void_p, C.POINTER(C.c_uint32), C.POINTER(OCG_QueryInfo)]
    lib.OCG_DuelQueryLocation.restype = C.c_void_p

    lib.OCG_DuelQueryField.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    lib.OCG_DuelQueryField.restype = C.c_void_p

    return lib


lib = _load()


def version() -> tuple[int, int]:
    major, minor = C.c_int(0), C.c_int(0)
    lib.OCG_GetVersion(C.byref(major), C.byref(minor))
    return major.value, minor.value
