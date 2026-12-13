# Đọc từ điển Anh–Việt StarDict (OVDP "star_anhviet") và ECDICT – dùng chung cho các script build.
import os, gzip, struct, csv, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "_src")
OVDP = os.path.normpath(os.path.join(ROOT, "../tu-dien-offline/_src/stardict-vi-master/en-vi/star_anhviet"))


def load_ovdp():
    """Trả về dict: từ -> nội dung thô (giữ mục đầu tiên nếu trùng)."""
    idx = open(OVDP + ".idx", "rb").read()
    data = gzip.open(OVDP + ".dict.dz").read()
    out, i = {}, 0
    while i < len(idx):
        j = idx.index(b"\0", i)
        w = idx[i:j].decode("utf8", "replace")
        off, sz = struct.unpack(">II", idx[j + 1:j + 9]); i = j + 9
        if w not in out:
            out[w] = data[off:off + sz].decode("utf8", "replace")
    return out


POS_VI = {  # nhãn loại từ trong OVDP -> mã ngắn
    "danh từ": "n", "ngoại động từ": "v", "nội động từ": "v", "động từ": "v", "tính từ": "adj",
    "phó từ": "adv", "giới từ": "prep", "liên từ": "conj", "đại từ": "pron", "thán từ": "int",
    "mạo từ": "det", "từ hạn định": "det", "số từ": "num", "trợ động từ": "aux", "định từ": "det",
}


def parse_ovdp(raw):
    """Tách mục từ: {'ipa', 'secs': [(pos, [(nghĩa, [(en, vi)])])], 'fields': {lĩnh vực: [nghĩa]}}"""
    ipa, secs, fields = "", [], {}
    cur_sec = None; cur_field = None
    for line in raw.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("@"):
            body = line[1:].strip()
            if body.startswith("Chuyên ngành") or body.startswith("Lĩnh vực"):
                name = body.replace("Chuyên ngành ", "").replace("Lĩnh vực: ", "").strip()
                cur_field = fields.setdefault(name, []); cur_sec = None
            else:  # dòng đầu: @word /ipa/
                m = re.search(r"/([^/]+)/", body)
                if m: ipa = m.group(1)
            continue
        if line.startswith("*"):
            pos = line.lstrip("* ").strip()
            cur_sec = (pos, []); secs.append(cur_sec); cur_field = None
            continue
        if line.startswith("="):  # =câu Anh+ câu Việt
            if cur_sec and cur_sec[1]:
                en, _, vi = line[1:].partition("+")
                cur_sec[1][-1][1].append((en.strip(), vi.strip()))
            continue
        if line.startswith("-"):
            text = line.lstrip("- ").strip()
            if cur_field is not None:
                if text and text not in cur_field: cur_field.append(text)
                continue
            if cur_sec is None:  # nghĩa đứng trước mọi nhãn loại từ, vd "- (Tech) băng tải"
                cur_sec = ("", []); secs.append(cur_sec)
            cur_sec[1].append((text, []))
    return {"ipa": ipa, "secs": secs, "fields": fields}


def pos_code(label):
    label = label.strip().lower()
    for k, v in POS_VI.items():
        if label.startswith(k):
            return v
    return ""


def clean_sense(s):
    s = re.sub(r"<([^<>]{1,8})>", lambda m: TAGS.get(m.group(1), ""), s)  # thẻ viết tắt của từ điển: <thgt> -> (thông tục)
    s = re.sub(r"\s+", " ", s).strip(" ;,")
    return s


XREF = re.compile(r"^(?:\((?:xem|như)\)|(?:xem|như)|Cách viết khác\s*:)\s*([A-Za-z_' .-]+)$")
POS_ONLY = re.compile(r"^(trạng từ|danh từ|động từ|tính từ|giới từ|liên từ|phó từ|đại từ)$")
TAGS = {"thgt": "(thông tục)", "tin": "(tin học)", "y": "(y học)", "Mỹ": "(Mỹ)", "khngu": "", "lóng": "(từ lóng)", "kng": "(khẩu ngữ)"}


def is_xref(s):
    return bool(XREF.match(re.sub(r"^\([^)]*(?:Mỹ|cổ|thông tục)[^)]*\)\s*", "", s.strip())))


