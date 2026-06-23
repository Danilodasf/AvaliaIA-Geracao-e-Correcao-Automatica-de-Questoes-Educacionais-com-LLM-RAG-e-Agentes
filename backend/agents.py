"""
agents.py
Agentes LangGraph: gerador, revisor, corretor e resumidor.
"""

import os
import json
from typing import TypedDict

from dotenv import load_dotenv
from openai import OpenAI
from langgraph.graph import StateGraph, END

from rag import get_all_chunks, retrieve

load_dotenv()

_client = None
MODEL = "gpt-4o-mini"


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY não definida. Verifique o arquivo .env")
        _client = OpenAI(api_key=api_key)
    return _client


# ---------------------------------------------------------------------------
# Helper: chama o modelo e retorna JSON parseado
# ---------------------------------------------------------------------------

def _chat_json(system_prompt: str, user_prompt: str) -> dict:
    """Chama o modelo exigindo resposta em JSON e faz o parsing."""
    response = _get_client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.4,
    )
    return json.loads(response.choices[0].message.content)


def _chat_text(system_prompt: str, user_prompt: str) -> str:
    """Chama o modelo e retorna texto livre."""
    response = _get_client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        temperature=0.4,
    )
    return response.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Grafo 1: Geração + Revisão de questões
# ---------------------------------------------------------------------------

class GenState(TypedDict):
    material:        str
    n_questions:     int
    question_types:  list[str]
    difficulties:    list[str]
    questions:       list[dict]
    review_feedback: str
    approved:        bool
    attempts:        int


def _build_generator_system(question_types: list[str], difficulties: list[str]) -> str:
    """Monta o system prompt do gerador com base nos filtros escolhidos."""
    tipos_str       = ", ".join(question_types)
    dific_str       = ", ".join(difficulties)
    return f"""Você é um agente especialista em elaboração de avaliações educacionais de alto nível.
Gere questões SOMENTE dos tipos: {tipos_str}.
Gere questões SOMENTE nos níveis de dificuldade: {dific_str}.
Base-se no material fornecido como referência principal.

=== CRITÉRIOS OBRIGATÓRIOS POR NÍVEL DE DIFICULDADE ===

FÁCIL:
- Testa memorização e reconhecimento direto de conceitos do material.
- Enunciado curto e direto (1-2 linhas).
- Apenas uma alternativa claramente correta; as demais são visivelmente incorretas.
- Não exige raciocínio elaborado.

MÉDIA:
- Testa compreensão, interpretação e aplicação do conteúdo — NÃO apenas memorização.
- Enunciado apresenta um contexto ou situação que exige raciocínio (2-4 linhas).
- As alternativas incorretas devem ser plausíveis e conter erros sutis (conceito trocado, valor errado, relação invertida).
- O aluno precisa entender o "porquê", não apenas lembrar o "o quê".

DIFÍCIL:
- Testa análise crítica, síntese e avaliação — nível superior de cognição (Bloom: analisar, avaliar, criar).
- Enunciado OBRIGATORIAMENTE longo (mínimo 4-6 linhas): apresente um cenário, caso prático, trecho de texto, dados ou situação-problema detalhada.
- As alternativas devem ser ALTAMENTE ILUSIVAS: todas devem parecer corretas à primeira vista. Use afirmações parcialmente verdadeiras, inversões sutis de causa/efeito, generalizações incorretas ou exceções mal aplicadas.
- Pode e DEVE usar conhecimento complementar (teorias, autores, exemplos históricos ou científicos) que vá além do material, desde que relacionado ao tema.
- Exija que o aluno elimine distratores por raciocínio refinado, não por eliminação óbvia.
- NÃO use alternativas absurdas ou visivelmente erradas em questões difíceis.
- Para multipla_escolha DIFÍCIL: gere 5 alternativas (A a E).

=== FORMATO DE RESPOSTA (JSON) ===
{{
  "questions": [
    {{
      "type": "multipla_escolha" | "verdadeiro_falso" | "lacuna" | "conceitual" | "dissertativa",
      "question": "texto da questão",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct_answer": "resposta correta ou gabarito completo",
      "difficulty": "facil" | "media" | "dificil"
    }}
  ]
}}

=== OBSERVAÇÕES TÉCNICAS ===
- "options" só para multipla_escolha, verdadeiro_falso e lacuna; caso contrário lista vazia.
- verdadeiro_falso: options = ["Verdadeiro", "Falso"].
- lacuna: a questão deve ter ___ no lugar da palavra omitida.
- Distribua as questões proporcionalmente entre os níveis solicitados: {dific_str}.
"""



REVIEWER_SYSTEM = """Você é um agente revisor pedagógico. Avalie as questões quanto a:
- Clareza e correção gramatical
- Diversidade de temas (sem redundância)
- Adequação do nível de dificuldade solicitado
Responda em JSON:
{
  "approved": true | false,
  "feedback": "o que melhorar (ou 'ok' se aprovado)"
}
"""


