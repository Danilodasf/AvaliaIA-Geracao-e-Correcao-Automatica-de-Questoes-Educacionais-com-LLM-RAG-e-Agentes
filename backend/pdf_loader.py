"""
pdf_loader.py
Extrai texto de um PDF e divide em chunks para indexação no RAG.
"""

import pdfplumber


def extract_text(pdf_path: str) -> str:
    """Extrai todo o texto de um PDF."""
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """
    Divide o texto em chunks com sobreposição (em caracteres).
    chunk_size ~800 chars ~ 150-200 tokens, bom para slides/PDFs curtos.
    """
    chunks = []
    start = 0
    text = text.strip()
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap

    return chunks


def process_pdf(pdf_path: str) -> list[str]:
    """Pipeline completo: extrai texto e retorna chunks prontos para indexação."""
    raw_text = extract_text(pdf_path)
    if not raw_text.strip():
        raise ValueError("Não foi possível extrair texto do PDF (arquivo vazio ou escaneado).")
    return chunk_text(raw_text)
