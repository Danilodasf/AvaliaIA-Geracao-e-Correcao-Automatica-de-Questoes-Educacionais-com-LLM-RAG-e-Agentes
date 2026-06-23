"""
db.py
Persistência em SQLite: histórico de avaliações geradas e correções feitas.
"""

import sqlite3
import json
from datetime import datetime, timezone

DB_PATH = "./avaliaia.db"


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Cria as tabelas se não existirem."""
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS avaliacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                collection TEXT,
                criado_em TEXT,
                questoes_json TEXT,
                approved INTEGER,
                attempts INTEGER
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS correcoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                avaliacao_id INTEGER,
                questao_idx INTEGER,
                resposta_aluno TEXT,
                score REAL,
                feedback TEXT,
                criado_em TEXT
            )
        """)


init_db()


def save_evaluation(collection: str, questions: list[dict], approved: bool, attempts: int) -> int:
    """Salva uma avaliação gerada e retorna o id."""
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO avaliacoes (collection, criado_em, questoes_json, approved, attempts) "
            "VALUES (?, ?, ?, ?, ?)",
            (collection, datetime.now(timezone.utc).isoformat(), json.dumps(questions, ensure_ascii=False), int(approved), attempts),
        )
        return cur.lastrowid


def save_correction(avaliacao_id: int, questao_idx: int, resposta: str, score: float, feedback: str):
    """Salva o resultado de uma correção."""
    with _conn() as conn:
        conn.execute(
            "INSERT INTO correcoes (avaliacao_id, questao_idx, resposta_aluno, score, feedback, criado_em) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (avaliacao_id, questao_idx, resposta, score, feedback, datetime.now(timezone.utc).isoformat()),
        )


def list_evaluations(collection: str | None = None) -> list[dict]:
    """Lista avaliações salvas (todas ou filtradas por coleção/disciplina)."""
    with _conn() as conn:
        if collection:
            rows = conn.execute(
                "SELECT * FROM avaliacoes WHERE collection = ? ORDER BY id DESC", (collection,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM avaliacoes ORDER BY id DESC").fetchall()

    result = []
    for r in rows:
        result.append({
            "id": r["id"],
            "collection": r["collection"],
            "criado_em": r["criado_em"],
            "questions": json.loads(r["questoes_json"]),
            "approved": bool(r["approved"]),
            "attempts": r["attempts"],
        })
    return result


def get_evaluation(avaliacao_id: int) -> dict | None:
    """Busca uma avaliação pelo id, incluindo correções já feitas."""
    with _conn() as conn:
        row = conn.execute("SELECT * FROM avaliacoes WHERE id = ?", (avaliacao_id,)).fetchone()
        if not row:
            return None
        corr_rows = conn.execute(
            "SELECT * FROM correcoes WHERE avaliacao_id = ? ORDER BY id", (avaliacao_id,)
        ).fetchall()

    return {
        "id": row["id"],
        "collection": row["collection"],
        "criado_em": row["criado_em"],
        "questions": json.loads(row["questoes_json"]),
        "approved": bool(row["approved"]),
        "attempts": row["attempts"],
        "corrections": [
            {
                "questao_idx": c["questao_idx"],
                "resposta_aluno": c["resposta_aluno"],
                "score": c["score"],
                "feedback": c["feedback"],
            }
            for c in corr_rows
        ],
    }
