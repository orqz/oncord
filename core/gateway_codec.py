# SPDX-License-Identifier: GPL-3.0-or-later
"""Gateway compression: one continuous zstd or zlib stream per connection."""

import zlib

try:
    from compression import zstd  # Python 3.14+
except ImportError:  # pragma: no cover
    zstd = None


def supported(compress):
    return compress in (None, "zlib-stream") or (compress == "zstd-stream" and zstd is not None)


class GatewayStream:
    """Decompresses what Discord sends and recompresses it for Phoenix."""

    def __init__(self, compress):
        self.compress = compress
        if compress == "zlib-stream":
            self.inflate = zlib.decompressobj()
            self.deflate = zlib.compressobj()
        elif compress == "zstd-stream":
            self.inflate = zstd.ZstdDecompressor()
            self.deflate = zstd.ZstdCompressor()
        self.buf = b""

    def decode(self, data: bytes):
        """The JSON text, or None if this frame isn't the end of a message yet."""
        if self.compress is None:
            return data
        if self.compress == "zlib-stream":
            self.buf += data
            if not self.buf.endswith(b"\x00\x00\xff\xff"):
                return None
            out = self.inflate.decompress(self.buf)
            self.buf = b""
            return out
        return self.inflate.decompress(data)

    def encode(self, text: bytes) -> bytes:
        if self.compress is None:
            return text
        if self.compress == "zlib-stream":
            return self.deflate.compress(text) + self.deflate.flush(zlib.Z_SYNC_FLUSH)
        return self.deflate.compress(text, mode=zstd.ZstdCompressor.FLUSH_BLOCK)