def generate_questions_node(state: GenState) -> GenState:
    """Gera questões respeitando tipos e dificuldades selecionados."""
    system  = _build_generator_system(state["question_types"], state["difficulties"])
    feedback = state.get("review_feedback", "")

    user_prompt = f"Material:\n{state['material'][:8000]}\n\nGere {state['n_questions']} questões."
    if feedback and feedback != "ok":
        user_prompt += f"\n\nAjuste pedido pelo revisor: {feedback}"

    result = _chat_json(system, user_prompt)
    state["questions"] = result.get("questions", [])
    state["attempts"]  = state.get("attempts", 0) + 1
    return state


def review_questions_node(state: GenState) -> GenState:
    """Avalia as questões geradas e decide se aprova ou pede ajustes."""
    questions_str = json.dumps(state["questions"], ensure_ascii=False, indent=2)
    result = _chat_json(REVIEWER_SYSTEM, f"Questões:\n{questions_str}")
    state["approved"]        = result.get("approved", False)
    state["review_feedback"] = result.get("feedback", "")
    return state


def should_continue(state: GenState) -> str:
    """Encerra se aprovado ou se atingiu o limite de 3 tentativas."""
    if state["approved"] or state["attempts"] >= 3:
        return "end"
    return "retry"


def build_generation_graph():
    """Monta o grafo: gera → revisa → (retry ou end)."""
    g = StateGraph(GenState)
    g.add_node("generate", generate_questions_node)
    g.add_node("review",   review_questions_node)
    g.set_entry_point("generate")
    g.add_edge("generate", "review")
    g.add_conditional_edges("review", should_continue, {"retry": "generate", "end": END})
    return g.compile()


_generation_graph = build_generation_graph()


def run_generation(
    n_questions:    int       = 5,
    question_types: list[str] = None,
    difficulties:   list[str] = None,
    collection:     str       = "geral",
) -> dict:
    """Executa geração + revisão e retorna as questões aprovadas."""
    if question_types is None:
        question_types = ["multipla_escolha", "dissertativa"]
    if difficulties is None:
        difficulties = ["facil", "media", "dificil"]

    chunks = get_all_chunks(collection)
    if not chunks:
        raise ValueError("Nenhum material indexado. Faça upload de um PDF primeiro.")

    initial: GenState = {
        "material":        "\n\n".join(chunks),
        "n_questions":     n_questions,
        "question_types":  question_types,
        "difficulties":    difficulties,
        "questions":       [],
        "review_feedback": "",
        "approved":        False,
        "attempts":        0,
    }

    final = _generation_graph.invoke(initial)
    return {
        "questions": final["questions"],
        "approved":  final["approved"],
        "attempts":  final["attempts"],
        "feedback":  final["review_feedback"],
    }


# ---------------------------------------------------------------------------
# Agente 2: Corretor com RAG
# ---------------------------------------------------------------------------

CORRECTOR_SYSTEM = """Você é um agente corretor de avaliações.
Compare a resposta do aluno com o gabarito e com o trecho do material (via RAG).
Atribua nota de 0 a 10 e dê feedback construtivo e específico.
Responda em JSON:
{
  "score": número de 0 a 10 (pode ser decimal),
  "feedback": "feedback direto e útil para o aluno"
}
"""


def grade_answer(question: str, correct_answer: str, student_answer: str, collection: str = "geral") -> dict:
    """Corrige a resposta usando gabarito e contexto recuperado via RAG."""
    chunks  = retrieve(question, collection=collection, k=3)
    context = "\n---\n".join(chunks) if chunks else "(sem contexto adicional)"

    user_prompt = (
        f"Questão: {question}\n\n"
        f"Gabarito: {correct_answer}\n\n"
        f"Contexto do material (RAG):\n{context}\n\n"
        f"Resposta do aluno: {student_answer}"
    )

    result = _chat_json(CORRECTOR_SYSTEM, user_prompt)
    return {
        "score":    result.get("score", 0),
        "feedback": result.get("feedback", ""),
    }


# ---------------------------------------------------------------------------
# Agente 3: Resumidor de pontos-chave
# ---------------------------------------------------------------------------

SUMMARIZER_SYSTEM = """Você é um agente especialista em síntese de conteúdo educacional.
Leia o material e extraia os pontos mais importantes para estudo.
Responda em JSON:
{
  "title": "título inferido do material",
  "summary": "parágrafo de 3 a 5 linhas resumindo o conteúdo geral",
  "key_points": ["ponto 1", "ponto 2", "ponto 3", ...],
  "key_concepts": ["conceito A", "conceito B", ...]
}
"""


def summarize_material(collection: str = "geral") -> dict:
    """Gera resumo e pontos-chave do material indexado."""
    chunks = get_all_chunks(collection)
    if not chunks:
        raise ValueError("Nenhum material indexado. Faça upload de um PDF primeiro.")

    material = "\n\n".join(chunks)[:10000]
    result   = _chat_json(SUMMARIZER_SYSTEM, f"Material:\n{material}")
    return {
        "title":        result.get("title", "Material"),
        "summary":      result.get("summary", ""),
        "key_points":   result.get("key_points", []),
        "key_concepts": result.get("key_concepts", []),
    }
