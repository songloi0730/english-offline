# Ghép dữ liệu + template -> dist/HocTiengAnh-v1.0.YYMMDD.html
# python -I build/build.py           (cần data/_gen/vocab.json từ build_vocab.py)
# python -I build/build.py --check   (chỉ kiểm tra cú pháp nội dung tự soạn)
import os, sys, re, csv, json, bz2, glob, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dictlib import ROOT, SRC, load_ovdp, parse_ovdp, short_meaning, load_ecdict, parse_exchange, modern_ipa, xref_target

DATA = os.path.join(ROOT, "data")
LVN = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
TOK = re.compile(r"[A-Za-zÀ-ÿ]+(?:['’][A-Za-zÀ-ÿ]+)*")
errors = []


def err(msg):
    errors.append(msg)


# ---------------- Nội dung tự soạn ----------------
def read_tsv(name):
    out = []
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for n, line in enumerate(f, 2):
            if not line.strip() or line.startswith("#"): continue
            c = line.rstrip("\n").split("\t")
            if len(c) < len(head): c += [""] * (len(head) - len(c))  # cột cuối để trống
            if len(c) != len(head): err(f"{name}:{n}: {len(c)} cột (cần {len(head)})"); continue
            out.append(c)
    return out


def load_grammar():
    g = []
    for c in read_tsv("ngu-phap.tsv"):
        if c[0] not in LVN: err("ngu-phap.tsv: cấp lạ " + c[0]); continue
        g.append([LVN[c[0]]] + c[1:])
    return g


def load_phrases():
    return read_tsv("mau-cau-xuong.tsv")


def load_readings():
    out = []
    for path in sorted(glob.glob(os.path.join(DATA, "bai-doc", "*.txt"))):
        lv = LVN[os.path.basename(path)[:2].upper()]
        text = open(path, encoding="utf-8").read()
        for block in re.split(r"^@@ ", text, flags=re.M)[1:]:
            head, _, body = block.partition("\n")
            t, _, tv = head.partition("|")
            en, sep, vi = body.partition("\n==\n")
            if not sep: err(f"{path}: bài '{t.strip()}' thiếu dòng ==")
            en = [x.strip() for x in en.strip().split("\n") if x.strip()]
            vi = [x.strip() for x in vi.strip().split("\n") if x.strip()]
            if len(en) != len(vi): err(f"{os.path.basename(path)}: '{t.strip()}' {len(en)} đoạn Anh ≠ {len(vi)} đoạn Việt")
            out.append({"l": lv, "t": t.strip(), "tv": tv.strip(), "en": en, "vi": vi})
    return out


def load_exams():
    exams = []
    for path in sorted(glob.glob(os.path.join(DATA, "de-luyen", "*.txt"))):
        ex = sec = grp = None
        for n, line in enumerate(open(path, encoding="utf-8"), 1):
            line = line.rstrip("\n")
            where = f"{os.path.basename(path)}:{n}"
            if not line.strip(): continue
            if line.startswith("### "):
                ex = {"t": line[4:].strip(), "s": []}; exams.append(ex); sec = grp = None
            elif line.startswith("S: "):
                sec = {"n": line[3:].strip(), "g": []}; ex["s"].append(sec); grp = None
            elif line.startswith("P: "):
                grp = {"p": line[3:].strip(), "q": []}; sec["g"].append(grp)
            elif line.startswith("Q: "):
                if sec is None: err(where + ": câu hỏi ngoài phần S:"); continue
                if grp is None: grp = {"p": "", "q": []}; sec["g"].append(grp)
                body, sep, rest = line[3:].rpartition(" => ")
                if not sep: err(where + ": thiếu ' => '"); continue
                letter, _, expl = rest.partition("//")
                parts = [x.strip() for x in body.split(" | ")]
                q, opts = parts[0], parts[1:]
                a = "ABCD".find(letter.strip())
                if len(opts) not in (3, 4): err(f"{where}: {len(opts)} phương án")
                if a < 0 or a >= len(opts): err(f"{where}: đáp án '{letter.strip()}' không hợp lệ")
                if len(set(opts)) != len(opts): err(where + ": phương án trùng")
                grp["q"].append({"q": q, "o": opts, "a": a, "e": expl.strip()})
            else:
                err(where + ": dòng không hiểu: " + line[:40])
    return exams


