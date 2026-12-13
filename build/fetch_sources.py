# Tải các nguồn dữ liệu mở vào _src/ (chạy một lần, cần internet).
# python -I build/fetch_sources.py
import os, sys, shutil, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "_src")
NG = "https://www.newgeneralservicelist.com/s/"
OLP = "https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/"
FILES = {
    # CEFR-J (Tono Lab, TUFS – miễn phí, ghi nguồn) + Octanove C1/C2 (CC BY-SA 4.0)
    "cefrj/cefrj-vocabulary-profile-1.5.csv": OLP + "cefrj-vocabulary-profile-1.5.csv",
    "cefrj/octanove-vocabulary-profile-c1c2-1.0.csv": OLP + "octanove-vocabulary-profile-c1c2-1.0.csv",
    "cefrj/cefrj-grammar-profile-20180315.csv": OLP + "cefrj-grammar-profile-20180315.csv",
    # NGSL family (Browne, Culligan, Phillips – CC BY-SA 4.0)
    "ngsl/NGSL_12_stats.csv": NG + "NGSL_12_stats.csv",
    "ngsl/NGSL_12_lemmatized_for_teaching.csv": NG + "NGSL_12_lemmatized_for_teaching.csv",
    "ngsl/TSL_12_stats.csv": NG + "TSL_12_stats.csv",
    "ngsl/TSL_12_lemmatized_for_teaching.csv": NG + "TSL_12_lemmatized_for_teaching.csv",
    "ngsl/NAWL_12_lemmatized_for_teaching.csv": NG + "NAWL_12_lemmatized_for_teaching.csv",
    "ngsl/NAWL_12_with_en_definitions.csv": NG + "NAWL_12_with_en_definitions.csv",
    # ECDICT (MIT) – phiên âm, tần suất, dạng biến đổi
    "ecdict/ecdict.csv": "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv",
    # CMUdict (BSD-2) – chỉ dùng khi build để kiểm/bổ sung dấu trọng âm, không đưa vào file HTML
    "cmudict/cmudict.dict": "https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict",
    # Britfone 3.0.1 (MIT) – phiên âm giọng Anh RP, ưu tiên hơn ECDICT cho các từ có trong đó
    "britfone/britfone.main.3.0.1.csv": "https://raw.githubusercontent.com/JoseLlarena/Britfone/master/britfone.main.3.0.1.csv",
    "britfone/LICENSE.txt": "https://raw.githubusercontent.com/JoseLlarena/Britfone/master/LICENSE.txt",
    # Từ tiếng Việt trong Wiktionary tiếng Anh (kaikki.org, CC BY-SA) – chỉ dùng khi build để đối chiếu nghĩa
    "kaikki/kaikki.org-dictionary-Vietnamese.jsonl": "https://kaikki.org/dictionary/Vietnamese/kaikki.org-dictionary-Vietnamese.jsonl",
    "ecdict/wordroot.txt": "https://raw.githubusercontent.com/skywind3000/ECDICT/master/wordroot.txt",
    # Tatoeba (CC BY 2.0 FR) – cặp câu Anh–Việt
    "tatoeba/eng-vie_links.tsv.bz2": "https://downloads.tatoeba.org/exports/per_language/eng/eng-vie_links.tsv.bz2",
}
# Câu Tatoeba tiếng Anh/Việt đã tải sẵn cho dự án HSK – chép lại thay vì tải
REUSE = {
    "tatoeba/eng_sentences.tsv.bz2": "../hsk-offline/_src/tatoeba/eng_sentences.tsv.bz2",
    "tatoeba/vie_sentences.tsv.bz2": "../hsk-offline/_src/tatoeba/vie_sentences.tsv.bz2",
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for rel, url in FILES.items():
        dst = os.path.join(SRC, rel)
        if os.path.exists(dst) and os.path.getsize(dst) > 0 and "--force" not in sys.argv:
            print("có sẵn", rel); continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        print("tải", rel, "…", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=300) as r, open(dst + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(dst + ".part", dst)
        print("  ", os.path.getsize(dst), "byte")
    for rel, src in REUSE.items():
        dst = os.path.join(SRC, rel); src = os.path.normpath(os.path.join(ROOT, src))
        if not os.path.exists(dst):
            shutil.copy(src, dst); print("chép", rel)


if __name__ == "__main__":
    main()
