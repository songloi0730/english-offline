# Ghép bảng từ vựng: CEFR-J A1–B2 + Octanove C1–C2 + NGSL/TSL(TOEIC)/NAWL + thuật ngữ xưởng
# + nghĩa Việt (OVDP Anh–Việt) + phiên âm & dạng biến đổi (ECDICT).
# python -I build/build_vocab.py   -> data/_gen/vocab.json
import os, sys, csv, json, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dictlib import ROOT, SRC, load_ovdp, parse_ovdp, short_meaning, detail, load_ecdict, parse_exchange, xref_target, modern_ipa, is_xref, load_britfone, britfone_ipa
import xephang

LV = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
POS = {"noun": "n", "verb": "v", "adjective": "adj", "adverb": "adv", "preposition": "prep", "conjunction": "conj",
       "pronoun": "pron", "determiner": "det", "interjection": "int", "number": "num", "modal auxiliary": "modal",
       "be-verb": "v", "do-verb": "v", "have-verb": "v", "infinitive-to": "prep"}
TOPIC_VI = {
    "Daily life": "Sinh hoạt hằng ngày", "Education": "Học tập", "Food and drink": "Ăn uống",
    "Free time, entertainment": "Giải trí", "Health and body care": "Sức khỏe, cơ thể",
    "House and home, environment": "Nhà cửa, môi trường", "Language": "Ngôn ngữ",
    "Personal identification": "Thông tin cá nhân", "Places": "Địa điểm", "Relations with other people": "Quan hệ",
    "Services": "Dịch vụ", "Shopping": "Mua sắm", "Travel": "Đi lại, du lịch", "Weather": "Thời tiết",
    "Work and Jobs": "Công việc", "Work and jobs": "Công việc", "Clothes": "Quần áo", "Colours": "Màu sắc",
    "Family life": "Gia đình", "Objects and rooms": "Đồ vật, phòng", "Media": "Truyền thông",
    "News, lifestyles and current affairs": "Thời sự, đời sống", "Things in the town, shops and shopping": "Phố phường, mua sắm",
    "Travel and services vocab": "Đi lại, du lịch", "Ways of travelling": "Đi lại, du lịch", "Ways of traveling": "Đi lại, du lịch",
    "Hobbies and pastimes": "Sở thích", "Leisure activities": "Giải trí", "Nationalities and countries": "Quốc gia",
    "Books and literature": "Sách, văn học", "Arts": "Nghệ thuật", "Technical and legal language": "Kỹ thuật, pháp lý",
    "Personal information": "Thông tin cá nhân",
}
SKIP_GROUPS = {"Hãng"}  # tên hãng không phải từ vựng
WS_DIR = os.path.normpath(os.path.join(ROOT, "../tu-dien-offline/data"))


