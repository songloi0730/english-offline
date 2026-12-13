# -------------------------------------------------------
# Xếp lại nghĩa OVDP để nghĩa PHỔ BIẾN lên đầu.
# Vấn đề: từ điển Anh–Việt OVDP xếp nghĩa kiểu từ điển cổ (nghĩa gốc/lịch sử trước):
#   office -> "sự giúp đỡ; nhiệm vụ…" còn "văn phòng" ở nghĩa thứ 6.
# Cách làm: ECDICT ghi nghĩa tiếng Trung theo thứ tự thông dụng (office -> 办公室 trước);
#   tra nghĩa Trung đầu tiên qua CVDICT (Trung–Việt, CC BY-SA 4.0) -> "văn phòng";
#   nghĩa OVDP nào khớp với nó thì đưa lên đầu nhóm loại từ của nó. Không khớp thì giữ nguyên.
# Không dùng thứ tự dòng loại từ của ECDICT (thử rồi: fair -> hội chợ, set -> chiều tà – sai).
# -------------------------------------------------------
import os, re
from dictlib import ROOT

CVDICT = os.path.normpath(os.path.join(ROOT, "../tu-dien-offline/_src/CVDICT.u8"))
ZH_POS = {"n": "n", "v": "v", "vt": "v", "vi": "v", "a": "adj", "adj": "adj", "ad": "adv", "adv": "adv", "prep": "prep",
          "conj": "conj", "pron": "pron", "num": "num", "int": "int", "art": "det", "aux": "modal"}
CLOSED = {"det", "prep", "conj", "pron", "modal", "num", "int"}  # từ chức năng: giữ thứ tự OVDP
# Nghĩa cổ / hiếm / văn chương / tiếng lóng không bao giờ được đưa lên đầu
RARE = re.compile(r"^\((thơ ca|từ cổ|cổ|từ hiếm|sử học|kinh thánh|tôn giáo|từ lóng|văn học|đùa cợt|thông tục|tiếng địa phương|pháp lý|hàng hải|quân sự|từ Mỹ,nghĩa Mỹ\), \(từ lóng)")
TONE_FIX = {"oà": "òa", "oá": "óa", "oả": "ỏa", "oã": "õa", "oạ": "ọa", "oè": "òe", "oé": "óe", "oẻ": "ỏe", "oẽ": "õe", "oẹ": "ọe",
            "uỳ": "ùy", "uý": "úy", "uỷ": "ủy", "uỹ": "ũy", "uỵ": "ụy"}


def load_cvdict():
    d = {}
    for line in open(CVDICT, encoding="utf-8"):
        if line.startswith("#"): continue
        m = re.match(r"(\S+) (\S+) \[[^\]]*\] /(.*)/", line)
        if not m: continue
        ms = [x.strip() for x in m.group(3).split("/") if x.strip() and not re.match(r"^(LT|bt|xem|biến thể|họ )", x.strip())]
        d.setdefault(m.group(2), []).extend(ms)
    return d


def norm(s):
    """Chữ thường + thống nhất vị trí dấu (thuỷ/thủy) + bỏ mọi ngoặc (kể cả lồng nhau)"""
    s = s.lower()
    for a, b in TONE_FIX.items(): s = s.replace(a, b)
    prev = None
    while prev != s:
        prev, s = s, re.sub(r"\([^()]*\)", " ", s)
    return s.replace("(", " ").replace(")", " ")


def syl(s):
    return s.split()


def zh_glosses(tr):
    """'n. 办公室, 部\\nvt. 装箱' -> {loại từ: [nghĩa Trung…]} theo thứ tự ECDICT"""
    out = {}
    for line in (tr or "").replace("\\n", "\n").split("\n"):
        m = re.match(r"\s*([a-z]+)\.\s*(.*)", line)
        if not m or m.group(1) not in ZH_POS: continue
        gl = [re.sub(r"[（(\[【][^）)\]】]*[）)\]】]", "", g).strip() for g in re.split(r"[,，;；]", m.group(2))]
        out.setdefault(ZH_POS[m.group(1)], []).extend(g for g in gl if g)
    return out


