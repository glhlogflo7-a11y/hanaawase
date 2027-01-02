#!/usr/bin/env python3
"""公開の前の自動チェック。使い方: python3 tools/check.py [ゲーム名 ...]
ゲーム名: hana hiragana ocean piano offline crane（なし＝全部）。  --no-browser で画面のチェックを飛ばす（未確認になる）。
終わりの番号: 0=不合格なし / 1=不合格あり（公開しない）。「未確認」は合格ではない。
"""
import functools, http.server, json, os, re, shutil, subprocess, sys, threading, urllib.parse
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.environ.get("CHECK_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
JST = timezone(timedelta(hours=9))
V = r"(\d{4}-\d{2})"
# 名前: (進行表の見出し, ファイル, 画面の版番号の書き方)
GAMES = {
    "hana": ("花合わせ2026", "index.html", r'id="verStamp">版 ' + V),
    "hiragana": ("ひらがなランド", "index.html", r'VERSION\s*=\s*["\']' + V),
    "ocean": ("OCEAN RUSH 3D", "ocean-rush/index.html", r'VERSION\s*=\s*["\']' + V),
    "piano": ("ぽろんピアノ", "index.html", r'VERSION\s*=\s*["\']' + V),
    "crane": ("クレーンゲーム", "1231/index.html", r'VERSION\s*=\s*["\']' + V),
    "offline": ("オフラインAI", "offline-ai/index.html", r'VER\s*=\s*["\']' + V),
}
# ひらがなランド（1218-31 から）は hiragana-land、ぽろんピアノ（1230-07 から）は poron-piano、クレーンゲームは crane-game という別のリポジトリ。となりのフォルダにあるものを見る（ない時は「未確認」）
OTHER = {"hiragana": os.path.abspath(os.environ.get("HIRAGANA_ROOT") or os.path.join(ROOT, "..", "hiragana-land")),
         "piano": os.path.abspath(os.environ.get("PIANO_ROOT") or os.path.join(ROOT, "..", "poron-piano")),
         "crane": os.path.abspath(os.environ.get("CRANE_ROOT") or os.path.join(ROOT, "..", "crane-game"))}
# クレーンゲーム: 最初のページ（直下の index.html）は 360/ へ移るだけ。前の版 1231-01 は 1231/、進行表では「前の版」の行
OLD_LINE = {"crane"}
# クレーンゲームの試作（crane-game の 3d/ と 360/）。版の書き方は「3D試作-01」「360試作-01」
TRIALS = (("クレーンゲーム 3D試作", "3d/index.html", "3D試作"), ("クレーンゲーム 360試作", "360/index.html", "360試作"))
WIDTHS = (300, 360, 412)
KEEP = set()  # オーナーが「残す」と決めた確認用フォルダだけ書く 例: "ocean-rush/check"
results = []


def add(state, what, note=""):
    results.append(state)
    print(f"[{state}] {what}" + (f" … {note}" if note else ""), flush=True)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def root_of(n):
    return OTHER.get(n, ROOT)


def check_versions(names, status):
    pages = {}
    for n in names:
        title, path, pat = GAMES[n]
        try:
            with open(os.path.join(root_of(n), path), encoding="utf-8") as f:
                m = re.search(pat, f.read())
        except OSError as e:
            if n in OTHER:
                add("未確認", f"{title}: 別のリポジトリが手元にない", root_of(n))
            else:
                add("不合格", f"{title}: ファイルを読めない", str(e))
            continue
        sec = re.search(r"^## " + re.escape(title) + r".*?(?=^## |\Z)", status, re.S | re.M)
        s = re.search("^- " + ("前の版" if n in OLD_LINE else "最新版") + r":[^\n]*?\*\*" + V + r"\*\*(?:（(\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}))?", sec.group(0), re.M) if sec else None
        if not m or not s:
            add("不合格", f"{title}: 版番号を見つけられない", f"画面={'あり' if m else 'なし'} 進行表={'あり' if s else 'なし'}")
            continue
        same = m.group(1) == s.group(1)
        add("合格" if same else "不合格", f"{title}: 版番号", f"画面 {m.group(1)} / 進行表 {s.group(1)}")
        if s.group(2):
            pages[title] = parse(s.group(2))
    return pages


def check_crane_top(names):
    """クレーンゲーム: 最初のページが 360/ へ移るか、前の版（1231/）の中身が、はじめに公開した物と同じか"""
    root = root_of("crane")
    if "crane" not in names or not os.path.exists(os.path.join(root, "360", "index.html")):
        return
    with open(os.path.join(root, "index.html"), encoding="utf-8") as f:
        page = f.read()
    ok = "location.replace('360/'" in page and 'href="360/"' in page
    add("合格" if ok else "不合格", "クレーンゲーム: 最初のページから 360度の版へ移る")
    git = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, text=True)
    first = git("ls-tree", "56482aa")
    if first.returncode:
        add("未確認", "クレーンゲーム: 前の版（1231/）の中身", "前の版の記録（git）が手元にない")
        return
    want = {l.split("\t")[1]: l.split()[2] for l in first.stdout.splitlines() if re.search(r"\.(html|webp|jpg)$", l)}
    bad = [n for n, h in want.items() if git("hash-object", "--", os.path.join(root, "1231", n)).stdout.strip() != h]
    add("不合格" if bad else "合格", "クレーンゲーム: 前の版（1231/）の中身が変わっていない", "、".join(bad) if bad else f"{len(want)}こ")


