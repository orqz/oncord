# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds and removes ids in your synced Discord settings (protocol buffers). Not every field is known, so
this works on the wire format alone: a part that names an id is left out, all other bytes stay as they are."""

import struct

VARINT, FIXED64, BYTES, FIXED32 = 0, 1, 2, 5


def _read_varint(data, at):
    value = shift = 0
    while True:
        byte = data[at]  # IndexError past the end, caught in fields()
        at += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, at
        shift += 7
        if shift > 63:
            raise ValueError("too long a number")


def _varint(value):
    out = bytearray()
    while value > 0x7F:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def fields(data):
    """[(raw field, wire type, value, tag bytes)] of a message, or None if data isn't one."""
    out, at = [], 0
    try:
        while at < len(data):
            start = at
            tag, at = _read_varint(data, at)
            kind = tag & 7
            if tag >> 3 == 0:
                return None
            head = data[start:at]
            if kind == VARINT:
                value, at = _read_varint(data, at)
            elif kind == FIXED64:
                value, at = struct.unpack_from("<Q", data, at)[0], at + 8
            elif kind == FIXED32:
                value, at = struct.unpack_from("<I", data, at)[0], at + 4
            elif kind == BYTES:
                size, at = _read_varint(data, at)
                value, at = data[at : at + size], at + size
                if at > len(data):
                    return None
            else:
                return None
            out.append((data[start:at], kind, value, head))
    except (IndexError, ValueError, struct.error):
        return None
    return out


def placed(data, base=0):
    """[(field number, wire type, value, where the value starts)], empty if data isn't a message. base:
    data's own place in what it was taken from."""
    out, at = [], base
    for raw, kind, value, head in fields(data) or []:
        start = at + (len(raw) - len(value) if kind == BYTES else len(head))
        out.append((_read_varint(head, 0)[0] >> 3, kind, value, start))
        at += len(raw)
    return out


def _spellings(ids):
    """The ids in every encoding they can have: fixed64, varint and text."""
    return [s for i in ids for s in (struct.pack("<Q", i), _varint(i), str(i).encode())]


def has(data, ids):
    return any(s in data for s in _spellings(ids))


def without(data, ids):
    """data without the parts that name one of these ids, or None if nothing is left."""
    return _prune(data, set(ids), _spellings(ids))


def _prune(data, ids, spellings):
    parts = fields(data)
    if parts is None:
        return None
    out = []
    for raw, kind, value, head in parts:
        if kind != BYTES:
            if value in ids:
                return None  # the whole message is about this id
            out.append(raw)
        elif not any(s in value for s in spellings):
            out.append(raw)
        elif value.isdigit():
            return None  # the id as text
        else:
            left = _prune_list(value, ids)
            if left is None:
                left = _prune(value, ids, spellings)
            if left:
                out.append(head + _varint(len(left)) + left)
    return b"".join(out) or None


def _prune_list(value, ids):
    """A packed list of fixed64 ids without ours, or None if value isn't one."""
    if len(value) % 8 == 0:
        numbers = struct.unpack(f"<{len(value) // 8}Q", value)
        if any(n in ids for n in numbers) and all(1 << 50 < n < 1 << 63 for n in numbers):
            return b"".join(struct.pack("<Q", n) for n in numbers if n not in ids)
    return None
