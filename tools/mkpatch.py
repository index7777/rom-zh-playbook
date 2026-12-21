#!/usr/bin/env python3
"""產生／套用補丁、修 SNES 標頭檢查碼。只用標準函式庫。

流程：原版 ROM ──（你的產生器寫出）──► 中文版 .sfc ──（這支）──► .ips／.bps ──► 實機驗證

  # 1. 由「原版」與「改好的 .sfc」做補丁（兩種都做，並自動驗證：套回去必須跟 .sfc 逐 byte 相同）
  python tools/mkpatch.py make --orig rom/原版.sfc --mod out/<遊戲>-zh.sfc --ips out/<遊戲>-zh.ips --bps out/<遊戲>-zh.bps

  # 2. 套補丁產生 .sfc（IPS／UPS／BPS 都吃；驗證用的版本就是這樣產生）
  python tools/mkpatch.py apply --orig rom/原版.sfc --patch X.bps --out out/<遊戲>-zh.sfc

  # 3. 查／修標頭檢查碼（改過 ROM 後檢查碼會不對；實機燒錄卡多半不管，但部分模擬器會警告）
  python tools/mkpatch.py checksum --rom X.sfc [--fix]

規則：
- 只有 `make` 的自我驗證通過、開機檢查通過，才拿去實機驗證。
- IPS：不能表達超過 16MB 的位移；改到 0x454F46（恰好是 "EOF"）會自動往前一格避開。BPS：有 CRC 檢查，套錯原版會直接報錯，建議發佈用 BPS。
"""
import argparse, os, sys, zlib


# ---------------------------------------------------------------- 套用（IPS／UPS／BPS）
def _vread(d, p):
    data, shift = 0, 1
    while True:
        x = d[p]; p += 1
        data += (x & 0x7F) * shift
        if x & 0x80: return data, p
        shift <<= 7; data += shift


def apply_patch(rom, patch):
    if patch[:5] == b'PATCH':
        out = bytearray(rom); p = 5
        while patch[p:p + 3] != b'EOF':
            off = int.from_bytes(patch[p:p + 3], 'big'); size = int.from_bytes(patch[p + 3:p + 5], 'big'); p += 5
            if size == 0:
                rl = int.from_bytes(patch[p:p + 2], 'big'); data = patch[p + 2:p + 3] * rl; p += 3
            else:
                data = patch[p:p + size]; p += size
            if off + len(data) > len(out): out += b'\0' * (off + len(data) - len(out))
            out[off:off + len(data)] = data
        if len(patch) >= p + 6: del out[int.from_bytes(patch[p + 3:p + 6], 'big'):]   # 截斷擴充
        return bytes(out), 'IPS'
    if patch[:4] == b'UPS1':
        p = 4; ins, p = _vread(patch, p); outs, p = _vread(patch, p)
        if len(rom) != ins: raise ValueError(f'UPS 要求原始 ROM {ins} bytes，實際 {len(rom)}（ROM 版本或是否帶 512 bytes 檔頭不對）')
        out = bytearray(rom[:outs]) + b'\0' * max(0, outs - len(rom)); o = 0; end = len(patch) - 12
        while p < end:
            skip, p = _vread(patch, p); o += skip
            while True:
                x = patch[p]; p += 1
                if x == 0: break
                if o < outs: out[o] ^= x
                o += 1
            o += 1
        return bytes(out), 'UPS'
    if patch[:4] == b'BPS1':
        p = 4; ss, p = _vread(patch, p); ts, p = _vread(patch, p); ms, p = _vread(patch, p); p += ms
        if len(rom) != ss: raise ValueError(f'BPS 要求原始 ROM {ss} bytes，實際 {len(rom)}（ROM 版本或是否帶 512 bytes 檔頭不對）')
        out = bytearray(ts); o = 0; sr = tr = 0; end = len(patch) - 12
        while p < end:
            d, p = _vread(patch, p); cmd, ln = d & 3, (d >> 2) + 1
            if cmd == 0: out[o:o + ln] = rom[o:o + ln]; o += ln
            elif cmd == 1: out[o:o + ln] = patch[p:p + ln]; p += ln; o += ln
            else:
                v, p = _vread(patch, p); v = (-1 if v & 1 else 1) * (v >> 1)
                if cmd == 2:
                    sr += v; out[o:o + ln] = rom[sr:sr + ln]; sr += ln; o += ln
                else:
                    tr += v
                    for _ in range(ln): out[o] = out[tr]; o += 1; tr += 1
        crc = int.from_bytes(patch[-8:-4], 'little')
        if zlib.crc32(bytes(out)) != crc: raise ValueError('BPS 套用後 CRC 不符（補丁或原始 ROM 不對）')
        return bytes(out), 'BPS'
    raise ValueError('不認得的補丁格式（支援 IPS、UPS、BPS；xdelta 請先用 xdelta3 套好再用 --rom 跑）')