def check_trial(names, status, title, path, mark):
    full = os.path.join(root_of("crane"), path)
    if "crane" not in names:
        return
    if not os.path.exists(full):
        add("未確認", f"{title}: 手元にない", full)
        return
    page = open(full, encoding="utf-8").read()
    m = re.search(r"VERSION\s*=\s*[\"'](" + mark + r"-\d{2})[\"']", page)
    s = re.search(r"^- " + mark + r": \*\*(" + mark + r"-\d{2})\*\*", status, re.M)
    same = bool(m and s) and m.group(1) == s.group(1)
    add("合格" if same else "不合格", f"{title}: 版番号", f"画面 {m.group(1) if m else 'なし'} / 進行表 {s.group(1) if s else 'なし'}")
    used = set(re.findall(r"[\w-]+\.(?:webp|jpg|png|js)\b", page))
    lost = sorted(u for u in used if re.search(r"-\d{2}\.", u) and not os.path.exists(os.path.join(os.path.dirname(full), u)))
    add("不合格" if lost else "合格", f"{title}: 使う絵とファイルが全部ある", "、".join(lost) if lost else f"{len(used)}こ")
    if "version.json" in page:
        check_auto_update(title, os.path.dirname(full), m.group(1) if m else "なし")


def check_auto_update(title, folder, shown):
    """自動で新しい版に切りかえるページ: version.json が画面と同じ番号か、同じ名前のまま中身をかえたファイルがないか"""
    try:
        with open(os.path.join(folder, "version.json"), encoding="utf-8") as f:
            num = json.load(f).get("version")
    except (OSError, ValueError, AttributeError) as e:
        num = f"読めない（{type(e).__name__}）"
    add("合格" if num == shown else "不合格", f"{title}: version.json と画面の版番号が同じ", f"version.json {num} / 画面 {shown}")
    skip = [":(exclude)index.html", ":(exclude)version.json"]
    try:
        old = subprocess.run(["git", "log", "--format=", "--name-only", "--diff-filter=M", "--", "."] + skip, cwd=folder, capture_output=True, text=True, check=True).stdout
        now = subprocess.run(["git", "diff", "HEAD", "--name-only", "--diff-filter=M", "--", "."] + skip, cwd=folder, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        add("未確認", f"{title}: 同じ名前のまま中身をかえたファイル", str(e)[:120])
        return
    bad = sorted(set((old + now).split()))
    add("不合格" if bad else "合格", f"{title}: 同じ名前のまま中身をかえたファイルがない（学27）", "、".join(bad))


def parse(t):
    return datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=JST)


