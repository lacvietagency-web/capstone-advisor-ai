"""Kiểm tra trùng nội dung bài nộp — hai lớp.

Lớp 1, trùng nguyên văn: cắt bài thành cụm K=8 từ liên tiếp (shingle), băm crc32, giữ dấu vân tay theo
winnowing cửa sổ W=8 (Schleimer, Wilkerson, Aiken 2003 — thuật toán của MOSS). Đoạn chép y nguyên đủ dài
(~23 từ trở lên) chắc chắn bị bắt, không phụ thuộc đảo chương mục. % trùng = số từ của bài nằm trong đoạn trùng
chia tổng số từ (khác Jaccard: không bị loãng khi nguồn dài hơn bài nhiều lần).
Bỏ phần Tài liệu tham khảo và các cụm xuất hiện ở >= 5% đồ án trong kho (lời cam đoan, mẫu bìa, câu thủ tục).

Lớp 2, diễn đạt lại: chia bài thành đoạn ~60 từ, đổi sang vector bằng cùng mô hình Sentence-BERT của M4,
so với đoạn của các đồ án gần nhất. cos >= 0,88 mà không trùng nguyên văn = đổi câu chữ nhưng giữ ý.

Kho so sánh: kho văn bản đồ án khoá trước (MEDIA_ROOT/kho-van-ban, nạp bằng lệnh nap_kho_van_ban)
và bài nộp gần nhất của mọi SV khác.
"""

import gzip
import json
import re
import unicodedata
import zlib
from pathlib import Path

import numpy as np
from django.conf import settings

K = 8  # số từ mỗi cụm
W = 8  # cửa sổ winnowing (W <= K nên các cụm trùng liền nhau phủ kín đoạn chép)
COMMON_SHARE = 0.05  # cụm có ở >= 5% đồ án trong kho = câu mẫu, không tính trùng
CHUNK = 60  # số từ mỗi đoạn của lớp diễn đạt lại
PARA_THRESHOLD = 0.88
MAX_WORDS = 200_000
WORD = re.compile(r"\w+")


