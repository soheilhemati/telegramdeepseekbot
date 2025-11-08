import os
import glob
import pickle
import sqlite3
import sys
import traceback
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader
from dotenv import load_dotenv
import requests
import numpy as np
import faiss
from openai import OpenAI


API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not API_KEY:
    raise SystemExit("ERROR: DEEPSEEK_API_KEY در .env تنظیم نشده است.")

client = OpenAI(api_key=API_KEY, base_url="https://api.deepseek.com/v1")

INDEX_FILE = "faiss.index"
META_FILE = "faiss_meta.pkl"
PDF_FOLDER = "pdfs"
URLS_FILE = "urls.txt"
DB_FILE = "data.db"


def chunk_text(text, size=800):
    text = (text or "").replace("\n", " ")
    return [
        text[i : i + size]
        for i in range(0, len(text), size)
        if text[i : i + size].strip()
    ]


def read_pdf(path):
    try:
        reader = PdfReader(path)
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages)
    except Exception as e:
        print(f"WARNING: خطا در خواندن PDF {path}: {e}")
        return ""


def read_url(url):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0 Safari/537.36"
        }
        r = requests.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for s in soup(["script", "style"]):
            s.decompose()
            return " ".join(
                [
                    p.get_text(" ", strip=True)
                    for p in soup.find_all(["p", "h1", "h2", "h3", "li"])
                ]
            )
    except Exception as e:
        print(f"WARNING: خطا در واکشی URL {url}: {e}")
        return ""


def read_db_messages(db_path):
    if not os.path.exists(db_path):
        return ""
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT text FROM messages")
        rows = cur.fetchall()
        conn.close()
        return "\n".join([r[0] for r in rows if r and r[0]])
    except Exception as e:
        print("WARNING: خطا در خواندن data.db:", e)
        return ""


def embed_texts(text_list, batch_size=32):
    embeddings = []
    for i in range(0, len(text_list), batch_size):
        batch = text_list[i : i + batch_size]
        resp = client.embeddings.create(model="deepseek-embedding", input=batch)
        embeddings.extend([d.embedding for d in resp.data])
    return embeddings


def build_index():
    docs = []

    # PDFs
    if os.path.isdir(PDF_FOLDER):
        for p in glob.glob(os.path.join(PDF_FOLDER, "*.pdf")):
            text = read_pdf(p)
            for c in chunk_text(text):
                docs.append(("PDF:" + os.path.basename(p), c))

    # URLs
    if os.path.exists(URLS_FILE):
        with open(URLS_FILE, encoding="utf-8") as f:
            for line in f:
                url = line.strip()
                if url:
                    text = read_url(url)
                    for c in chunk_text(text):
                        docs.append(("URL:" + url, c))

    # DB messages
    if os.path.exists(DB_FILE):
        db_text = read_db_messages(DB_FILE)
        for c in chunk_text(db_text):
            docs.append(("DB:" + DB_FILE, c))

    print("📄 تعداد قطعات استخراج‌شده:", len(docs))
    if not docs:
        print(
            "ERROR: هیچ سندی برای ایندکس یافت نشد. یک PDF یا URLs یا data.db اضافه کن."
        )
        return

    texts = [d[1] for d in docs]
    print("🔄 در حال ساخت embeddings ...")
    embeddings = embed_texts(texts)

    if not embeddings:
        print("ERROR: embeddings بازگشتی خالی بود.")
        return

    xb = np.array(embeddings, dtype="float32")
    print("DEBUG: xb.shape =", xb.shape)

    dim = xb.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(xb)

    faiss.write_index(index, INDEX_FILE)
    with open(META_FILE, "wb") as f:
        pickle.dump(docs, f)

    print("✅ ایندکس ساخته شد:", INDEX_FILE, META_FILE)


if __name__ == "__main__":
    build_index()
