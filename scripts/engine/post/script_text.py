# 共用庫（post/script_text.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 讀稿：由 AI 樣片稿 md 抽【純講稿】（字幕文字正本）同【分段稿】（每級幾多句），切成每級嘅句子。
# 字幕只用呢度讀出嚟嘅字，唔用 Whisper 聽出嚟嘅字。
import re


def _section(md, title):
    m = re.search(r"^## 【" + re.escape(title) + r"】\s*$(.*?)(?=^## |\Z)", md, re.S | re.M)
    if not m:
        raise SystemExit(f"稿入面搵唔到【{title}】")
    return m.group(1)


def load(md_path):
    """return [ [句, 句, ...]（第 0 級）, [...]（第 1 級）, ... ]，同 純講稿 逐句對過。"""
    md = open(md_path, encoding="utf-8").read()
    pure = [ln.strip() for ln in _section(md, "純講稿").splitlines() if ln.strip()]
    table = _section(md, "分段稿")
    levels = []
    for row in table.splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) < 3 or not re.match(r"^\d", cells[0]):
            continue
        lines = [x.strip() for x in cells[2].split("<br>") if x.strip()]
        levels.append(lines)
    flat = [x for lv in levels for x in lv]
    if flat != pure:
        diff = [(i, a, b) for i, (a, b) in enumerate(zip(flat, pure)) if a != b][:5]
        raise SystemExit(f"分段稿同純講稿唔一致（{len(flat)} 對 {len(pure)} 句）：{diff}")
    return levels


def cards(md_path):
    """【分段稿】「畫面頂牌文字」一欄：每級一個（「無」→ None）。份量牌文字以稿為準。"""
    md = open(md_path, encoding="utf-8").read()
    out = []
    for row in _section(md, "分段稿").splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) < 4 or not re.match(r"^\d", cells[0]):
            continue
        out.append(None if cells[3] in ("無", "", "-") else cells[3])
    return out


if __name__ == "__main__":
    import sys
    for i, lv in enumerate(load(sys.argv[1])):
        print(i, "".join(lv))
