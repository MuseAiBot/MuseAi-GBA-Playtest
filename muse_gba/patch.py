"""BPS and IPS patch applying in pure Python. No ROMs are stored here."""
import struct, zlib
from .hashes import crc32_hex

class PatchError(RuntimeError):
    pass

def _crc(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF

# ---------- BPS ----------
def _read_varint(buf, pos):
    result = 0
    shift = 1
    while True:
        if pos >= len(buf):
            raise PatchError("Truncated BPS varint")
        b = buf[pos]; pos += 1
        result += (b & 0x7F) * shift
        if b & 0x80:
            break
        shift <<= 7
        result += shift
    return result, pos

def _write_varint(value: int) -> bytes:
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value == 0:
            out.append(0x80 | b)
            break
        out.append(b)
        value -= 1
    return bytes(out)

def bps_info(patch: bytes):
    if len(patch) < 16 or patch[:4] != b"BPS1":
        raise PatchError("Not a BPS patch")
    pos = 4
    source_size, pos = _read_varint(patch, pos)
    target_size, pos = _read_varint(patch, pos)
    meta_size, pos = _read_varint(patch, pos)
    src_crc, tgt_crc, patch_crc = struct.unpack("<III", patch[-12:])
    return {
        "source_size": source_size,
        "target_size": target_size,
        "metadata_size": meta_size,
        "required_crc32": format(src_crc, "08x"),
        "target_crc32": format(tgt_crc, "08x"),
        "patch_crc32": format(patch_crc, "08x"),
    }

def apply_bps(source: bytes, patch: bytes) -> bytes:
    info = bps_info(patch)
    if _crc(patch[:-4]) != int(info["patch_crc32"], 16):
        raise PatchError("BPS patch CRC32 mismatch, patch file is corrupt")
    if len(source) != info["source_size"]:
        raise PatchError(
            f"BPS source size mismatch: ROM is {len(source)} bytes, "
            f"patch requires {info['source_size']}")
    if crc32_hex(source) != info["required_crc32"]:
        raise PatchError(
            f"Source ROM checksum mismatch: ROM CRC32 {crc32_hex(source)}, "
            f"patch requires {info['required_crc32']}. Blocked, never force-apply.")
    pos = 4
    _, pos = _read_varint(patch, pos)
    _, pos = _read_varint(patch, pos)
    meta_size, pos = _read_varint(patch, pos)
    pos += meta_size
    end = len(patch) - 12
    target = bytearray()
    source_rel = 0
    target_rel = 0
    while pos < end:
        action, pos = _read_varint(patch, pos)
        length = (action >> 2) + 1
        kind = action & 3
        if kind == 0:  # SourceRead
            start = len(target)
            chunk = source[start:start + length]
            if len(chunk) != length:
                raise PatchError("BPS SourceRead past end of ROM")
            target += chunk
        elif kind == 1:  # TargetRead
            chunk = patch[pos:pos + length]; pos += length
            if len(chunk) != length:
                raise PatchError("BPS TargetRead past end of patch")
            target += chunk
        elif kind == 2:  # SourceCopy
            offset, pos = _read_varint(patch, pos)
            source_rel += (offset >> 1) * (-1 if offset & 1 else 1)
            chunk = source[source_rel:source_rel + length]
            if len(chunk) != length:
                raise PatchError("BPS SourceCopy past end of ROM")
            target += chunk
            source_rel += length
        else:  # TargetCopy
            offset, pos = _read_varint(patch, pos)
            target_rel += (offset >> 1) * (-1 if offset & 1 else 1)
            for _ in range(length):
                if target_rel < 0 or target_rel >= len(target):
                    raise PatchError("BPS TargetCopy out of range")
                target.append(target[target_rel])
                target_rel += 1
    if len(target) != info["target_size"]:
        raise PatchError(f"BPS output size {len(target)} != target {info['target_size']}")
    if crc32_hex(bytes(target)) != info["target_crc32"]:
        raise PatchError("BPS output CRC32 mismatch after applying")
    return bytes(target)

def create_bps_simple(source: bytes, target: bytes) -> bytes:
    """Valid BPS for tests and small internal checks. TargetRead only."""
    out = bytearray(b"BPS1")
    out += _write_varint(len(source))
    out += _write_varint(len(target))
    out += _write_varint(0)
    if target:
        out += _write_varint(((len(target) - 1) << 2) | 1)
        out += target
    out += struct.pack("<II", _crc(source), _crc(target))
    out += struct.pack("<I", _crc(bytes(out)))
    return bytes(out)

# ---------- IPS ----------
def apply_ips(source: bytes, patch: bytes) -> bytes:
    if patch[:5] != b"PATCH":
        raise PatchError("Not an IPS patch")
    target = bytearray(source)
    pos = 5
    truncate = None
    while True:
        if patch[pos:pos + 3] == b"EOF":
            pos += 3
            if pos + 3 <= len(patch):
                truncate = int.from_bytes(patch[pos:pos + 3], "big")
            break
        if pos + 5 > len(patch):
            raise PatchError("Truncated IPS record")
        offset = int.from_bytes(patch[pos:pos + 3], "big"); pos += 3
        size = int.from_bytes(patch[pos:pos + 2], "big"); pos += 2
        if size == 0:  # RLE
            if pos + 3 > len(patch):
                raise PatchError("Truncated IPS RLE record")
            rle_size = int.from_bytes(patch[pos:pos + 2], "big"); pos += 2
            value = patch[pos]; pos += 1
            data = bytes([value]) * rle_size
        else:
            data = patch[pos:pos + size]; pos += size
            if len(data) != size:
                raise PatchError("Truncated IPS data")
        end = offset + len(data)
        if end > len(target):
            target.extend(b"\x00" * (end - len(target)))
        target[offset:end] = data
    if truncate is not None:
        del target[truncate:]
    return bytes(target)

def apply_patch(source: bytes, patch: bytes, patch_name: str = ""):
    name = patch_name.lower()
    if patch[:4] == b"BPS1" or name.endswith(".bps"):
        return apply_bps(source, patch), "BPS"
    if patch[:5] == b"PATCH" or name.endswith(".ips"):
        return apply_ips(source, patch), "IPS"
    raise PatchError("Unknown patch type, expected BPS or IPS")
