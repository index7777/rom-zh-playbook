#!/usr/bin/env python3
"""驗收 A1：檢查工具的輸出格式。
  python acceptance/check_format.py -- python my_check.py bytes --a x.bin --b y.bin
"""
import subprocess, sys


def main():
    if '--' not in sys.argv: sys.exit('用法：python acceptance/check_format.py -- <你的工具指令>')
    cmd = sys.argv[sys.argv.index('--') + 1:]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    lines = [l for l in (r.stdout or '').splitlines() if l.strip()]
    errs = []
    if len(lines) < 2: errs.append('輸出不到兩行')
    else:
        if not (lines[0].startswith('通過：') or lines[0].startswith('不通過：')): errs.append('第一行要以「通過：」或「不通過：」開頭')
        if not lines[1].startswith('下一步：'): errs.append('第二行要以「下一步：」開頭')
        ok_line = lines[0].startswith('通過：')
        if r.returncode not in (0, 1): errs.append(f'結束碼 {r.returncode}（只能是 0 或 1；用法錯是 2）')
        elif (r.returncode == 0) != ok_line: errs.append(f'結束碼 {r.returncode} 和第一行（{"通過" if ok_line else "不通過"}）不一致')
    print('通過：輸出格式符合規格' if not errs else '不通過：' + '；'.join(errs))
    print('下一步：' + ('換一組會不通過的輸入再測一次' if not errs else '照上面修工具的輸出'))
    sys.exit(0 if not errs else 1)


if __name__ == '__main__':
    main()
