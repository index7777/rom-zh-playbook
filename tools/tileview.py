#!/usr/bin/env python3
"""把一段資料（ROM、解壓後的區塊、WRAM／VRAM 傾印）畫成字形／圖塊圖片（PNG），用來「看」字型在哪、格式是什麼。只用標準函式庫。

  python tools/tileview.py 檔案 --off 0x1000 --len 0x2000 --fmt 1bpp --w 16 --h 16 --cols 32 --out out/font-try.png
  python tools/tileview.py 檔案 --sweep --out out/sweep/       # 同一段資料一次試多種格式，各出一張圖

格式（--fmt）：
  1bpp       每列 ceil(w/8) bytes、由上到下（最常見的字型格式；12×12、16×16、8×8 都是這種）
  1bpp-half  16 點寬：先左 8 欄（h 列各 1 byte）再右 8 欄
  1bpp-col   直向排列（每行 ceil(h/8) bytes、由左到右）
  2bpp       SNES 2bpp 8×8 圖塊（16 bytes／塊），--w／--h 會被當成 8
  4bpp       SNES 4bpp 8×8 圖塊（32 bytes／塊）
看法：字型找對了，圖上會是一格一格清楚的字；格式或寬度錯了，會是斜線、破碎或雜訊。
寬度對但起點差幾個 byte 時字會被切一半 → 調 --off。找到後在卡片寫：位置、格式、每字 bytes、第一個字對應的字碼。
"""
import argparse, os, struct, sys, zlib


def write_png(path, w, h, pix):
    """pix：bytes，每點 1 byte 灰階。"""
    raw = b''.join(b'\0' + pix[y * w:(y + 1) * w] for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    os.makedirs(os.path.dirname(os.path.abspath(path)) or '.', exist_ok=True)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def glyph(data, i, fmt, w, h):
    """回傳 h 列、每列 w 個 0–255 灰階值。"""
    if fmt == '1bpp':
        bpr = (w + 7) // 8; size = bpr * h; g = data[i * size:(i + 1) * size]
        return [[255 if y * bpr + x // 8 < len(g) and g[y * bpr + x // 8] >> (7 - x % 8) & 1 else 0 for x in range(w)] for y in range(h)], size
    if fmt == '1bpp-half':                                   # 先左 8 欄（每列 1 byte，共 h 列）再右 8 欄
        size = 2 * h; g = data[i * size:(i + 1) * size]
        return [[255 if (x >> 3) * h + y < len(g) and g[(x >> 3) * h + y] >> (7 - (x & 7)) & 1 else 0 for x in range(16)] for y in range(h)], size
    if fmt == '1bpp-col':
        bpc = (h + 7) // 8; size = bpc * w; g = data[i * size:(i + 1) * size]
        return [[255 if x * bpc + y // 8 < len(g) and g[x * bpc + y // 8] >> (7 - y % 8) & 1 else 0 for x in range(w)] for y in range(h)], size
    planes = 2 if fmt == '2bpp' else 4; size = 8 * planes; g = data[i * size:(i + 1) * size].ljust(size, b'\0')
    rows = []
    for y in range(8):
        r = []
        for x in range(8):
            v = 0
            for p in range(planes):
                base = (p // 2) * 16 + y * 2 + (p % 2)
                v |= (g[base] >> (7 - x) & 1) << p
            r.append(v * 255 // ((1 << planes) - 1))
        rows.append(r)
    return rows, size


def render(data, fmt, w, h, cols, scale, maxn, out):
    if fmt in ('2bpp', '4bpp'): w = h = 8
    _, size = glyph(data, 0, fmt, w, h)
    n = min(maxn, len(data) // size)
    if n == 0: sys.exit('資料太短')
    rows_n = (n + cols - 1) // cols; cw, ch = w + 1, h + 1
    W, H = cols * cw * scale, rows_n * ch * scale
    pix = bytearray([40]) * (W * H)               # 格線用深灰，方便數格子
    for k in range(n):
        g, _ = glyph(data, k, fmt, w, h); ox, oy = (k % cols) * cw, (k // cols) * ch
        for y in range(h):
            for x in range(w):
                v = g[y][x]
                for sy in range(scale):
                    base = ((oy + y) * scale + sy) * W + (ox + x) * scale
                    pix[base:base + scale] = bytes([v]) * scale
    write_png(out, W, H, bytes(pix))
    return n, size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file'); ap.add_argument('--off', default='0'); ap.add_argument('--len')
    ap.add_argument('--fmt', default='1bpp', choices=['1bpp', '1bpp-col', '1bpp-half', '2bpp', '4bpp']); ap.add_argument('--w', type=int, default=16); ap.add_argument('--h', type=int, default=16)
    ap.add_argument('--cols', type=int, default=32); ap.add_argument('--scale', type=int, default=2); ap.add_argument('--max', type=int, default=1024, help='最多畫幾格')
    ap.add_argument('--sweep', action='store_true', help='一次試多種格式（--out 當資料夾）'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    raw = open(a.file, 'rb').read(); off = int(a.off, 0)
    data = raw[off:off + int(a.len, 0)] if a.len else raw[off:]
    if a.sweep:
        tries = [('1bpp', 8, 8), ('1bpp', 12, 12), ('1bpp', 16, 12), ('1bpp', 16, 16), ('1bpp', 16, 11), ('1bpp-col', 12, 12), ('1bpp-col', 16, 16), ('2bpp', 8, 8), ('4bpp', 8, 8)]
        for fmt, w, h in tries:
            p = os.path.join(a.out, f'{fmt}-{w}x{h}.png'); n, size = render(data, fmt, w, h, a.cols, a.scale, min(a.max, 512), p)
            print(f'{p}：{n} 格，每格 {size} bytes')
        print('下一步：只打開看起來「一格一格是字」的那張；都不像就換 --off 或換資料')
        return
    n, size = render(data, a.fmt, a.w, a.h, a.cols, a.scale, a.max, a.out)
    print(f'{a.out}：{n} 格（{a.fmt} {a.w}×{a.h}，每格 {size} bytes，起點 {off:#x}）')


if __name__ == '__main__':
    main()