def load_families():
    """Họ từ: [[động từ…], [danh từ…], [tính từ…], [trạng từ…], ghi chú]"""
    out = []
    for c in read_tsv("ho-tu.tsv"):
        slots = [[w.strip() for w in x.split("/") if w.strip() and w.strip() != "-"] for x in c[:4]]
        if sum(len(x) for x in slots) < 2: err("ho-tu.tsv: họ từ quá ít dạng: " + c[0])
        out.append(slots + [c[4]])
    return out


def load_wordform_quiz():
    """Câu luyện từ loại: [phần, câu, [đáp án đúng, nhiễu…], giải thích]"""
    out, sec = [], ""
    for n, line in enumerate(open(os.path.join(DATA, "luyen-tu-loai.txt"), encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("# "): continue
        if line.startswith("## "): sec = line[3:]; continue
        body, _, expl = line.partition(" // ")
        parts = [x.strip() for x in body.split(" | ")]
        if len(parts) != 5 or "-------" not in parts[0]: err(f"luyen-tu-loai.txt:{n}: cần 'câu ------- | đúng | nhiễu | nhiễu | nhiễu'"); continue
        if len(set(parts[1:])) != 4: err(f"luyen-tu-loai.txt:{n}: phương án trùng")
        out.append([sec, parts[0], parts[1:], expl.strip()])
    return out


def load_roots(form_of, words):
    """Tiền tố / hậu tố / gốc: [hiển thị, nhóm, nghĩa Việt, mẹo, [ví dụ]]; ví dụ = ví dụ ECDICT có trong bảng từ + ví dụ tự thêm"""
    R = json.load(open(os.path.join(SRC, "ecdict/wordroot.txt"), encoding="utf-8"))
    out = []
    for c in read_tsv("goc-tu.tsv"):
        key, extra = c[0], [x.strip() for x in c[4].split(",") if x.strip()]
        src = [e for e in R.get(key, {}).get("example", []) if e.lower() in form_of and words[form_of[e.lower()]][0].lower() == e.lower()]
        src.sort(key=lambda e: (words[form_of[e.lower()]][2] or 9))
        exs = list(dict.fromkeys(extra + src))[:14]
        show = ", ".join(re.sub(r"(?<=[a-z-])\d$", "", k.strip()) for k in key.split(","))
        out.append([show, c[1], c[2], c[3], exs])
    return out


def unbracket(s):
    """'depends [on/upon] the…' -> 'depends on the…' (lấy đáp án đầu)"""
    return re.sub(r"\[([^/\]]+)[^\]]*\]", lambda m: m.group(1), s)


def load_preps():
    out = []
    for c in read_tsv("gioi-tu.tsv"):
        if len(re.findall(r"\[[^\]]+\]", c[3])) != 1: err("gioi-tu.tsv: cần đúng một [đáp án]: " + c[1])
        out.append(c)
    return out


def load_pron():
    """Phát âm: bảng âm, cặp âm, bài học (cú pháp ở đầu data/phat-am/bai-hoc.txt), từ hay đọc sai"""
    lessons, cur = [], None
    for n, line in enumerate(open(os.path.join(DATA, "phat-am", "bai-hoc.txt"), encoding="utf-8"), 1):
        line = line.rstrip()
        if not line or line.startswith("# "): continue
        if line.startswith("## "):
            t, _, g = line[3:].partition("|"); cur = {"t": t.strip(), "g": g.strip(), "b": []}; lessons.append(cur); continue
        if cur is None: err(f"bai-hoc.txt:{n}: nội dung trước tiêu đề"); continue
        if line.startswith("> "):
            en, _, note = line[2:].partition(" | "); cur["b"].append(["x", en.strip(), note.strip()])
        elif line.startswith("- "): cur["b"].append(["l", line[2:].strip()])
        else: cur["b"].append(["p", line.strip()])
    return {"am": read_tsv("phat-am/am.tsv"), "pairs": read_tsv("phat-am/cap-am.tsv"),
            "lessons": lessons, "wrong": read_tsv("phat-am/tu-hay-sai.tsv")}


def load_mistakes():
    """data/loi-hay-mac.txt -> [nhóm, câu sai, câu đúng, dịch, giải thích] (cú pháp ở đầu file)"""
    out, grp = [], ""
    for n, line in enumerate(open(os.path.join(DATA, "loi-hay-mac.txt"), encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("# "): continue
        if line.startswith("## "): grp = line[3:].strip(); continue
        if not line.startswith("- ") or not grp: err(f"loi-hay-mac.txt:{n}: dòng lạ"); continue
        c = [x.strip() for x in line[2:].split(" | ")]
        if len(c) != 4 or not all(c): err(f"loi-hay-mac.txt:{n}: cần 4 phần 'sai | đúng | dịch | giải thích'"); continue
        if c[0] == c[1]: err(f"loi-hay-mac.txt:{n}: câu sai trùng câu đúng")
        out.append([grp] + c)
    return out


CONF = re.compile(r"\{([^{}]+)\}")


def conf_full(s):
    """'Dust can {affect|effect} it' -> 'Dust can affect it' (phương án đầu = đáp án đúng)"""
    return CONF.sub(lambda m: m.group(1).split("|")[0], s)


def load_confusables():
    """data/tu-de-nham.txt -> [{g: nhóm, t: cặp từ, e: [dòng phân biệt], s: [[câu có {đúng|sai}, dịch]]}]"""
    out, grp, cur = [], "", None
    for n, line in enumerate(open(os.path.join(DATA, "tu-de-nham.txt"), encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("# "): continue
        if line.startswith("## "): grp = line[3:].strip(); cur = None; continue
        if line.startswith("@ "):
            cur = {"g": grp, "t": line[2:].strip(), "e": [], "s": []}; out.append(cur); continue
        if cur is None: err(f"tu-de-nham.txt:{n}: nội dung trước '@ cặp từ'"); continue
        if line.startswith("> "):
            en, sep, vi = line[2:].partition(" | ")
            opts = CONF.findall(en)
            if not sep or len(opts) != 1: err(f"tu-de-nham.txt:{n}: câu cần đúng một {{…}} và ' | dịch'"); continue
            o = [x.strip() for x in opts[0].split("|")]
            if len(o) < 2 or len(set(o)) != len(o) or not all(o): err(f"tu-de-nham.txt:{n}: phương án trong {{}} phải ≥2, khác nhau"); continue
            cur["s"].append([en.strip(), vi.strip()])
        else: cur["e"].append(line)
    for c in out:
        if not c["e"] or len(c["s"]) < 2: err(f"tu-de-nham.txt: '{c['t']}' cần phần phân biệt và ≥2 câu")
    return out


def load_gprofile():
    out, last = [], 1
    with open(os.path.join(SRC, "cefrj/cefrj-grammar-profile-20180315.csv"), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            lv = (r["CEFR-J Level"] or r["Core Inventory"] or r["EGP"] or "").strip()
            m = re.match(r"([ABC][12])", lv)
            l = LVN[m.group(1)] if m else last
            if not r["Grammatical Item"].strip(): continue
            out.append([l, r["Grammatical Item"].strip(), r["Sentence Type"].strip(), r["CEFR-J Level"].strip()])
            if r["ID"].strip().isdigit(): last = l
    return out


# ---------------- Câu ví dụ Tatoeba ----------------
def read_tatoeba(form_of):
    tat = os.path.join(SRC, "tatoeba")
    links = [l.split("\t") for l in bz2.open(os.path.join(tat, "eng-vie_links.tsv.bz2"), "rt", encoding="utf-8").read().split("\n") if l]
    need_en = {a for a, b in links}; need_vi = {b.strip() for a, b in links}
    en, vi = {}, {}
    for line in bz2.open(os.path.join(tat, "eng_sentences.tsv.bz2"), "rt", encoding="utf-8"):
        i, _, t = line.partition("\t")
        if i in need_en: en[i] = t.split("\t", 1)[1].strip()
    for line in bz2.open(os.path.join(tat, "vie_sentences.tsv.bz2"), "rt", encoding="utf-8"):
        i, _, t = line.partition("\t")
        if i in need_vi: vi[i] = t.split("\t", 1)[1].strip()
    pairs, seen = [], set()
    for a, b in links:
        b = b.strip()
        if a in en and b in vi and en[a] not in seen:
            seen.add(en[a]); pairs.append((en[a], vi[b]))
    return pairs


def pick_examples(pairs, words, form_of):
    cand = {}
    for k, (e, v) in enumerate(pairs):
        toks = TOK.findall(e)
        if not 4 <= len(toks) <= 14: continue
        for t in sorted(set(x.lower() for x in toks)):
            i = form_of.get(t)
            if i is not None: cand.setdefault(i, []).append(k)
    used, ex = {}, {}
    # từ ít câu được chọn trước để câu "hiếm" không bị từ phổ biến lấy mất
    for i in sorted(cand, key=lambda i: (len(cand[i]), i)):
        ks = sorted(cand[i], key=lambda k: (used.get(k, 0), abs(len(pairs[k][0]) - 45)))
        k = ks[0]; used[k] = used.get(k, 0) + 1
        ex[i] = list(pairs[k])
    return ex


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    grammar, phrases, readings, exams = load_grammar(), load_phrases(), load_readings(), load_exams()
    mist, conf = load_mistakes(), load_confusables()
    nq = sum(len(g["q"]) for e in exams for s in e["s"] for g in s["g"])
    print(f"ngữ pháp {len(grammar)} · mẫu câu xưởng {len(phrases)} · bài đọc {len(readings)} · đề {len(exams)} ({nq} câu)")
    print(f"lỗi hay mắc {len(mist)} · từ dễ nhầm {len(conf)} cặp ({sum(len(c['s']) for c in conf)} câu luyện)")
    if errors:
        print("LỖI:"); [print("  " + e) for e in errors]; sys.exit(1)
    if "--check" in sys.argv: print("OK"); return

    V = json.load(open(os.path.join(DATA, "_gen/vocab.json"), encoding="utf-8"))
    words = V["words"]
    # dạng biến đổi -> chỉ số từ (từ gốc luôn được ưu tiên)
    form_of = {}
    for i, w in enumerate(words):
        form_of.setdefault(w[0].lower(), i)
    for i, w in enumerate(words):
        for a in filter(None, w[1].split("/")): form_of.setdefault(a.lower(), i)
        for v in parse_exchange(w[10]).values():
            for f in v.split(","): form_of.setdefault(f.strip().lower(), i)

    # Từ trong nội dung tự soạn mà không có trong bảng từ -> từ điển phụ để bấm tra
    texts = [g[4] for g in grammar] + [p[1] for p in phrases] + [x for r in readings for x in r["en"] + [r["t"]]]
    texts += [g["p"] + " " + q["q"] + " " + " ".join(q["o"]) for e in exams for s in e["s"] for g in s["g"] for q in g["q"]]
    print("đọc Tatoeba…", flush=True)
    pairs = read_tatoeba(form_of)
    ex = pick_examples(pairs, words, form_of)
    texts += [e[0] for e in ex.values()]
    fams, wq, preps, nums = load_families(), load_wordform_quiz(), load_preps(), read_tsv("so-don-vi.tsv")
    idioms = read_tsv("cau-thong-dung.tsv")
    pron = load_pron()
    texts += [x[1] for l in pron["lessons"] for x in l["b"] if x[0] == "x"] + [c[2] for c in pron["am"]] + [c[1] + " " + c[3] for c in pron["pairs"]] + [c[0] for c in pron["wrong"]]
    texts += [c[1] + " " + c[4] for c in idioms]
    roots = load_roots(form_of, words)
    texts += [" ".join(w for slot in f[:4] for w in slot) for f in fams]
    texts += [q[1] + " " + " ".join(q[2]) for q in wq] + [" ".join(r[4]) for r in roots]
    texts += [unbracket(p[3]) for p in preps] + [n[2] for n in nums]
    texts += [m[2] for m in mist] + [conf_full(s[0]) + " " + CONF.search(s[0]).group(1).replace("|", " ") for c in conf for s in c["s"]]
    if errors:
        print("LỖI:"); [print("  " + e) for e in errors]; sys.exit(1)
    extra = sorted({t.lower() for s in texts for t in TOK.findall(s)} - set(form_of))
    print(f"câu ví dụ cho {len(ex)} từ (từ {len(pairs)} cặp Anh–Việt); {len(extra)} từ ngoài bảng cần tra thêm", flush=True)
    ov = load_ovdp(); ovl = {}
    for k in ov: ovl.setdefault(k.lower(), k)
    ec = load_ecdict(extra)
    dic = {}
    for c in read_tsv("tu-bo-sung.tsv"):  # từ thiếu trong mọi từ điển nguồn – tự bổ sung
        k = c[0].lower()
        if k in form_of: continue
        dic[k] = form_of[c[3].lower()] if c[3] and c[3].lower() in form_of else [c[1], c[2], ""]
    for t in extra:
        if t in dic: continue
        base = t
        r = ec.get(t)
        lem = parse_exchange(r["exchange"]).get("0") if r else None
        if lem and lem.lower() in form_of:  # dạng biến đổi của một từ trong bảng
            dic[t] = form_of[lem.lower()]; continue
        key = ovl.get(t) or (ovl.get(lem.lower()) if lem else None)
        if not key: continue
        p = parse_ovdp(ov[key])
        tg = xref_target(p)
        if tg and (ovl.get(tg.lower())): p = parse_ovdp(ov[ovl[tg.lower()]])
        vi = short_meaning(p, limit=70)
        if vi: dic[t] = [modern_ipa((r["phonetic"] if r else "") or p["ipa"]), vi, key if key.lower() != t else ""]
    # Câu dịch: ngữ pháp (g), mẫu câu xưởng (x), bài đọc (r), Tatoeba (t)
    trans = [[g[0], g[4], g[5], "g"] for g in grammar]
    trans += [[3, p[1], p[2], "x"] for p in phrases]
    split = lambda s: [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“À-Ỹ])", s) if x.strip()]
    for r in readings:
        for e, v in zip(r["en"], r["vi"]):
            se, sv = split(e), split(v)
            if len(se) == len(sv): trans += [[r["l"], a, b, "r"] for a, b in zip(se, sv)]
            elif len(TOK.findall(e)) <= 35: trans.append([r["l"], e, v, "r"])
    trans += [[3, unbracket(p[3]), p[4], "p"] for p in preps]
    trans += [[3, c[4], c[5], "c"] for c in idioms]
    lvl_of = lambda s: max([words[form_of[t.lower()]][2] or 3 for t in TOK.findall(s) if t.lower() in form_of] or [1])
    trans += [[min(4, lvl_of(e)), e, v, "t"] for i, (e, v) in ex.items() if len(TOK.findall(e)) >= 5]

    today = datetime.date.today()
    version = "v1.0." + today.strftime("%y%m%d")
    D = {"words": words, "det": V["det"], "ex": ex, "forms": {f: i for f, i in form_of.items() if f != words[i][0].lower()},
         "dict": dic, "grammar": grammar, "gprof": load_gprofile(), "phrases": phrases, "readings": readings,
         "exams": exams, "trans": trans, "fam": fams, "wq": wq, "roots": roots, "preps": preps, "nums": nums, "idioms": idioms, "pron": pron,
         "mist": mist, "conf": conf, "built": today.strftime("%d/%m/%Y")}
    miss = sorted({w for f in fams for slot in f[:4] for w in slot if w.lower() not in form_of and w.lower() not in dic})
    if miss: print("họ từ – chưa tra được nghĩa:", ", ".join(miss))
    print(f"họ từ {len(fams)} · câu luyện từ loại {len(wq)} · tiền tố/hậu tố/gốc {len(roots)} · giới từ & cụm {len(preps)} · số & đơn vị {len(nums)} · câu thông dụng {len(idioms)} · phát âm: {len(pron['am'])} âm, {len(pron['pairs'])} cặp, {len(pron['lessons'])} bài, {len(pron['wrong'])} từ hay sai")
    js = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    tpl = open(os.path.join(ROOT, "build", "template.html"), encoding="utf-8").read()
    html = tpl.replace("@@DATA@@", js).replace("@@VERSION@@", version)
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    for old in glob.glob(os.path.join(ROOT, "dist", "HocTiengAnh-v*.html")): os.remove(old)
    out = os.path.join(ROOT, "dist", f"HocTiengAnh-{version}.html")
    open(out, "w", encoding="utf-8").write(html)
    print(f"ghi {out} ({os.path.getsize(out) / 1e6:.1f} MB) · {len(trans)} câu dịch · {len(dic)} mục từ điển phụ")


if __name__ == "__main__":
    main()
