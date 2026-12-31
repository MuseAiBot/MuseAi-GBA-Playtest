import struct, unittest, zlib
from muse_gba.hashes import crc32_hex
from muse_gba.patch import apply_bps, apply_ips, create_bps_simple, PatchError

class TestPatch(unittest.TestCase):
    def test_crc_vector(self):
        self.assertEqual(crc32_hex(b"123456789"), "cbf43926")

    def test_bps_round_trip(self):
        source = bytes(range(256)) * 8
        target = source[:100] + b"DEMOTED" + source[107:] + b"extra"
        patch = create_bps_simple(source, target)
        self.assertEqual(apply_bps(source, patch), target)

    def test_bps_mismatch_blocked(self):
        source = b"A" * 1024
        target = b"B" * 1024
        patch = create_bps_simple(source, target)
        with self.assertRaises(PatchError):
            apply_bps(b"C" * 1024, patch)

    def test_ips_normal_rle_expand(self):
        source = bytearray(b"\x00" * 16)
        patch = bytearray(b"PATCH")
        patch += (2).to_bytes(3, "big") + (3).to_bytes(2, "big") + b"ABC"
        patch += (8).to_bytes(3, "big") + (0).to_bytes(2, "big")
        patch += (4).to_bytes(2, "big") + b"Z"
        patch += (20).to_bytes(3, "big") + (2).to_bytes(2, "big") + b"HI"
        patch += b"EOF"
        out = apply_ips(bytes(source), bytes(patch))
        self.assertEqual(out[2:5], b"ABC")
        self.assertEqual(out[8:12], b"ZZZZ")
        self.assertEqual(out[20:22], b"HI")
        self.assertEqual(len(out), 22)

if __name__ == "__main__":
    unittest.main()