def xref_target(p):
    """Mục chỉ có nghĩa '(xem) X' / '(như) X' -> trả về X để tra tiếp."""
    for _, senses in p["secs"]:
        for s, _ in senses:
            m = XREF.match(re.sub(r"^\([^)]*(?:Mỹ|cổ|thông tục)[^)]*\)\s*", "", s.strip()))
            if not m: return None
            return m.group(1).replace("_", " ").strip()
    return None


def fix_ipa(s):
    """Ký hiệu kiểu cũ của từ điển (ә Kirin, є, ' , :) -> IPA thường dùng."""
    if not s: return ""
    s = s.replace("ә", "ə").replace("єə", "eə").replace("є", "e").replace("ʒ", "ʒ")
    s = s.replace("'", "ˈ").replace(",", "ˌ").replace(":", "ː").replace(".", "ˌ")
    return s.strip()


def short_meaning(p, want=(), limit=90):
    """Nghĩa ngắn: ưu tiên loại từ trong want (mã n/v/adj...), lấy 1–2 nghĩa đầu mỗi loại."""
    order = []
    for code in want:
        for pos, senses in p["secs"]:
            if pos_code(pos) == code and (pos, senses) not in order:
                order.append((pos, senses))
    if not order:
        order = list(p["secs"])
    parts = []
    for pos, senses in order:
        good = [x for x, _ in senses if not is_xref(x) and not POS_ONLY.match(x.strip())]
        for s in good[:2]:
            s = clean_sense(s)
            have = {x.strip() for q in parts for x in q.split(",")}
            if s and s not in parts and not all(x.strip() in have for x in s.split(",")):  # bỏ nghĩa lặp lại
                parts.append(s)
    if not parts:  # mục kiểu "* thời quá khứ của will" (nghĩa nằm ở dòng loại từ)
        parts = [pos for pos, senses in p["secs"] if pos and not pos_code(pos) and not senses]
    if not parts:
        for name in ("kỹ thuật", "kinh tế"):
            for k, v in p["fields"].items():
                if name in k.lower():
                    parts.extend(v[:3])
        if not parts:
            for v in p["fields"].values():
                parts.extend(v[:3]); break
    out = ""
    for s in parts:
        nxt = (out + "; " + s) if out else s
        if len(nxt) > limit and out:
            break
        out = nxt
    if len(out) > limit + 40:  # cắt ở ranh giới từ, không cắt giữa chữ
        out = out[:limit + 40].rsplit(" ", 1)[0].rstrip(",;") + "…"
    return out


def detail(p, want=(), max_sense=4, max_ex=3, max_field=6):
    """Bản rút gọn để hiển thị chi tiết: dòng bắt đầu '*' = loại từ, '-' = nghĩa, '=' = ví dụ (en|vi), '@' = lĩnh vực."""
    lines, nex = [], 0
    secs = sorted(p["secs"], key=lambda s: (pos_code(s[0]) not in want, ))
    for pos, senses in secs[:4]:
        if pos: lines.append("*" + pos)
        for s, exs in senses[:max_sense]:
            lines.append("-" + clean_sense(s))
            for en, vi in exs[:1]:
                if nex < max_ex and len(en) < 90:
                    lines.append("=" + en + "|" + vi); nex += 1
    for k, v in p["fields"].items():
        kl = k.lower()
        if "kỹ thuật" in kl or "điện" in kl or "cơ khí" in kl or "toán & tin" in kl or "xây dựng" in kl or "kinh tế" in kl:
            lines.append("@" + k + ": " + "; ".join(v[:max_field]))
    return "\n".join(lines)


