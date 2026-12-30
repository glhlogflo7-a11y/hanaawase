#!/usr/bin/env python3
"""花合わせ: index.html の版番号と中身の印（HASH）を sw.js に書く。index.html を変えたら、公開の前に必ず動かす。
使い方: python3 tools/hana_sw.py          … sw.js を書きかえる
        python3 tools/hana_sw.py --check  … 合っているか見るだけ（終わりの番号 0=合っている / 1=ずれている）
"""
import hashlib, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def want():
    data = open(os.path.join(ROOT, "index.html"), "rb").read()
    ver = re.search(rb'id="verStamp">\xe7\x89\x88 (\d{4}-\d{2})', data).group(1).decode()
    return ver, hashlib.sha256(data).hexdigest()[:16]


def now():
    m = re.search(r'const VER="([^"]*)",HASH="([^"]*)";', open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read())
    return (m.group(1), m.group(2)) if m else ("なし", "なし")


if __name__ == "__main__":
    w, n = want(), now()
    if "--check" not in sys.argv and w != n:
        p = os.path.join(ROOT, "sw.js")
        s = open(p, encoding="utf-8").read()
        s, k = re.subn(r'const VER="[^"]*",HASH="[^"]*";', f'const VER="{w[0]}",HASH="{w[1]}";', s)
        assert k == 1, "sw.js に VER と HASH の行がない"
        open(p, "w", encoding="utf-8").write(s)
        n = now()
    print("index.html", *w, "/ sw.js", *n, "→", "合っている" if w == n else "ずれている")
    sys.exit(0 if w == n else 1)