def check_status(status, now):
    m = re.search(r"^- 最終更新: (\d{4}-\d{2}-\d{2} \d{1,2}:\d{2})", status, re.M)
    dates = [parse(d) for d in re.findall(r"^- 最新版:[^\n]*?（(\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}) JST", status, re.M)]
    if not m or not dates:
        add("不合格", "進行表: 「最終更新」か公開日時を読めない")
    else:
        last, newest = parse(m.group(1)), max(dates)
        if last < newest:
            add("不合格", "進行表: 「最終更新」が古い", f"最終更新 {last:%m-%d %H:%M} / 一番新しい公開 {newest:%m-%d %H:%M}")
        elif last > now + timedelta(minutes=10):
            add("不合格", "進行表: 「最終更新」が未来の時刻", f"{last:%m-%d %H:%M}")
        else:
            add("合格", "進行表: 「最終更新」", f"{last:%m-%d %H:%M}")
    w = re.search(r"^- 作業中: (.+)$", status, re.M)
    if not w:
        add("不合格", "進行表: 「作業中」の行がない")
    elif w.group(1).strip().startswith("なし"):
        add("合格", "進行表: 作業中の印", "なし")
    else:
        t = re.search(r"\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}", w.group(1))
        old = bool(t) and now - parse(t.group(0)) > timedelta(hours=3)
        note = w.group(1).strip() + ("（3時間以上。消し忘れかオーナーに聞く）" if old or not t else "")
        add("不合格", "進行表: 作業中の印が残っている（自分の印なら外してから公開）", note)


def check_asset_names(names):
    """ひらがなランド: 絵・字の形の中身を、同じ名前のまま変えていないか（変えると、しまい場所の古い絵が新しい画面にまざる。LESSONS 学27）"""
    if "hiragana" not in names:
        return
    root, base = root_of("hiragana"), "a8b8138"  # 1218-33。これより後の変えかたを見る
    git = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, text=True)
    if git("cat-file", "-e", base + "^{commit}").returncode:
        add("未確認", "ひらがなランド: 同じ名前で中身がちがう絵", "前の版の記録（git）が手元にない")
        return
    out = git("log", "--no-renames", "--diff-filter=M", "--name-only", "--format=", base + "..HEAD", "--", "img", "fonts").stdout
    out += git("diff", "--no-renames", "--diff-filter=M", "--name-only", "HEAD", "--", "img", "fonts").stdout
    bad = sorted(set(out.split()))
    add("不合格" if bad else "合格", "ひらがなランド: 同じ名前で中身がちがう絵", "、".join(bad) + "（新しいファイル名にする）" if bad else "なし")
    page, sw = open(os.path.join(root, "index.html"), encoding="utf-8").read(), open(os.path.join(root, "sw.js"), encoding="utf-8").read()
    used = set(re.findall(r"(?:img|fonts)/[\w.-]+\.(?:webp|png|jpg|svg|woff2)", page))
    lost = sorted(u for u in used if not os.path.exists(os.path.join(root, u)) or f'"./{u}"' not in sw)
    if "caches.match(" in sw:
        lost.append("sw.js の caches.match（全部の版の しまい場所を見てしまう）")
    add("不合格" if lost else "合格", "ひらがなランド: 使う絵が全部 sw.js にある", "、".join(lost) if lost else f"{len(used)}こ")


def check_hana_sw():
    """花合わせ: sw.js の版と印が index.html と合っているか（ずれたまま公開すると、遊ぶ人のスマホが古い版のままになる）"""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "hana_sw.py"), "--check"], capture_output=True, text=True)
    add("不合格" if r.returncode else "合格", "花合わせ: sw.js が今の index.html の版を指している", (r.stdout or r.stderr).strip().splitlines()[-1] + ("（python3 tools/hana_sw.py を動かす）" if r.returncode else ""))


def check_leftovers():
    bad = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "node_modules", "backup")]
        rel = os.path.relpath(d, ROOT).replace(os.sep, "/")
        for x in list(dirs):
            p = x if rel == "." else f"{rel}/{x}"
            if re.match(r"(check|tmp|temp)\d*$", x, re.I) and p not in KEEP:
                bad.append(p + "/")
        for x in files:
            p = x if rel == "." else f"{rel}/{x}"
            if re.match(r"(check|tmp|temp)[\w-]*\.html?$", x, re.I) and p not in KEEP:
                bad.append(p)
    add("不合格" if bad else "合格", "確認用ページの残り", "、".join(bad) + "（消す前に中身と、ほかに保存があるかを見る）" if bad else "なし")


def chrome():
    for c in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(c):
            return shutil.which(c)
    return None


