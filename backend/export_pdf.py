"""
export_pdf.py
Gera o PDF da avaliação (questões + gabarito) usando reportlab.
"""

from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, HRFlowable,
    Table, TableStyle, PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# Mapa de rótulos para exibição
TYPE_LABELS = {
    "multipla_escolha": "Múltipla Escolha",
    "verdadeiro_falso":  "Verdadeiro ou Falso",
    "lacuna":            "Complete a Lacuna",
    "conceitual":        "Conceitual",
    "dissertativa":      "Dissertativa",
}
DIFF_LABELS = {
    "facil":  "Fácil",
    "media":  "Médio",
    "dificil": "Difícil",
}
DIFF_COLORS = {
    "facil":  colors.HexColor("#16a34a"),
    "media":  colors.HexColor("#ca8a04"),
    "dificil": colors.HexColor("#dc2626"),
}


def _styles():
    """Define os estilos tipográficos do documento."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", fontSize=18, fontName="Helvetica-Bold",
                                textColor=colors.HexColor("#1e1b4b"), alignment=TA_CENTER, spaceAfter=4),
        "subtitle": ParagraphStyle("subtitle", fontSize=10, fontName="Helvetica",
                                   textColor=colors.HexColor("#6b7280"), alignment=TA_CENTER, spaceAfter=14),
        "section": ParagraphStyle("section", fontSize=13, fontName="Helvetica-Bold",
                                  textColor=colors.HexColor("#4f46e5"), spaceBefore=14, spaceAfter=6),
        "question": ParagraphStyle("question", fontSize=11, fontName="Helvetica-Bold",
                                   textColor=colors.HexColor("#1f2937"), spaceAfter=4, leading=15),
        "option": ParagraphStyle("option", fontSize=10, fontName="Helvetica",
                                 textColor=colors.HexColor("#374151"), leftIndent=16, spaceAfter=2),
        "answer": ParagraphStyle("answer", fontSize=10, fontName="Helvetica",
                                 textColor=colors.HexColor("#15803d"), leftIndent=12, spaceAfter=2),
        "meta": ParagraphStyle("meta", fontSize=8, fontName="Helvetica",
                               textColor=colors.HexColor("#9ca3af"), spaceAfter=6),
    }


def build_pdf(questions: list[dict], title: str = "Avaliação") -> bytes:
    """Gera o PDF com a prova (sem gabarito) e o gabarito comentado em páginas separadas."""
    buffer = BytesIO()
    doc    = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=2.5*cm, rightMargin=2.5*cm,
        topMargin=2.5*cm, bottomMargin=2.5*cm,
    )
    S       = _styles()
    story   = []

    # ---- Cabeçalho ----
    story.append(Paragraph(title, S["title"]))
    story.append(Paragraph("Gerado automaticamente pelo AvaliaIA", S["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4f46e5")))
    story.append(Spacer(1, 0.4*cm))

    # ---- Seção de questões ----
    story.append(Paragraph("QUESTÕES", S["section"]))

    for idx, q in enumerate(questions, start=1):
        tipo  = TYPE_LABELS.get(q.get("type", ""), q.get("type", ""))
        dif   = DIFF_LABELS.get(q.get("difficulty", ""), q.get("difficulty", ""))
        cor   = DIFF_COLORS.get(q.get("difficulty", ""), colors.gray)

        # Número + texto da questão
        story.append(Paragraph(f"{idx}. {q.get('question', '')}", S["question"]))
        story.append(Paragraph(f"Tipo: {tipo} &nbsp;|&nbsp; Dificuldade: {dif}", S["meta"]))

        # Alternativas (quando houver)
        options = q.get("options") or []
        for opt in options:
            story.append(Paragraph(f"&nbsp;&nbsp;{opt}", S["option"]))

        # Espaço para resposta dissertativa/conceitual
        if not options:
            story.append(Spacer(1, 1.5*cm))
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e5e7eb")))

        story.append(Spacer(1, 0.35*cm))

    # ---- Gabarito numa nova página ----
    story.append(PageBreak())
    story.append(Paragraph(f"{title} — GABARITO", S["title"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4f46e5")))
    story.append(Spacer(1, 0.4*cm))
    story.append(Paragraph("GABARITO COMENTADO", S["section"]))

    for idx, q in enumerate(questions, start=1):
        story.append(Paragraph(f"{idx}. {q.get('question', '')}", S["question"]))
        story.append(Paragraph(
            f"<b>Resposta:</b> {q.get('correct_answer', '')}",
            S["answer"],
        ))
        story.append(Spacer(1, 0.3*cm))

    doc.build(story)
    return buffer.getvalue()
