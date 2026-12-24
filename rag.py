from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel


def load_chunks(files, size=1200, overlap=200):
    chunks = []
    for f in files:
        for page_no, page in enumerate(PdfReader(f).pages, start=1):
            text = " ".join((page.extract_text() or "").split())
            for start in range(0, len(text), size - overlap):
                chunks.append({"file": f.name, "page": page_no,
                               "text": text[start:start + size]})
    return chunks


def search(query, chunks, k=6):
    vec = TfidfVectorizer(stop_words="english")
    matrix = vec.fit_transform([c["text"] for c in chunks])
    scores = linear_kernel(vec.transform([query]), matrix)[0]
    return [chunks[i] for i in scores.argsort()[::-1][:k] if scores[i] > 0]


def spread(chunks, n=8):
    step = max(1, len(chunks) / n)
    return [chunks[int(i * step)] for i in range(min(n, len(chunks)))]
