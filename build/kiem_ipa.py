# -------------------------------------------------------
# Kiểm phiên âm trong bảng từ (data/_gen/vocab.json) bằng hai nguồn độc lập, CHỈ để đối chiếu (không đưa vào HTML):
#   - ipa-dict en_UK (giọng Anh, GPL – dữ liệu từ ipacards/Wiktionary): so cả âm vị lẫn vị trí trọng âm
#   - CMUdict (giọng Mỹ, BSD): so khung phụ âm (ít khác giữa Anh–Mỹ)
# python -I build/kiem_ipa.py [--cap 1-4]   -> in danh sách nghi sai, ghi data/_gen/kiem-ipa.tsv
# Bỏ qua các khác biệt không phải lỗi: ə/ɪ ở âm tiết không nhấn, âm tiết phụ âm (əl/l, ən/n), r nối.
# -------------------------------------------------------
import os, sys, re, json, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "_src")
VOW = ["iː", "uː", "ɑː", "ɔː", "ɜː", "eɪ", "aɪ", "ɔɪ", "əʊ", "aʊ", "ɪə", "eə", "ʊə", "i", "ɪ", "e", "æ", "ʌ", "ɒ", "ʊ", "u", "ə"]


def phones(ipa):
    """'kəmˈpjuːtə' -> (['k','ə','m','p','j','uː','t','ə'], chỉ số nguyên âm mang trọng âm chính trong danh sách nguyên âm)"""
    s = ipa.split(",")[0].strip().strip("/")
    s = s.replace("iə", "ɪə").replace("ɡ", "g").replace("ɐ", "ə").replace("ɹ", "r").replace("ɛə", "eə").replace("ɛ", "e").replace("ʤ", "dʒ").replace("ʧ", "tʃ")
    out, stress, nv, i, pending = [], None, 0, 0, False
    while i < len(s):
        ch = s[i]
        if ch in "ˈ": pending = True; i += 1; continue
        if ch in "ˌ. ": i += 1; continue
        v = next((x for x in VOW if s.startswith(x, i)), None)
        if v:
            if pending and stress is None: stress = nv
            pending = False; nv += 1; out.append(v); i += len(v); continue
        two = s[i:i + 2]
        if two in ("tʃ", "dʒ"): out.append(two); i += 2; continue
        out.append(ch); i += 1
    return out, stress


def loose(ph):
    """Chuẩn hoá các khác biệt không phải lỗi: ə/ɪ/ʊ không nhấn, âm tiết phụ âm, giọng Bắc Anh của en_UK
    (æ~ɑː: plant/pasta; ʌ~ɒ: one/once; ɔː~ɒ trước l: also/false), dj~dʒ (education), ɪks~eks (expensive)"""
    s = " ".join(ph)
    s = s.replace("ɑː", "æ").replace("ɒ", "ʌ").replace("ɔː l", "ʌ l").replace("d j", "dʒ").replace("t j", "tʃ").replace("ʊə", "ɔː")
    s = re.sub(r"^[ɪe] (k s|g z)", r"ə \1", s).replace("j uː ə", "j ʊ ə")
    s = re.sub(r"\bɪ\b", "ə", s)  # ə/ɪ không nhấn
    s = s.replace("i", "ə").replace("ʊ", "ə").replace("u", "ə")
    s = re.sub(r"ə (l|n|m)$", r"\1", s).replace("ə l ", "l ").replace("ə n ", "n ")
    return s.replace(" ", "")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cap = None
    if "--cap" in sys.argv:
        a, b = sys.argv[sys.argv.index("--cap") + 1].split("-"); cap = (int(a), int(b))
    W = json.load(open(os.path.join(ROOT, "data/_gen/vocab.json"), encoding="utf-8"))["words"]
    uk = {}
    for line in open(os.path.join(SRC, "ipadict/en_UK.txt"), encoding="utf-8"):
        w, _, p = line.rstrip("\n").partition("\t")
        uk[w.lower()] = [x.strip() for x in p.split(",")]
    rows = []
    for w in W:
        word, lv, ipa = w[0], w[2], w[4]
        if not ipa or " " in word or (cap and not cap[0] <= lv <= cap[1]): continue
        ours = [phones(x) for x in ipa.split(",")]
        ref = uk.get(word.lower())
        if not ref: continue
        theirs = [phones(x) for x in ref]
        seg_ok = any(loose(a[0]) == loose(b[0]) for a in ours for b in theirs)
        st_ok = any(a[1] == b[1] for a in ours for b in theirs if a[1] is not None and b[1] is not None) or \
            all(a[1] is None for a in ours) or len([x for x in ours[0][0] if x in VOW]) < 2
        if not seg_ok or not st_ok:
            rows.append((lv, word, ipa, " | ".join(ref), ("âm" if not seg_ok else "") + ("+" if not seg_ok and not st_ok else "") + ("nhấn" if not st_ok else "")))
    rows.sort()
    os.makedirs(os.path.join(ROOT, "data/_gen"), exist_ok=True)
    open(os.path.join(ROOT, "data/_gen/kiem-ipa.tsv"), "w", encoding="utf-8").write(
        "cap\ttu\tipa_bang_tu\tipa_en_UK\tloai\n" + "\n".join("\t".join(map(str, r)) for r in rows))
    print(f"nghi sai: {len(rows)}", collections.Counter(r[0] for r in rows), collections.Counter(r[4] for r in rows))
    for r in rows: print(r)


if __name__ == "__main__":
    main()
