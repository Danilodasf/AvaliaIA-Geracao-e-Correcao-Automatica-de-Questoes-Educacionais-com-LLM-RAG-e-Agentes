"""
main.py
API FastAPI: upload, resumo, geração de questões, correção e exportação.
"""

import os, shutil, tempfile

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from dotenv import load_dotenv

from pdf_loader import process_pdf
from rag import index_chunks, list_collections
from agents import run_generation, grade_answer, summarize_material
from export_pdf import build_pdf

load_dotenv()

app = FastAPI(title="AvaliaIA API")

# Permite chamadas do frontend local
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------------------------------------------------------------------------
# Schemas de entrada
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    n_questions:    int       = 5
    question_types: list[str] = ["multipla_escolha", "dissertativa"]
    difficulties:   list[str] = ["facil", "media", "dificil"]
    collection:     str       = "geral"

class GradeRequest(BaseModel):
    question:       str
    correct_answer: str
    student_answer: str
    collection:     str = "geral"

class ExportRequest(BaseModel):
    questions: list[dict]
    title:     str = "Avaliação"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    """Verifica se a API está no ar."""
    return {"status": "ok", "service": "AvaliaIA API"}


@app.post("/upload")
async def upload_pdf(file: UploadFile = File(...), collection: str = "geral"):
    """Recebe um PDF, extrai o texto e indexa no banco vetorial."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Envie um arquivo PDF.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        chunks    = process_pdf(tmp_path)
        n_indexed = index_chunks(chunks, collection=collection, reset=True)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        os.unlink(tmp_path)

    return {"message": "Material indexado com sucesso.", "chunks_indexed": n_indexed, "collection": collection}


@app.get("/collections")
def collections():
    """Lista os materiais já indexados."""
    return {"collections": list_collections()}


@app.post("/summarize")
def summarize(collection: str = "geral"):
    """Gera resumo e pontos-chave do material indexado."""
    try:
        return summarize_material(collection)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/generate")
def generate(req: GenerateRequest):
    """Gera questões filtradas por tipo e dificuldade, com revisão automática."""
    try:
        return run_generation(
            n_questions    = req.n_questions,
            question_types = req.question_types,
            difficulties   = req.difficulties,
            collection     = req.collection,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/grade")
def grade(req: GradeRequest):
    """Corrige a resposta do aluno com base no gabarito e no material (RAG)."""
    return grade_answer(req.question, req.correct_answer, req.student_answer, req.collection)


@app.post("/export-pdf")
def export_pdf(req: ExportRequest):
    """Exporta as questões e gabarito em PDF para download."""
    pdf_bytes = build_pdf(req.questions, req.title)
    return Response(
        content    = pdf_bytes,
        media_type = "application/pdf",
        headers    = {"Content-Disposition": f'attachment; filename="avaliacao.pdf"'},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
