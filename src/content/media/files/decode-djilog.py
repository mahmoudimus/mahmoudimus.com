#!/usr/bin/env python3
"""Decrypt DJI Assistant 2 encrypted .log files.

Scheme (recovered by RE of DJILog.framework on 2026-07-13):
  - Each record: [plaintext_len: uint16 LE][cipher_len: uint16 LE][ciphertext]
  - Cipher: AES-256-ECB, no IV. cipher_len = plaintext rounded up to 16 + a 16B trailer.
  - Key: ASCII "asexd12456asdexcvd456987" (24 bytes) padded to 32 with 0x5F ('_').
    (In the binary the key is built obfuscated: ROR8(buf[i], i&7) ^ xorTable[i%17].)

Usage:  python3 decode-djilog.py <file.log> [more.log ...]
        python3 decode-djilog.py --grep ftp,login,upgrade <file.log>
"""
import sys, struct, subprocess

KEY = (b"asexd12456asdexcvd456987" + b"\x5f" * 32)[:32]

def decrypt_ecb(ct: bytes) -> bytes:
    return subprocess.run(
        ["openssl", "enc", "-aes-256-ecb", "-d", "-nopad", "-K", KEY.hex()],
        input=ct, capture_output=True).stdout

def decode_file(path: str):
    data = open(path, "rb").read()
    off, lines = 0, []
    while off + 4 <= len(data):
        plen, clen = struct.unpack_from("<HH", data, off)
        off += 4
        if clen == 0 or off + clen > len(data):
            break
        pt = decrypt_ecb(data[off:off + clen])[:plen]
        lines.append(pt.decode("utf-8", "replace"))
        off += clen
    return lines

def main():
    args = sys.argv[1:]
    grep = None
    if args and args[0] == "--grep":
        grep = [s.lower() for s in args[1].split(",")]
        args = args[2:]
    for path in args:
        for ln in decode_file(path):
            if grep is None or any(g in ln.lower() for g in grep):
                print(ln)

if __name__ == "__main__":
    main()