# ---------------------------------------------------------------- văn bản
def extract_text(path):
    """Chữ của tệp PDF / DOCX / TXT."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        import pypdf

        return "\n".join((p.extract_text() or "") for p in pypdf.PdfReader(path).pages)
    if ext == ".docx":
        import docx

        return "\n".join(p.text for p in docx.Document(path).paragraphs)
    return path.read_text(encoding="utf-8", errors="ignore")


def strip_references(text):
    """Bỏ phần Tài liệu tham khảo (tiêu đề cuối cùng, nằm ở 40% cuối bài) — trích dẫn giống nhau là bình thường."""
    hits = list(re.finditer(r"^\s*(DANH MỤC )?TÀI LIỆU THAM KHẢO\s*$", text, re.M | re.I))
    if hits and hits[-1].start() > 0.6 * len(text):
        return text[: hits[-1].start()]
    return text


def tokenize(text):
    """(từ viết thường, vị trí ký tự) — bỏ số trần (số trang, số hình) vì chúng xen giữa câu khi rút chữ PDF."""
    text = unicodedata.normalize("NFC", text)
    words, spans = [], []
    for m in WORD.finditer(text):
        w = m.group()
        if w.isdigit():
            continue
        words.append(w.lower())
        spans.append(m.span())
        if len(words) >= MAX_WORDS:
            break
    return words, spans


def shingles(words):
    """Mã băm crc32 của mọi cụm K từ (mảng uint32, phần tử i = cụm bắt đầu ở từ i)."""
    n = len(words) - K + 1
    if n <= 0:
        return np.zeros(0, dtype=np.uint32)
    return np.fromiter((zlib.crc32(" ".join(words[i : i + K]).encode()) for i in range(n)), np.uint32, n)


def winnow(h):
    """Dấu vân tay: trong mỗi cửa sổ W cụm liên tiếp giữ mã nhỏ nhất (lấy vị trí bên phải nếu bằng nhau)."""
    if len(h) <= W:
        return np.unique(h)
    win = np.lib.stride_tricks.sliding_window_view(h, W)
    pos = np.arange(len(win)) + (W - 1 - np.argmin(win[:, ::-1], axis=1))
    return np.unique(h[np.unique(pos)])


def prepare(text):
    """(từ, vị trí, mã băm mọi cụm) của một văn bản đã bỏ Tài liệu tham khảo."""
    words, spans = tokenize(strip_references(text))
    return words, spans, shingles(words)


# ---------------------------------------------------------------- kho văn bản khoá trước
def corpus_dir():
    return Path(settings.MEDIA_ROOT) / "kho-van-ban"


_corpus = {"mtime": None}


def load_corpus():
    """{"h": mã (đã sắp), "d": số thứ tự tài liệu, "common": mã câu mẫu, "docs": [...]} — nạp một lần, tự nạp lại khi
    lệnh nap_kho_van_ban ghi kho mới. Chưa nạp kho thì trả kho rỗng."""
    f = corpus_dir() / "index.npz"
    if not f.exists():
        return {"h": np.zeros(0, np.uint32), "d": np.zeros(0, np.int32), "common": np.zeros(0, np.uint32), "docs": []}
    if _corpus["mtime"] != f.stat().st_mtime:
        z = np.load(f)
        _corpus.update(
            h=z["h"],
            d=z["d"].astype(np.int32),
            common=z["common"],
            docs=json.loads((corpus_dir() / "docs.json").read_text(encoding="utf-8")),
            mtime=f.stat().st_mtime,
        )
    return _corpus


def corpus_text(i):
    return gzip.decompress((corpus_dir() / "texts" / f"{i}.txt.gz").read_bytes()).decode("utf-8")


def build_corpus(items, out=None):
    """items = [(văn bản, {"title", "year", "archived_id"})] → ghi index.npz, docs.json, texts/<i>.txt.gz.
    Trả số tài liệu, số dấu vân tay, số mã câu mẫu bị loại."""
    out = Path(out or corpus_dir())
    (out / "texts").mkdir(parents=True, exist_ok=True)
    hs, ds, docs = [], [], []
    for text, meta in items:
        body = strip_references(text)
        words, _ = tokenize(body)
        if len(words) < 1000:
            continue
        i = len(docs)
        fp = winnow(shingles(words))
        hs.append(fp)
        ds.append(np.full(len(fp), i, np.int32))
        docs.append({**meta, "i": i, "words": len(words)})
        (out / "texts" / f"{i}.txt.gz").write_bytes(gzip.compress(body.encode("utf-8")))
    h = np.concatenate(hs) if hs else np.zeros(0, np.uint32)
    d = np.concatenate(ds) if ds else np.zeros(0, np.int32)
    uniq, df = np.unique(h, return_counts=True)  # mỗi tài liệu góp 1 lần cho mỗi mã (winnow đã unique)
    common = uniq[df >= max(3, int(np.ceil(COMMON_SHARE * len(docs))))]
    keep = ~np.isin(h, common)
    h, d = h[keep], d[keep]
    order = np.argsort(h, kind="stable")
    np.savez(out / "index.npz", h=h[order], d=d[order].astype(np.uint16), common=common)
    (out / "docs.json").write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
    return len(docs), len(h), len(common)


# ---------------------------------------------------------------- so khớp
def _matches(sub_h, hs_sorted, docs_of):
    """{tài liệu: mảng vị trí cụm của bài trùng với tài liệu đó}. hs_sorted đã sắp tăng."""
    if not len(hs_sorted) or not len(sub_h):
        return {}
    left = np.searchsorted(hs_sorted, sub_h, "left")
    right = np.searchsorted(hs_sorted, sub_h, "right")
    hit = np.nonzero(right > left)[0]
    out = {}
    for p in hit:
        for doc in np.unique(docs_of[left[p] : right[p]]):
            out.setdefault(int(doc), []).append(int(p))
    return {doc: np.array(ps) for doc, ps in out.items()}


def _cover(n_words, positions):
    """Mảng đánh dấu từ nằm trong đoạn trùng. Bỏ cụm trùng lẻ loi (không có cụm trùng khác cách <= K) — cụm 8 từ
    phổ biến trùng tình cờ; đoạn chép thật cho nhiều cụm liền nhau."""
    cov = np.zeros(n_words, bool)
    ps = np.sort(positions)
    if len(ps) < 2:
        return cov
    gap = np.diff(ps)
    near = np.zeros(len(ps), bool)
    near[1:] |= gap <= K
    near[:-1] |= gap <= K
    for p in ps[near]:
        cov[p : p + K] = True
    return cov


def _runs(cov):
    """[(đầu, cuối)) các đoạn liên tục đánh dấu True, dài trước."""
    edges = np.diff(np.concatenate([[0], cov.astype(np.int8), [0]]))
    starts, ends = np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]
    return sorted(zip(starts.tolist(), ends.tolist(), strict=True), key=lambda r: r[0] - r[1])


def _snippet(text, spans, a, b, limit=70):
    """Đoạn chữ gốc của từ a..b (cắt bớt nếu dài; dòng chấm của mục lục thu lại thành "…")."""
    b = min(b, a + limit)
    s = text[spans[a][0] : spans[b - 1][1]]
    s = re.sub(r"\s*[.…·_]{4,}\s*", " … ", s)
    return re.sub(r"\s+", " ", s).strip() + ("…" if b - a >= limit else "")


def _source_snippet(src, run_hashes):
    """Đoạn tương ứng trong nguồn (src = (văn bản, từ, vị trí, mã cụm)). Một cụm có thể xuất hiện nhiều chỗ
    (VD mục lục và thân bài): chọn chỗ mà nhiều cụm tiếp theo của đoạn trùng cũng khớp nhất."""
    src_text, words, spans, h = src
    run = np.array(run_hashes[:60], dtype=np.uint32)
    best, best_score = None, 0
    for k in range(min(len(run), 8)):  # cụm đầu có thể là câu mẫu đã bị loại → thử vài cụm đầu
        for c in np.nonzero(h == run[k])[0][:50]:
            start = int(c) - k
            if start < 0:
                continue
            seg = h[start : start + len(run)]
            score = int((seg == run[: len(seg)]).sum())
            if score > best_score:
                best, best_score = start, score
        if best is not None:
            break
    if best is None:
        return ""
    return _snippet(src_text, spans, best, min(len(words), best + len(run_hashes) + K - 1))


def check(text, others=(), topic=None, semantic=None):
    """Kiểm tra một bài. others = [(nhãn nguồn dict, văn bản)] bài nộp của SV khác.
    Trả {similarity, paraphrase, report}."""
    body = strip_references(text)
    words, spans = tokenize(body)
    n = len(words)
    if n < 200:
        raise ValueError("Tệp gần như không có chữ (bản scan ảnh?) — hãy nộp PDF xuất từ Word.")
    sub_h = shingles(words)
    corpus = load_corpus()
    sub_h_eff = np.where(np.isin(sub_h, corpus["common"]), np.uint32(0), sub_h)  # câu mẫu: không khớp nguồn nào

    sources = [{"kind": "archive", **d} for d in corpus["docs"]]
    idx_h, idx_d = corpus["h"], corpus["d"]
    other_texts = {}
    if others:  # bài nộp của SV khác: thêm vào kho tạm (vài chục bài, tính ngay)
        hs, ds = [idx_h], [idx_d]
        for label, t in others:
            i = len(sources)
            sources.append({"kind": "submission", **label})
            other_texts[i] = strip_references(t)
            fp = winnow(shingles(tokenize(other_texts[i])[0]))
            hs.append(fp)
            ds.append(np.full(len(fp), i, np.int32))
        idx_h, idx_d = np.concatenate(hs), np.concatenate(ds)
        order = np.argsort(idx_h, kind="stable")
        idx_h, idx_d = idx_h[order], idx_d[order]

    per_doc = []
    total = np.zeros(n, bool)
    for doc, ps in _matches(sub_h_eff, idx_h, idx_d).items():
        cov = _cover(n, ps)
        k = int(cov.sum())
        if k:
            per_doc.append((k, doc, cov))
            total |= cov
    per_doc.sort(key=lambda x: -x[0])

    report_sources = []
    for k, doc, cov in per_doc[:5]:
        src = sources[doc]
        src_text = other_texts.get(doc) if src["kind"] == "submission" else corpus_text(src["i"])
        sw, ss = tokenize(src_text)
        parsed = (src_text, sw, ss, shingles(sw))
        passages, seen = [], set()
        for a, b in _runs(cov):
            snip = _snippet(body, spans, a, b)
            if snip in seen:  # bảng mẫu lặp lại (VD đặc tả use case) → chỉ hiện một lần
                continue
            seen.add(snip)
            run_h = [int(x) for x in sub_h[a : max(a + 1, b - K + 1)]]
            passages.append({"sub": snip, "src": _source_snippet(parsed, run_h)})
            if len(passages) == 3:
                break
        report_sources.append(
            {
                "kind": src["kind"],
                "title": src.get("title", ""),
                "year": src.get("year"),
                "who": src.get("who", ""),
                "percent": round(100 * k / n, 1),
                "passages": passages,
            }
        )

    use_sem = getattr(settings, "RECOMMEND_SEMANTIC", True) if semantic is None else semantic
    para = _paraphrase(body, words, spans, total, per_doc, sources, other_texts, topic) if use_sem else None
    return {
        "similarity": round(100 * total.sum() / n, 1),
        "paraphrase": None if para is None else para["percent"],
        "report": {
            "words": n,
            "corpus": len(corpus["docs"]),
            "others": len(others),
            "sources": report_sources,
            "paraphrase": None if para is None else para["items"],
        },
    }


# ---------------------------------------------------------------- lớp 2: diễn đạt lại
def _chunks(n):
    return [(a, min(n, a + CHUNK)) for a in range(0, n, CHUNK) if min(n, a + CHUNK) - a >= CHUNK // 2]


def _chunk_texts(text, spans, n):
    return [text[spans[a][0] : spans[b - 1][1]] for a, b in _chunks(n)]


def _doc_vectors(i, text):
    """(vector, chữ) các đoạn của tài liệu kho thứ i — vector nhớ ra đĩa, lần sau khỏi tính; i=None → văn bản text."""
    from recommend.engine import SemanticModel

    text = corpus_text(i) if text is None else text
    words, spans = tokenize(text)
    texts = _chunk_texts(text, spans, len(words))
    f = corpus_dir() / "emb" / f"{i}.npy" if i is not None else None
    if f and f.exists():
        v = np.load(f)
        if len(v) == len(texts):
            return v.astype(np.float32), texts
    v = SemanticModel.encode(texts) if texts else np.zeros((0, 384), np.float32)
    if f:
        f.parent.mkdir(parents=True, exist_ok=True)
        np.save(f, np.asarray(v, np.float16))
    return np.asarray(v, np.float32), texts


def _paraphrase(body, words, spans, covered, per_doc, sources, other_texts, topic):
    """Đoạn ~60 từ của bài gần nghĩa (cos >= 0,88) với đoạn của 3 nguồn trùng nhiều nhất + 3 đồ án khoá trước
    cùng chủ đề nhất (theo tên + mô tả đề tài), trừ đoạn đã tính là trùng nguyên văn."""
    from recommend.engine import SemanticModel

    n = len(words)
    cand = [doc for _, doc, _ in per_doc[:3]]
    archive = [s for s in sources if s["kind"] == "archive"]
    if topic is not None and archive:
        tv = SemanticModel.encode([f"{topic.title}. {topic.description}"])[0]
        tv_docs = np.array(SemanticModel.text_vectors([(f"kvb{s['i']}", s.get("title", "")) for s in archive]))
        for j in np.argsort(-(tv_docs @ tv))[:3]:
            if archive[j]["i"] not in cand:
                cand.append(archive[j]["i"])
    chunks = _chunks(n)
    todo = [(a, b) for a, b in chunks if covered[a:b].mean() < 0.5]
    if not cand or not todo:
        return {"percent": 0.0, "items": []}
    sub_v = SemanticModel.encode([body[spans[a][0] : spans[b - 1][1]] for a, b in todo])
    best = []  # (độ giống, đoạn bài, nguồn, đoạn nguồn)
    for doc in cand:
        src = sources[doc]
        v, texts = _doc_vectors(src["i"], None) if src["kind"] == "archive" else _doc_vectors(None, other_texts[doc])
        if not len(v):
            continue
        sims = sub_v @ v.T
        j = sims.argmax(axis=1)
        for r, (s, jj) in enumerate(zip(sims[np.arange(len(todo)), j], j, strict=True)):
            if s >= PARA_THRESHOLD:
                best.append((float(s), r, src, texts[jj]))
    hit = {}
    for s, r, src, t in sorted(best, key=lambda x: -x[0]):
        hit.setdefault(r, (s, src, t))
    words_hit = sum(todo[r][1] - todo[r][0] for r in hit)
    items = [
        {
            "score": round(s, 2),
            "title": src.get("title", ""),
            "kind": src["kind"],
            "sub": _snippet(body, spans, *todo[r]),
            "src": re.sub(r"\s+", " ", t).strip()[:500],
        }
        for r, (s, src, t) in sorted(hit.items(), key=lambda x: -x[1][0])[:10]
    ]
    return {"percent": round(100 * words_hit / n, 1), "items": items}
