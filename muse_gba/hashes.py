import hashlib, zlib, pathlib

def crc32_hex(data: bytes) -> str:
    return format(zlib.crc32(data) & 0xFFFFFFFF, "08x")

def sha1_hex(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_facts(path):
    data = pathlib.Path(path).read_bytes()
    return {
        "name": pathlib.Path(path).name,
        "size": len(data),
        "crc32": crc32_hex(data),
        "sha1": sha1_hex(data),
        "sha256": sha256_hex(data),
    }

class ExactGameError(RuntimeError):
    pass

def require_exact_game(path, expect_sha1: str):
    """Rule 1 gate: edit/playtest the exact game Git-FED gave, or nothing."""
    facts = file_facts(path)
    if facts["sha1"].lower() != expect_sha1.strip().lower():
        raise ExactGameError(
            f"Exact game gate failed for {facts['name']}: "
            f"sha1 {facts['sha1']} != expected {expect_sha1}. "
            "Refusing to substitute another copy, source build, or expansion."
        )
    return facts