def load_ecdict(words):
    """Chỉ lấy các dòng ECDICT có từ trong tập words (so không phân biệt hoa thường)."""
    want = {w.lower() for w in words}
    out = {}
    with open(os.path.join(SRC, "ecdict", "ecdict.csv"), encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            w = row["word"]
            if w.lower() in want and (w.lower() not in out or w == w.lower()):
                out[w.lower()] = row
    return out


def parse_exchange(s):
    """'p:took/d:taken/i:taking/3:takes' -> dict"""
    d = {}
    for part in (s or "").split("/"):
        if ":" in part:
            k, _, v = part.partition(":")
            d[k] = v
    return d


_DIPH = [("əu", "əʊ"), ("ou", "əʊ"), ("ei", "eɪ"), ("ai", "aɪ"), ("ɔi", "ɪ"), ("ɒi", "ɪ"), ("au", "aʊ"),
         ("iə", "ɪə"), ("uə", "ʊə"), ("eə", "eə")]


_V_OLD = "aeiouəɪʊɒɔɑæʌɜәєɛεː"


def clean_raw_ipa(s):
    """Sửa các ký hiệu riêng/lỗi mã hoá trong cột phonetic của ECDICT (đã kiểm bằng cách đối chiếu CMUdict):
    ^ = ɡ · chuỗi \\ = ɜ · j đứng trước phụ âm = ʊ (footwear "'fjtweә") · ɳ ʤ ʧ ε ɛ ɚ ɝ ˊ · "(r)", "(h)" = âm tuỳ chọn · ";" mở đầu ghi chú."""
    s = (s or "").replace("\xa0", " ").replace("ˊ", "'").replace("ˈ", "'").replace("ˌ", ",")
    s = s.split(";")[0]
    s = re.sub(r"\([^)]*\)", "", s)
    s = s.replace("dʤ", "ʤ").replace("tʧ", "ʧ")  # "lɒdʤɪk" đã có d trước ʤ
    s = s.replace("^", "ɡ").replace("ɳ", "ŋ").replace("ʤ", "dʒ").replace("ʧ", "tʃ").replace("ε", "e").replace("ɛ", "e")
    s = s.replace("ɚ", "ə").replace("ɝ", "ɜː")
    s = re.sub(r"\\+", "ɜ", s)
    s = s.replace("jj", "jʊ")  # "tjjn" = /tjʊn/
    s = re.sub(r"j(?![" + _V_OLD + "])", "ʊ", s)
    return s.strip()


def _nvow(x):
    return len(re.findall("[" + _V_OLD.replace("ː", "") + "]+", x))


def _same_shape(left, right):
    """Hai cách đọc của cùng một từ: số âm tiết gần bằng nhau và cùng có/cùng không có trọng âm chính
    ("bæθ.bɑ:θ", "ә'bju:s.ә'bju:z"). Ngược lại là dấu trọng âm phụ giữa từ ("ək,selə'reiʃən")."""
    a, b = _nvow(left), _nvow(right)
    return a > 0 and b > 0 and min(a, b) / max(a, b) >= 0.6 and (("'" in left) == ("'" in right))


def split_ipa_alts(s):
    """Dấu "," và "." trong ECDICT vừa là trọng âm phụ (đứng đầu một cách đọc: ",nʌnðә'les") vừa ngăn hai cách đọc
    ("bæθ.bɑ:θ", "ә'bju:s.ә'bju:z"). Ngăn cách nếu: có khoảng trắng sau, hoặc phần sau có trọng âm chính riêng,
    hoặc phần trước chưa có trọng âm chính. Bỏ các mảnh cách đọc dở dang ("-let", "ɔb-")."""
    parts, cur, i = [], "", 0
    while i < len(s):
        ch = s[i]
        if ch in ",.":
            rest = s[i + 1:]
            nxt = re.split(r"[,.]", rest)[0]
            if not cur.strip():
                cur += ","
            elif rest.startswith(" ") or nxt.strip().startswith("-") or nxt.strip().endswith("-") or _same_shape(cur, nxt):
                parts.append(cur); cur = ""
            else:
                cur += ","
        else:
            cur += ch
        i += 1
    parts.append(cur)
    out = []
    for p in parts:
        p = p.strip().rstrip(",").strip()
        if p and not p.startswith("-") and not p.endswith("-") and p not in out: out.append(p)
    return out


def modern_ipa(s):
    """Phiên âm kiểu cũ (i, u, ɔ, ei…) -> kiểu từ điển hiện nay (ɪ, ʊ, ɒ, eɪ…). Nhiều cách đọc -> "a, b"."""
    s = clean_raw_ipa(s)
    if not s or re.search(r"[\u3400-\u9fff?@\[\]/]", s): return ""
    alts = split_ipa_alts(s)
    if len(alts) != 1:
        return ", ".join(x for x in (_modern_one(a) for a in alts) if x)
    return _modern_one(alts[0])


def _modern_one(s):
    s = fix_ipa(s)
    if not s: return ""
    s = s.replace("ɔː", "\0L").replace("ɒː", "\0L")
    for a, b in _DIPH:
        s = s.replace(a, b.replace("ɪ", "\1").replace("ʊ", "\2"))
    s = re.sub(r"i(?!ː)", "ɪ", s); s = re.sub(r"u(?!ː)", "ʊ", s)
    s = s.replace("ɔ", "ɒ").replace("\0L", "ɔː").replace("\1", "ɪ").replace("\2", "ʊ")
    s = s.replace("ɪː", "iː").replace("ʊː", "uː").replace("", "ɔ").replace("əː", "ɜː")
    s = re.sub(r"(?<=[^aeɔoʊəɒɪ])ɪ$", "i", s)  # âm cuối kiểu happy: /ˈhæpi/
    s = s.replace("aː", "ɑː")                     # "ˈhaːtwɔːmɪŋ" -> ɑː
    s = re.sub(r"(^|[ˈˌ])hw", r"\1w", s)          # /hw/ kiểu cũ -> /w/ (wheeze, whirlwind)
    if s.count("ˈ") >= 2:                         # "ˈʌnˈhelpfʊl": trọng âm chính đầu -> phụ
        s = s.replace("ˈ", "ˌ", 1)
    return s


# ---------------- Britfone (MIT) – phiên âm giọng Anh RP ----------------
# Britfone ghi "OFFICE, ˈɒ f ɪ s": âm vị cách nhau bằng dấu cách, dấu trọng âm gắn vào NGUYÊN ÂM và dùng ký hiệu âm vị học
# mới (ɛ ɐ ɹ ɛə). Đổi sang kiểu từ điển học tiếng Anh: e ʌ r eə, dấu trọng âm đặt trước âm tiết.
BF_MAP = {"ɛ": "e", "ɐ": "ʌ", "ɹ": "r", "ɛə": "eə"}
BF_VOWELS = {"i", "iː", "ɪ", "e", "æ", "ʌ", "ɑː", "ɒ", "ɔː", "ʊ", "uː", "ɜː", "ə", "eɪ", "aɪ", "ɔɪ", "əʊ", "aʊ", "ɪə", "eə", "ʊə"}
# Cụm phụ âm được phép đứng đầu âm tiết tiếng Anh (để chia âm tiết theo nguyên tắc phụ âm đầu dài nhất)
ONSETS2 = {"pl", "pr", "pj", "bl", "br", "bj", "tr", "tw", "tj", "dr", "dw", "dj", "kl", "kr", "kw", "kj", "gl", "gr", "gw", "gj",
           "fl", "fr", "fj", "θr", "θw", "ʃr", "sp", "st", "sk", "sm", "sn", "sl", "sw", "sf", "sj", "mj", "nj", "lj", "vj", "hj", "tʃr"}
ONSETS3 = {"spl", "spr", "spj", "str", "stj", "skr", "skw", "skj", "skl"}


def load_britfone(path):
    """{từ thường: [danh sách âm vị đã đổi ký hiệu, …các biến thể]}"""
    out = {}
    for line in open(path, encoding="utf-8"):
        if "," not in line: continue
        w, _, ph = line.rstrip("\n").partition(", ")
        w = re.sub(r"\(\d+\)$", "", w.strip()).lower()
        toks = []
        for t in ph.split():
            st = t[0] if t[0] in "ˈˌ" else ""
            core = t[1:] if st else t
            toks.append(st + BF_MAP.get(core, core))
        out.setdefault(w, []).append(toks)
    return out


def britfone_ipa(toks):
    """['k','ə','m','p','j','ˈuː','t','ə'] -> kəmˈpjuːtə (dấu trọng âm dời về đầu âm tiết)"""
    seg = [(t[0] if t[0] in "ˈˌ" else "", t.lstrip("ˈˌ")) for t in toks]
    vow = [i for i, (_, p) in enumerate(seg) if p in BF_VOWELS]
    out = [p for _, p in seg]
    marks = {}
    for k, vi in enumerate(vow):
        st = seg[vi][0]
        if not st: continue
        prev = vow[k - 1] if k else -1
        cons = [out[i] for i in range(prev + 1, vi)]  # phụ âm giữa nguyên âm trước và nguyên âm này
        n = 0  # số phụ âm thuộc âm tiết này (phụ âm đầu dài nhất hợp lệ)
        if k == 0: n = len(cons)
        else:
            for m in (3, 2, 1):
                if len(cons) >= m:
                    c = "".join(cons[-m:])
                    if m == 1 and cons[-1] not in ("ŋ",) or (m == 2 and c in ONSETS2) or (m == 3 and c in ONSETS3):
                        n = m; break
        marks[vi - n] = st
    return "".join((marks.get(i, "") + p) for i, p in enumerate(out))
