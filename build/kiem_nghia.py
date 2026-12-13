# -------------------------------------------------------
# Kiểm nghĩa ngắn trong bảng từ bằng hai nguồn độc lập, CHỈ để đối chiếu (không đưa vào HTML):
#   (1) ECDICT: nghĩa tiếng Trung đầu tiên (xếp theo độ thông dụng) -> CVDICT -> tiếng Việt
#   (2) Wiktionary tiếng Anh, mục từ tiếng Việt (kaikki.org): đảo ngược "văn phòng = office" -> office ~ văn phòng
# Một từ bị đánh dấu khi nghĩa hiển thị không chứa nghĩa phổ biến theo nguồn nào; "CẢ HAI" = gần như chắc chắn sai.
# python -I build/kiem_nghia.py [--cap 3-6] [--ca-hai]   -> data/_gen/kiem-nghia.tsv
# -------------------------------------------------------
import os, sys, re, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dictlib import ROOT, SRC, load_ecdict
import xephang


def wikt_index():
    """{từ tiếng Anh: [(từ Việt, hạng)]}: hạng 0 = nghĩa đầu tiên của mục Việt dịch đúng từ Anh đó"""
    idx = collections.defaultdict(list)
    for line in open(os.path.join(SRC, "kaikki/kaikki.org-dictionary-Vietnamese.jsonl"), encoding="utf-8"):
        e = json.loads(line)
        vi = e.get("word", "")
        if not vi or e.get("pos") in ("character", "name", "romanization", "symbol"): continue
        for si, sense in enumerate(e.get("senses", [])[:3]):
            for g in sense.get("glosses", [])[:1]:
                g = re.sub(r"\([^)]*\)", "", g)
                for k, part in enumerate(re.split(r"[;,]", g)[:4]):
                    t = part.strip().lower()
                    t = re.sub(r"^(to|a|an|the) ", "", t).strip(" .")
                    if t and len(t.split()) <= 3:
                        idx[t].append((vi.lower(), si + k))
    return idx


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cap = (1, 6)
    if "--cap" in sys.argv:
        a, b = sys.argv[sys.argv.index("--cap") + 1].split("-"); cap = (int(a), int(b))
    both_only = "--ca-hai" in sys.argv
    W = json.load(open(os.path.join(ROOT, "data/_gen/vocab.json"), encoding="utf-8"))["words"]
    MAIN = {l.split("\t")[0] for l in open(os.path.join(ROOT, "data/nghia-chinh.tsv"), encoding="utf-8").read().splitlines()[1:] if "\t" in l}
    SEEN = {l.strip() for l in open(os.path.join(ROOT, "data/nghia-da-soat.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")}
    MAIN |= SEEN
    cv = xephang.load_cvdict()
    ec = load_ecdict([w[0] for w in W])
    wk = wikt_index()
    rows = []
    for w in W:
        word, lv, pos, vi = w[0], w[2], w[3].split(), w[5]
        if not cap[0] <= lv <= cap[1] or " " in word or word in MAIN: continue
        if pos and pos[0] in xephang.CLOSED: continue
        nv = xephang.norm(vi)
        words_vi = set(re.findall(r"\w+(?: \w+)*", nv))
        # (1) ECDICT -> CVDICT
        prefs = [p for p, wt in xephang.pref_vi(ec.get(word.lower()), pos, cv) if wt == 2]
        f1 = bool(prefs) and not any(p in nv for p in prefs) and xephang.score(vi, [(p, 2) for p in prefs]) < 21
        # (2) Wiktionary đảo ngược: các từ Việt có nghĩa đầu = từ Anh này
        cands = sorted({v for v, r in wk.get(word.lower(), []) if r <= 1})
        f2 = bool(cands) and not any(xephang.norm(c) in nv for c in cands)
        if (f1 and f2) or (not both_only and (f1 or f2)):
            rows.append((lv, word, vi[:80], ", ".join(prefs[:3]), ", ".join(cands[:4]), "CẢ HAI" if f1 and f2 else ("ECDICT" if f1 else "Wiktionary")))
    rows.sort()
    os.makedirs(os.path.join(ROOT, "data/_gen"), exist_ok=True)
    open(os.path.join(ROOT, "data/_gen/kiem-nghia.tsv"), "w", encoding="utf-8").write(
        "cap\ttu\tnghia_hien_thi\tphobien_ecdict\tphobien_wiktionary\tnguon\n" + "\n".join("\t".join(map(str, r)) for r in rows))
    print("đánh dấu:", len(rows), collections.Counter(r[5] for r in rows), collections.Counter(r[0] for r in rows))
    for r in rows: print(r)


if __name__ == "__main__":
    main()