def pref_vi(row, pos_list, cv):
    """Nghĩa Việt phổ biến (đã chuẩn hoá) của 2 nghĩa Trung đầu, kèm trọng số: nghĩa Trung đầu = 2"""
    if not row: return []
    g = zh_glosses(row.get("translation", ""))
    p = next((x for x in pos_list if x in g), None) or next(iter(g), None)
    if not p: return []
    prefs = []
    for k, z in enumerate(g[p][:2]):
        vis = cv.get(z) or cv.get(re.sub(r"^(使|把|被|令|让)", "", z)) or cv.get(re.sub(r"(的|地)$", "", z)) or []
        for vi in vis[:3]:
            for one in re.split(r"[;,]", norm(vi)):
                if one.strip(): prefs.append((one.strip(), 2 - k))
    return prefs


def score(sense, prefs):
    """Điểm khớp = trọng số nghĩa Trung x10 + mức khớp (3 trùng/chứa đủ nửa, 1 trùng âm tiết >= 50%)"""
    if RARE.match(sense.strip()): return 0
    parts = [x.strip() for x in re.split(r"[,;]", norm(sense)) if x.strip()]
    best = 0
    for vi, w in prefs:
        a = syl(vi)
        for ph in parts:
            b = syl(ph)
            if vi == ph:
                st = 3
            elif min(len(a), len(b)) >= 2 and (vi in ph or ph in vi) and min(len(a), len(b)) / max(len(a), len(b)) > 0.5:
                st = 3
            else:
                sa, sb = set(a), set(b)
                st = 1 if sa and sb and len(sa & sb) / len(sa | sb) >= 0.5 else 0
            if st: best = max(best, w * 10 + st)
    return best


def split_top(sense):
    """Tách "cơ quan, sở, văn phòng (x, y)" theo dấu phẩy nằm NGOÀI ngoặc"""
    parts, cur, depth = [], "", 0
    for ch in sense:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0: parts.append(cur.strip()); cur = ""
        else: cur += ch
    parts.append(cur.strip())
    return [x for x in parts if x]


def front_part(sense, prefs):
    """Trong một nghĩa có nhiều cách nói, đưa cách nói khớp nghĩa phổ biến lên đầu: "cơ quan, sở, văn phòng" -> "văn phòng, cơ quan, sở" """
    parts = split_top(sense)
    if len(parts) < 2: return sense
    sc = [score(x, prefs) for x in parts]
    best = max(range(len(parts)), key=lambda i: (sc[i], -i))
    if sc[0] >= 20 or sc[best] < 23 or best == 0: return sense  # chỉ đảo khi cách nói đầu không khớp gì và cách nói kia khớp chắc
    return ", ".join([parts[best]] + [x for i, x in enumerate(parts) if i != best])


def rank(p, pos_list, row, cv):
    """Trả về (bản OVDP đã xếp lại, có thay đổi không). Chỉ đẩy lên khi khớp nghĩa Trung ĐẦU (điểm >= 20)."""
    if not p["secs"] or (pos_list and pos_list[0] in CLOSED): return p, False
    prefs = pref_vi(row, pos_list, cv)
    if not prefs: return p, False
    secs, moved = [], False
    for sp, senses in p["secs"]:
        sc = [score(s, prefs) for s, _ in senses]
        order = list(range(len(senses)))
        if sc:
            best = max(range(len(sc)), key=lambda i: (sc[i], -i))  # nghĩa khớp nhất (hoà thì lấy nghĩa đứng trước)
            if sc[best] >= 20 and best != 0 and sc[best] > sc[0]:  # chỉ đưa MỘT nghĩa lên đầu, giữ nguyên thứ tự còn lại
                order = [best] + [i for i in order if i != best]; moved = True
        new = [senses[i] for i in order]
        if new and score(new[0][0], prefs) >= 20:
            fp = front_part(new[0][0], prefs)
            if fp != new[0][0]: new[0] = (fp, new[0][1]); moved = True
        secs.append((sp, new))
    return {"ipa": p["ipa"], "fields": p["fields"], "secs": secs}, moved
