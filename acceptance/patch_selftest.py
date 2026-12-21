#!/usr/bin/env python3
"""驗收 A2：補丁工具自我測試（IPS／BPS 做出來 → 套回去逐 byte 相同）。"""
import os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from mkpatch import make_ips, make_bps, apply_patch  # 換成自己的實作就改這行  # noqa: E402


def cases():
    random.seed(7); a = bytes(random.randrange(256) for _ in range(0x500000))
    b = bytearray(a); b[100:140] = b'Z' * 40; yield '小改動', a, bytes(b)
    b = bytearray(a); b[0x454F46] ^= 1; b[0x454F47] ^= 1; yield '改到 0x454F46（IPS 的 EOF 陷阱）', a, bytes(b)
    yield '擴充 4KB', a, a + bytes(random.randrange(256) for _ in range(4096))
    yield '截斷到 4MB', a, a[:0x400000]


def main():
    bad = 0
    for name, a, b in cases():
        for kind, f in (('IPS', make_ips), ('BPS', make_bps)):
            ok = apply_patch(a, f(a, b))[0] == b; bad += not ok
            print(f'  {kind} {name}：{"相同" if ok else "不同"}')
    print('通過：補丁工具符合規格' if not bad else f'不通過：{bad} 項套回後不同')
    print('下一步：' + ('可以用在正式流程' if not bad else '修補丁產生或套用的邏輯'))
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