for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except AttributeError: pass


# ---------------------------------------------------------------- IPS
def make_ips(src, dst):
    out = bytearray(b'PATCH'); n = len(dst); i = 0
    if n > 0x1000000: raise ValueError('IPS 不支援超過 16MB 的 ROM，請用 BPS')
    while i < n:
        if i < len(src) and src[i] == dst[i]: i += 1; continue
        j = i
        # 一段連續差異；中間相同的 byte 少於 6 個就併在一起（省記錄數）
        while j < n and j - i < 0xFFFF:
            if j < len(src) and src[j] == dst[j]:
                k = j
                while k < n and k < len(src) and src[k] == dst[k] and k - j < 6: k += 1
                if k - j >= 6 or k >= n: break
                j = k
            else:
                j += 1
        j = min(j, i + 0xFFFF)
        start = i
        if start == 0x454F46: start -= 1        # 位移不能剛好是 "EOF"
        out += start.to_bytes(3, 'big') + (j - start).to_bytes(2, 'big') + dst[start:j]
        i = j
    out += b'EOF'
    if len(dst) < len(src): out += len(dst).to_bytes(3, 'big')   # 截斷
    return bytes(out)


# ---------------------------------------------------------------- BPS（SourceRead／TargetRead 線性版：簡單、正確，檔稍大）
def _venc(n):
    out = bytearray()
    while True:
        x = n & 0x7F; n >>= 7
        if n == 0: out.append(0x80 | x); return bytes(out)
        out.append(x); n -= 1


def make_bps(src, dst):
    out = bytearray(b'BPS1') + _venc(len(src)) + _venc(len(dst)) + _venc(0)
    n = len(dst); i = 0

    def same(k): return k < len(src) and src[k] == dst[k]
    while i < n:
        j = i
        if same(i):
            while j < n and same(j): j += 1
            out += _venc(((j - i - 1) << 2) | 0)          # SourceRead
        else:
            while j < n and not (same(j) and all(same(k) for k in range(j, min(n, j + 4)))): j += 1
            out += _venc(((j - i - 1) << 2) | 1) + dst[i:j]   # TargetRead
        i = j
    out += zlib.crc32(src).to_bytes(4, 'little') + zlib.crc32(dst).to_bytes(4, 'little')
    out += zlib.crc32(bytes(out)).to_bytes(4, 'little')
    return bytes(out)


# ---------------------------------------------------------------- SNES 檢查碼
def header_offset(rom):
    """回傳標頭位移（LoROM 0x7FC0／HiROM 0xFFC0），以「檢查碼＋補數＝0xFFFF」判斷。"""
    best = None
    for off in (0x7FC0, 0xFFC0, 0x40FFC0):
        if off + 0x20 > len(rom): continue
        c = int.from_bytes(rom[off + 0x1E:off + 0x20], 'little'); cc = int.from_bytes(rom[off + 0x1C:off + 0x1E], 'little')
        if c ^ cc == 0xFFFF: return off
        best = best or off
    return best


