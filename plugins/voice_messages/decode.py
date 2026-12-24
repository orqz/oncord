# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux: turns a sound file into samples with the libraries most systems have. plugin.py runs it as a program of its
own, `python -I decode.py FILE SECONDS >OUT`, so a broken file can only end this and not the proxy.

libsndfile (PulseAudio's libraries need it) reads wav, flac, ogg and opus, and since 1.1 mp3. libmpg123 reads mp3.
OUT starts with what native.file.h calls struct vf_head. It exits with 1 if neither could read the file, and stops
after SECONDS of sound."""

import ctypes
import os
import struct
import sys

HEAD = struct.Struct("<4s5IfI")
S16, F32 = 1, 2
BLOCK = 1 << 16  # samples


class Info(ctypes.Structure):  # SF_INFO
    _fields_ = [("frames", ctypes.c_int64)] + [
        (n, ctypes.c_int) for n in ("samplerate", "channels", "format", "sections", "seekable")
    ]


def head(kind, rate, channels):
    if not (1000 <= rate <= 768000 and 1 <= channels <= 32):
        raise OSError("a rate or number of channels nobody uses")
    return HEAD.pack(b"OVF1", kind, rate, channels, 0, 0, 1.0, 0)


def with_sndfile(path, seconds, out):
    lib = ctypes.CDLL("libsndfile.so.1")
    lib.sf_open.restype = ctypes.c_void_p
    lib.sf_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(Info)]
    lib.sf_readf_float.restype = ctypes.c_int64
    lib.sf_readf_float.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64]
    info = Info()
    file = lib.sf_open(path, 0x10, ctypes.byref(info))  # SFM_READ
    if not file:
        raise OSError("libsndfile can't read it")
    # as fractions: whole numbers would be loud ones cut off
    out.write(head(F32, info.samplerate, info.channels))
    pcm = (ctypes.c_float * (BLOCK * info.channels))()
    left = seconds * info.samplerate
    while left > 0 and (n := lib.sf_readf_float(file, pcm, min(BLOCK, left))) > 0:
        out.write(memoryview(pcm).cast("B")[: n * info.channels * 4])
        left -= n


def with_mpg123(path, seconds, out):
    lib = ctypes.CDLL("libmpg123.so.0")
    lib.mpg123_new.restype = ctypes.c_void_p
    lib.mpg123_new.argtypes = [ctypes.c_char_p, ctypes.c_void_p]
    lib.mpg123_param.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long, ctypes.c_double]
    lib.mpg123_open.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.mpg123_getformat.argtypes = [ctypes.c_void_p] * 4
    lib.mpg123_format_none.argtypes = [ctypes.c_void_p]
    lib.mpg123_format.argtypes = [ctypes.c_void_p, ctypes.c_long, ctypes.c_int, ctypes.c_int]
    lib.mpg123_read.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    lib.mpg123_init()
    file = lib.mpg123_new(None, None)
    if not file:
        raise OSError("libmpg123 didn't start")
    lib.mpg123_param(file, 2, 0x20, 0)  # add the flag "quiet"
    rate, channels, encoding = ctypes.c_long(), ctypes.c_int(), ctypes.c_int()
    if lib.mpg123_open(file, path) or lib.mpg123_getformat(
        file, ctypes.byref(rate), ctypes.byref(channels), ctypes.byref(encoding)
    ):
        raise OSError("libmpg123 can't read it")
    # s16, and the first rate for the whole file
    lib.mpg123_format_none(file)
    if lib.mpg123_format(file, rate, channels, 0xD0):
        raise OSError("libmpg123 can't give 16 bits")
    out.write(head(S16, rate.value, channels.value))
    pcm, got = ctypes.create_string_buffer(BLOCK * 2), ctypes.c_size_t()
    left = seconds * rate.value * channels.value * 2
    while left > 0:
        said = lib.mpg123_read(file, pcm, len(pcm), ctypes.byref(got))
        out.write(memoryview(pcm)[: got.value])
        left -= got.value
        if said not in (0, -11):  # fine, a new format; the end is -12
            break


def main(path, seconds):
    import resource

    for limit, most in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_AS, 2 << 30), (resource.RLIMIT_CPU, 120)):
        try:
            resource.setrlimit(limit, (most, most))
        except (OSError, ValueError):
            pass
    with os.fdopen(1, "wb", closefd=False) as out:
        for way in (with_sndfile, with_mpg123):
            out.seek(0)
            out.truncate()
            try:
                way(os.fsencode(path), int(seconds), out)
                out.flush()
            except (OSError, AttributeError):  # not this way: no library, too old, another kind of file
                continue
            if out.tell() > HEAD.size:
                return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