def text(path):
    """Các file NGSL có file mã cp1252 (résumé) – thử UTF-8 trước."""
    b = open(path, "rb").read()
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def rows(path):
    yield from csv.DictReader(text(path).splitlines())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    words, by = [], {}  # by: khóa thường -> mục

    def get(head, alt=()):
        k = head.lower()
        if k not in by:
            e = {"w": head, "alt": [], "l": 0, "pos": [], "pl": {}, "fl": 0, "ng": 0, "ts": 0, "tp": "", "grp": "", "vx": ""}
            by[k] = e; words.append(e)
        e = by[k]
        for a in alt:
            if a.lower() != k and a not in e["alt"]: e["alt"].append(a)
        return e

    # 1) CEFR-J + Octanove
    for path in ("cefrj/cefrj-vocabulary-profile-1.5.csv", "cefrj/octanove-vocabulary-profile-c1c2-1.0.csv"):
        for r in rows(os.path.join(SRC, path)):
            if r["CEFR"] not in LV: continue
            vs = [v.strip() for v in r["headword"].split("/") if v.strip()]
            # "a.m./A.M./am/AM" -> chọn dạng thường gặp
            e = get(vs[0], vs[1:])
            l = LV[r["CEFR"]]
            e["l"] = l if not e["l"] else min(e["l"], l)
            p = POS.get(r["pos"].strip(), "")
            if p: e["pl"][p] = min(e["pl"].get(p, 9), l)
            tp = r.get("Threshold") or r.get("CoreInventory 1") or ""
            if tp in TOPIC_VI and not e["tp"]: e["tp"] = TOPIC_VI[tp]
    PRI = ["v", "n", "adj", "adv", "prep", "conj", "pron", "det", "modal", "num", "int"]
    for e in words:  # loại từ: cấp CEFR thấp trước, cùng cấp thì động từ trước (take/make/run…)
        e["pos"] = sorted(e["pl"], key=lambda c: (e["pl"][c], PRI.index(c) if c in PRI else 99))
    n_cefr = len(words)

    # 2) NGSL (1), TSL – TOEIC (2), NAWL – học thuật (4)
    for r in rows(os.path.join(SRC, "ngsl/NGSL_12_stats.csv")):
        e = get(r["Lemma"].strip()); e["fl"] |= 1; e["ng"] = int(r["SFI Rank"])
    for r in rows(os.path.join(SRC, "ngsl/TSL_12_stats.csv")):
        e = get(r["Word"].strip()); e["fl"] |= 2; e["ts"] = int(r["TSL Rank"])
    for line in text(os.path.join(SRC, "ngsl/NAWL_12_lemmatized_for_teaching.csv")).splitlines():
        if line.startswith("#") or not line.strip(): continue
        e = get(line.split(",")[0].strip()); e["fl"] |= 4

    # 3) Thuật ngữ xưởng (8) – nghĩa Việt theo ngữ cảnh nhà máy
    n_ws = 0
    for path in sorted(glob.glob(os.path.join(WS_DIR, "thuat-ngu-*.tsv"))):
        for line in open(path, encoding="utf-8"):
            if line.startswith("#") or "\t" not in line: continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 5 or not c[3].strip() or c[4].strip() in SKIP_GROUPS: continue
            en = c[3].strip(); vi = c[2].strip()
            if len(en) > 40 or re.search(r"[一-鿿]", en): continue
            head = en.split(",")[0].strip()
            general = c[4].strip() == "Từ chung"  # từ thông thường, không phải thuật ngữ
            if general and head.lower() in by: continue
            e = get(head)
            if not general: e["fl"] |= 8
            if not e["grp"]: e["grp"] = c[4].strip()
            if not e["vx"]: e["vx"] = vi
            n_ws += 1

    # 4) Nghĩa Việt + phiên âm + dạng biến đổi
    SUPP = {}
    for line in open(os.path.join(ROOT, "data/nghia-bo-sung.tsv"), encoding="utf-8").read().splitlines()[1:]:
        if "	" in line: k, v = line.split("	", 1); SUPP[k] = v
    print("đọc OVDP…", flush=True)
    ov = load_ovdp()
    ovl = {}
    for k in ov:
        ovl.setdefault(k.lower(), k)
    print("đọc CVDICT (xếp nghĩa phổ biến lên đầu)…", flush=True)
    cv = xephang.load_cvdict()
    MAIN = {}  # nghĩa chính sửa tay: data/nghia-chinh.tsv (từ | nghĩa ngắn) – ưu tiên cao nhất
    for line in open(os.path.join(ROOT, "data/nghia-chinh.tsv"), encoding="utf-8").read().splitlines()[1:]:
        if "\t" in line and not line.startswith("#"): k, v = line.split("\t", 1); MAIN[k] = v.strip()
    IPA_FIX = {}  # phiên âm sửa tay: data/ipa-sua.tsv
    for line in open(os.path.join(ROOT, "data/ipa-sua.tsv"), encoding="utf-8").read().splitlines()[1:]:
        if "\t" in line and not line.startswith("#"): k, v = line.split("\t", 1); IPA_FIX[k] = v.strip()
    CMU = {}  # CMUdict (BSD) – chỉ dùng để thêm dấu trọng âm còn thiếu, không lấy cách đọc giọng Mỹ
    cmu_path = os.path.join(SRC, "cmudict/cmudict.dict")
    if os.path.exists(cmu_path):
        for line in open(cmu_path, encoding="utf-8"):
            line = line.split("#")[0].strip()
            if line:
                w, *ph = line.split(); CMU.setdefault(re.sub(r"\(\d+\)$", "", w), ph)
    n_stress = 0
    bf_path = os.path.join(SRC, "britfone/britfone.main.3.0.1.csv")
    BF = load_britfone(bf_path) if os.path.exists(bf_path) else {}
    n_bf = 0
    print("đọc ECDICT…", flush=True)
    ec = load_ecdict([e["w"] for e in words] + [a for e in words for a in e["alt"]])
    out, dets, missing, n_rank, log = [], [], 0, 0, []
    for e in words:
        cands = [e["w"]] + e["alt"]
        raw = None
        for c in cands:
            if c in ov: raw = ov[c]; break
            if c.lower() in ovl: raw = ov[ovl[c.lower()]]; break
        p = parse_ovdp(raw) if raw else {"ipa": "", "secs": [], "fields": {}}
        # "(như) X" / "(xem) X": chỉ chuyển sang mục X khi mục này KHÔNG có nghĩa nào khác (check = "(như) cheque" + 20 nghĩa khác)
        tgt = xref_target(p) if raw and not any(not is_xref(x) for _, ss in p["secs"] for x, _ in ss) else None
        if tgt and (tgt in ov or tgt.lower() in ovl):  # "a.m. = (xem) ante meridiem"
            ipa0 = p["ipa"]; p = parse_ovdp(ov.get(tgt) or ov[ovl[tgt.lower()]]); p["ipa"] = ipa0
        r = ec.get(e["w"].lower())
        ipa = modern_ipa((r["phonetic"] if r else "") or p["ipa"]) if " " not in e["w"] else ""
        bf = BF.get(e["w"].lower()) if " " not in e["w"] else None
        if e["w"] in IPA_FIX: ipa = IPA_FIX[e["w"]]
        elif bf:  # Britfone (giọng Anh RP, MIT) ưu tiên hơn ECDICT; tối đa 2 cách đọc
            alts = []
            for t in bf:
                x = britfone_ipa(t)
                if x.count("ˈ") >= 2: x = x.replace("ˈ", "ˌ", 1)  # hai trọng âm chính -> cái đầu là trọng âm phụ
                if x not in alts: alts.append(x)
            alts.sort(key=lambda x: "ˈ" not in x)  # dạng đọc mạnh (có trọng âm) trước dạng yếu: to /tuː, tə/
            ipa = ", ".join(alts[:2]); n_bf += 1
        elif ipa and "ˈ" not in ipa and "," not in ipa:  # từ nhiều âm tiết thiếu dấu trọng âm: CMUdict nhấn âm tiết 1 -> thêm ˈ
            ph = CMU.get(e["w"].lower())
            vs = [x for x in (ph or []) if x[-1].isdigit()]
            if len(vs) >= 2 and vs[0].endswith("1"): ipa = "ˈ" + ipa.lstrip("ˌ"); n_stress += 1
        vi0 = short_meaning(p, e["pos"]) if raw else ""
        if raw and " " not in e["w"]:
            p, moved = xephang.rank(p, e["pos"], r, cv)
            if moved: n_rank += 1
        vi = short_meaning(p, e["pos"]) if raw else ""
        if vi != vi0: log.append(f"{e['l']}\t{e['w']}\t{vi0}\t{vi}")
        if not vi and e["w"] in SUPP: vi = SUPP[e["w"]]
        if not vi and re.search(r"[a-z]ly$", e["w"]):  # trạng từ -ly: suy từ tính từ gốc
            w0 = e["w"]
            for base in (w0[:-2], w0[:-3] + "y", w0[:-2] + "e", w0[:-4] if w0.endswith("ally") else ""):
                k = ovl.get(base.lower()) if base else None
                if k:
                    m = short_meaning(parse_ovdp(ov[k]), ["adj"], limit=50)
                    if m: vi = "một cách " + m.split(";")[0]; break
        m = re.match(r"^(?:xem|như)\s+([A-Za-z'-]+)$", vi.strip())  # "deliberately: xem deliberate" -> nghĩa của từ gốc
        if m and (m.group(1) in ov or m.group(1).lower() in ovl):
            mv = short_meaning(parse_ovdp(ov.get(m.group(1)) or ov[ovl[m.group(1).lower()]]), ["adj"] if e["w"].endswith("ly") else e["pos"], limit=60)
            vi = ("một cách " + mv.split(";")[0]) if mv and e["w"].endswith("ly") and not m.group(1).endswith("ly") else mv
        if re.search(r"[\u3400-\u9fff]", vi): vi = ""  # mục OVDP bị lỗi mã chữ (vd. "spot") – bỏ, dùng nghĩa sửa tay
        if e["w"] in MAIN: vi = MAIN[e["w"]]
        # Nghĩa xưởng: với từ CEFR (từ thông thường) KHÔNG đè lên nghĩa phổ biến – giao diện hiện riêng ở dòng "Trong xưởng";
        # chỉ đặt lên đầu với thuật ngữ ngoài CEFR.
        if e["vx"] and e["vx"] not in vi and (e["l"] == 0 or not vi):
            vi = e["vx"] + ("; " + vi if vi and " " not in e["w"] else "")
        if not vi:
            missing += 1
            continue  # không có nghĩa Việt thì bỏ (thường là từ ghép hiếm)
        ex = parse_exchange(r["exchange"]) if r else {}
        forms = "/".join(f"{k}:{ex[k]}" for k in ("p", "d", "i", "3", "s", "r", "t") if ex.get(k))
        fl = e["fl"]
        if "v" in e["pos"] and ex.get("p") and not ex["p"].endswith("ed"): fl |= 16  # động từ bất quy tắc
        frq = int(r["frq"] or 0) if r else 0
        if not e["pos"] and r and r["pos"]:  # loại từ từ ECDICT: "n:46/v:54"
            for part in r["pos"].split("/"):
                code = {"n": "n", "v": "v", "j": "adj", "r": "adv", "i": "prep", "c": "conj", "p": "pron"}.get(part.split(":")[0])
                if code and code not in e["pos"]: e["pos"].append(code)
        out.append([e["w"], "/".join(e["alt"]), e["l"], " ".join(e["pos"]), ipa, vi, fl, e["ng"], e["ts"], e["tp"], forms,
                    e["grp"], e["vx"], frq])
        dets.append(detail(p, e["pos"]) if raw else "")
    os.makedirs(os.path.join(ROOT, "data/_gen"), exist_ok=True)
    json.dump({"words": out, "det": dets}, open(os.path.join(ROOT, "data/_gen/vocab.json"), "w", encoding="utf-8"), ensure_ascii=False)
    lv = [sum(1 for x in out if x[2] == l) for l in range(7)]
    open(os.path.join(ROOT, "data/_gen/nghia-doi-thu-tu.tsv"), "w", encoding="utf-8").write("cap\ttu\tnghia_cu\tnghia_moi\n" + "\n".join(sorted(log, key=lambda x: (x.split("\t")[0] == "0", x))))
    print(f"xếp lại nghĩa phổ biến: {n_rank} từ, đổi nghĩa ngắn {len(log)} từ (xem data/_gen/nghia-doi-thu-tu.tsv); sửa tay {len(MAIN)}")
    print(f"phiên âm: sửa tay {len(IPA_FIX)}, Britfone {n_bf}, ECDICT {sum(1 for x in out if x[4]) - n_bf - len(IPA_FIX)} (thêm dấu trọng âm theo CMUdict {n_stress})")
    print(f"CEFR-J+Octanove {n_cefr} mục; thuật ngữ xưởng {n_ws}; bỏ {missing} mục không có nghĩa Việt")
    print("tổng", len(out), "| ngoài CEFR", lv[0], "| A1..C2", lv[1:])
    for b, n in ((1, "NGSL"), (2, "TOEIC"), (4, "NAWL"), (8, "xưởng"), (16, "bất quy tắc")):
        print(n, sum(1 for x in out if x[6] & b))


if __name__ == "__main__":
    main()