def check_browser(names):
    label = "画面（はみ出し・JSエラー・欠けた絵）"
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        add("未確認", label, "playwright がない")
        return

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    names = [n for n in names if os.path.exists(os.path.join(root_of(n), GAMES[n][1]))]  # 手元にない物は check_versions で「未確認」にした
    srvs, bases = [], {}
    for d in {root_of(n) for n in names}:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=d))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        srvs.append(srv)
        bases[d] = f"http://127.0.0.1:{srv.server_port}/"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=chrome(), args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            for n in names:
                title, path, _ = GAMES[n]
                for w in WIDTHS:
                    try:
                        one_page(b, bases[root_of(n)], path, title, w)
                    except Exception as e:  # 1つの失敗で全体を止めない
                        add("不合格", f"{title} 幅{w}: 開けない", str(e).splitlines()[0][:150])
                for t_title, t_path, _ in TRIALS if n == "crane" else ():
                    if not os.path.exists(os.path.join(root_of(n), t_path)):
                        continue
                    for w in WIDTHS:
                        try:
                            one_page(b, bases[root_of(n)], t_path, t_title, w)
                        except Exception as e:
                            add("不合格", f"{t_title} 幅{w}: 開けない", str(e).splitlines()[0][:150])
            b.close()
    except Exception as e:
        add("未確認", label, "ブラウザを動かせない: " + str(e).splitlines()[0][:150])
    finally:
        for srv in srvs:
            srv.shutdown()


def one_page(b, base, path, title, w):
    c = b.new_context(viewport={"width": w, "height": 700}, is_mobile=True, has_touch=True, service_workers="block")
    try:
        g = c.new_page()
        errs, miss = [], []
        g.on("pageerror", lambda e: errs.append(str(e).splitlines()[0][:120] if str(e) else "中身のないエラー"))
        g.on("response", lambda r: miss.append(urllib.parse.unquote(r.url[len(base):])) if r.status >= 400 and r.url.startswith(base) and not r.url.endswith("favicon.ico") else None)
        g.goto(base + os.path.dirname(path) + ("/" if os.path.dirname(path) else ""), wait_until="load", timeout=60000)
        g.wait_for_timeout(3500)
        r = g.evaluate("""w=>{
          const over=Math.max(document.documentElement.scrollWidth,document.body.scrollWidth)-Math.max(w,window.innerWidth); /* 1218-29: 画面に合わせて大きさを変える版は 中の はばが w と ちがう */
          const img=[...document.images].filter(i=>i.getAttribute('src')&&i.complete&&!i.naturalWidth).length;
          return {over,img};}""", w)
        bad = []
        if r["over"] > 1:
            bad.append(f"横に{r['over']}pxはみ出し")
        if errs:
            bad.append(f"JSエラー{len(errs)}件: {errs[0]}")
        if miss:
            bad.append("読めないファイル: " + "、".join(miss[:3]))
        if r["img"]:
            bad.append(f"欠けた絵{r['img']}枚")
        add("不合格" if bad else "合格", f"{title} 幅{w}: 最初の画面", " / ".join(bad))
    finally:
        c.close()


def main():
    args = [a for a in sys.argv[1:] if a != "--no-browser"]
    unknown = [a for a in args if a not in GAMES]
    if unknown:
        print("知らない名前:", " ".join(unknown), "／ 使える名前:", " ".join(GAMES))
        return 1
    names = args or list(GAMES)
    try:
        status = read("STATUS.md")
    except OSError as e:
        print("[不合格] STATUS.md を読めない", e)
        return 1
    check_versions(names, status)
    check_crane_top(names)
    for t in TRIALS:
        check_trial(names, status, *t)
    check_status(status, datetime.now(JST))
    check_hana_sw()
    check_asset_names(names)
    check_leftovers()
    if "--no-browser" in sys.argv:
        add("未確認", "画面のチェック", "飛ばした")
    else:
        check_browser(names)
    add("対象外", "麻雀天国（別の置き場所・版番号なし）")
    add("未確認", "スマホ実機の見た目・音・遊びごこち・最初の画面より先")
    n = results.count
    print(f"\n結果: 合格 {n('合格')} ／ 不合格 {n('不合格')} ／ 未確認 {n('未確認')} ／ 対象外 {n('対象外')}")
    print("→ 公開しないで、不合格を直してください。" if n("不合格") else "→ 自動チェックで不合格はありません（未確認は残っています）。")
    return 1 if n("不合格") else 0


if __name__ == "__main__":
    sys.exit(main())