def calc_checksum(rom):
    """SNES 檢查碼：全部 byte 加總；大小不是 2 的次方時，尾段重複填滿到 2 的次方（例 6MB＝4MB＋2MB×2）。"""
    n = len(rom); p = 1
    while p < n: p <<= 1
    if p == n: return sum(rom) & 0xFFFF
    head = 1
    while head * 2 <= n: head <<= 1          # 最大的 2 次方部分
    tail = rom[head:]
    return (sum(rom[:head]) + sum(tail) * ((p - head) // len(tail))) & 0xFFFF


def fix_checksum(rom):
    rom = bytearray(rom); off = header_offset(rom)
    rom[off + 0x1C:off + 0x20] = b'\xFF\xFF\x00\x00'       # 計算時檢查碼欄位視為 FFFF 0000
    c = calc_checksum(rom)
    rom[off + 0x1C:off + 0x1E] = (c ^ 0xFFFF).to_bytes(2, 'little'); rom[off + 0x1E:off + 0x20] = c.to_bytes(2, 'little')
    return bytes(rom), off, c


# ---------------------------------------------------------------- 指令
def info(name, b): return f'{name}：{len(b):,} bytes，CRC32 {zlib.crc32(b):08X}'


def cmd_make(a):
    src = open(a.orig, 'rb').read(); dst = open(a.mod, 'rb').read()
    if src == dst: sys.exit('不通過：兩個檔完全相同，沒有東西可做補丁')
    print(info('原版', src)); print(info('中文版', dst))
    ok = True
    for kind, path, fn in (('IPS', a.ips, make_ips), ('BPS', a.bps, make_bps)):
        if not path: continue
        try:
            p = fn(src, dst)
        except ValueError as e:
            print(f'{kind}：略過（{e}）'); continue
        os.makedirs(os.path.dirname(os.path.abspath(path)) or '.', exist_ok=True)
        open(path, 'wb').write(p)
        back, _ = apply_patch(src, p)
        good = back == dst; ok &= good
        print(f'{kind}：{path}（{len(p):,} bytes）套回驗證 {"相同" if good else "不同！"}')
    print(('通過' if ok else '不通過') + '：補丁' + ('可用' if ok else '套回後與中文版不同，不要交出去；回報 Claude'))
    if ok: print('下一步：用模擬器開機測試（開機檢查工具規格見 docs/02-tool-spec.md），通過後實機驗證')
    sys.exit(0 if ok else 1)


def cmd_apply(a):
    src = open(a.orig, 'rb').read()
    try:
        out, kind = apply_patch(src, open(a.patch, 'rb').read())
    except (ValueError, IndexError) as e:
        sys.exit(f'不通過：{e}')
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or '.', exist_ok=True)
    open(a.out, 'wb').write(out)
    print(f'通過：{kind} 已套用 → {a.out}'); print(info('結果', out))


def cmd_checksum(a):
    rom = open(a.rom, 'rb').read(); off = header_offset(rom)
    stored = int.from_bytes(rom[off + 0x1E:off + 0x20], 'little')
    tmp = bytearray(rom); tmp[off + 0x1C:off + 0x20] = b'\xFF\xFF\x00\x00'; c = calc_checksum(tmp)
    print(f'標頭位移 {off:#x}；標頭記錄 {stored:04X}，實際計算 {c:04X} → {"相符" if c == stored else "不符"}')
    if a.fix and c != stored:
        new, _, c2 = fix_checksum(rom); open(a.rom, 'wb').write(new); print(f'已修正為 {c2:04X}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('make'); p.add_argument('--orig', required=True); p.add_argument('--mod', required=True); p.add_argument('--ips'); p.add_argument('--bps')
    p = sp.add_parser('apply'); p.add_argument('--orig', required=True); p.add_argument('--patch', required=True); p.add_argument('--out', required=True)
    p = sp.add_parser('checksum'); p.add_argument('--rom', required=True); p.add_argument('--fix', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'make' and not (a.ips or a.bps): sys.exit('make 要給 --ips 或 --bps（或兩個都給）')
    {'make': cmd_make, 'apply': cmd_apply, 'checksum': cmd_checksum}[a.cmd](a)


if __name__ == '__main__':
    main()
