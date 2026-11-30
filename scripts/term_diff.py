#!/usr/bin/env python3
"""第 8 站：實錄稿（原作者 實際講嘅字）同錄音稿逐個化學詞、英文詞、數字比對，搵出講法唔同嘅位。

起因（2026-11-27 ep06）：原作者 錄音講「因為冷卻而凝固變成嘅小水珠」，稿寫「凝結」——
化學上錯（水氣變細水點係凝結，唔係凝固），係主線碰啱留意到。字幕跟實際講嘅字，所以化學詞講錯
唔會喺字幕對稿檢查出現；呢個程式專門揾呢類位，交原作者決定（剪走／重錄／畫面補）。

用法：
  python3 term_diff.py <實錄稿.md> <稿包.md> --item 5        # 對稿包第 5 條
  python3 term_diff.py <實錄稿.md> <錄音稿.md>                 # 對單篇錄音稿（成篇當稿）
退出碼：有「實錄有、稿冇」嘅化學詞 → 1（要處理）；否則 0。

比咩：
- 英文詞（CO2、limewater、density、milky…；CO₂ 當 CO2、唔分大細階）
- 數字（阿拉伯數字同中文數字串，例如「七十八」「600」）
- 中文化學詞：下面 GLOSSARY（狀態變化、反應、性質、儀器）；撞到新詞就加入呢個表。
只係搵出唔同，唔判對錯：「實錄有、稿冇」最要緊（可能講錯，例如凝固）；「稿有、實錄冇」通常係冇講到，
照 skill 第 6 站用畫面標籤補。
"""
import re
import sys

GLOSSARY = """
凝結 凝固 冷凝 熔化 熔解 溶解 溶化 蒸發 沸騰 昇華 升華 凝華 液化 汽化 結晶 沉澱 沉底 冰點 熔點 沸點
氣體 液體 固體 水氣 水蒸氣 蒸氣 霧 白霧 乾冰 二氧化碳 一氧化碳 氧氣 氮氣 氫氣 氯氣 石灰水 碳酸鈣 氫氧化鈣
密度 體積 質量 濃度 壓力 溫度 熱 放熱 吸熱 反應 燃燒 爆炸 氧化 還原 腐蝕 中和 酸 鹼 鹽 金屬 非金屬
離子 分子 原子 元素 化合物 混合物 溶液 溶劑 溶質 指示劑 酸鹼度 缺氧 窒息 凍傷 燒傷 有毒 易燃
鈉 鉀 鎂 鈣 鋁 鋅 鐵 銅 銀 金 汞 水銀 氯 碳 氧 氮 氫 硫 磷
""".split()
CN_NUM = "零一二兩三四五六七八九十百千萬億幾半"
# 中英同義：一邊講中文、一邊寫英文唔當唔同（撞到新嘅就加）
EQUIV = {"沉澱": "precipitate", "石灰水": "limewater", "密度": "density", "二氧化碳": "co2", "氧氣": "oxygen",
         "氮氣": "nitrogen", "氫氣": "hydrogen", "鈉": "sodium", "鉀": "potassium", "碳酸鈣": "calcium carbonate",
         "沸點": "boiling point", "腐蝕": "corrosive", "鹼": "alkali", "昇華": "sublimation", "升華": "sublimation", "水銀": "mercury", "汞": "mercury"}


def section_from_pack(md, n):
    m = re.search(rf"^## 第 {n} 條｜.*?$(.*?)(?=^## |\Z)", md, re.S | re.M)
    if not m:
        raise SystemExit(f"稿包搵唔到第 {n} 條")
    body = m.group(1).split("（停三秒）")[0]
    return "\n".join(ln for ln in body.splitlines() if not ln.startswith(">") and not ln.startswith("**"))


def pure_from_record(md):
    m = re.search(r"^## 【純講稿】\s*$(.*?)(?=^## |\Z)", md, re.S | re.M)
    return m.group(1) if m else md


def terms(text):
    t = text.replace("₂", "2").replace("₃", "3")
    eng = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9]*(?:\s?[A-Za-z0-9]+)?", t) if len(w) > 1}
    eng = {re.sub(r"\s+", " ", w) for w in eng}
    nums = set(re.findall(r"\d+(?:\.\d+)?", t)) | {s for s in re.findall(f"[{CN_NUM}]{{2,}}", t) if s not in ("一一",)}
    cn = {g for g in GLOSSARY if g in t}
    return eng, nums, cn


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    rec = pure_from_record(open(sys.argv[1], encoding="utf-8").read())
    src = open(sys.argv[2], encoding="utf-8").read()
    if "--item" in sys.argv:
        src = section_from_pack(src, int(sys.argv[sys.argv.index("--item") + 1]))
    re_, rn, rc = terms(rec)
    se, sn, sc = terms(src)
    # 一個詞包含另一個（例如「白霧」同「霧」）唔當唔同
    def same(x, y):
        return x in y or y in x or EQUIV.get(x, "#") in y or EQUIV.get(y, "#") in x
    def only(a, b):
        return sorted(x for x in a - b if not any(same(x, y) for y in b))
    new_cn, miss_cn = only(rc, sc | se), only(sc, rc | re_)
    new_en, miss_en = only(re_, se | sc), only(se, re_ | rc)
    new_n, miss_n = sorted(rn - sn), sorted(sn - rn)
    print("【實錄有、稿冇】（可能講錯，要原作者決定）")
    print("  化學詞：", "、".join(new_cn) or "冇")
    print("  英文詞：", "、".join(new_en) or "冇")
    print("  數字：  ", "、".join(new_n) or "冇", "（中文數字同阿拉伯數字寫法唔同都會列出，人手對）")
    print("【稿有、實錄冇】（通常係冇講到，用畫面標籤補）")
    print("  化學詞：", "、".join(miss_cn) or "冇")
    print("  英文詞：", "、".join(miss_en) or "冇")
    print("  數字：  ", "、".join(miss_n) or "冇")
    sys.exit(1 if new_cn else 0)


if __name__ == "__main__":
    main()
