# AvaliaIA

AvaliaIA é uma aplicação web que automatiza a criação, revisão e correção de avaliações educacionais. O professor faz o upload de um material em PDF, e a plataforma usa inteligência artificial para gerar questões calibradas por tipo e dificuldade, revisar automaticamente as questões geradas, corrigir respostas abertas dos alunos e exportar a prova finalizada em PDF.

---

## Como funciona

O fluxo principal da aplicação segue quatro etapas:

1. **Upload do material**: o PDF é enviado ao backend, onde o texto é extraído e dividido em chunks de aproximadamente 800 caracteres. Esses chunks são transformados em vetores semânticos (embeddings) pelo modelo `all-MiniLM-L6-v2` e armazenados no ChromaDB, formando uma coleção pesquisável.

2. **Geração de questões**: um agente especialista (via GPT-4o mini) lê o material indexado e gera as questões conforme os filtros escolhidos. Um segundo agente revisor avalia clareza, diversidade de temas e adequação de dificuldade. Se as questões não forem aprovadas, o processo se repete automaticamente por até três tentativas. Esse ciclo é orquestrado com LangGraph.

3. **Correção de respostas**: quando o aluno responde a uma questão dissertativa, o agente corretor compara a resposta com o gabarito e também consulta o material original via RAG (Retrieval-Augmented Generation) para embasar a nota e o feedback.

4. **Exportação em PDF**: as questões aprovadas podem ser exportadas como um documento PDF formatado, contendo a prova na primeira parte e o gabarito comentado em uma segunda seção separada por quebra de página.

---

## Arquitetura

```
avaliaia/
├── start.py              # Inicia frontend e backend simultaneamente
├── frontend/
│   └── index.html        # Interface web (HTML + CSS + JS puros)
└── backend/
    ├── main.py           # API FastAPI com todos os endpoints
    ├── agents.py         # Agentes LangGraph (gerador, revisor, corretor, resumidor)
    ├── rag.py            # Banco vetorial ChromaDB e busca semântica
    ├── pdf_loader.py     # Extração de texto e chunking de PDFs
    ├── export_pdf.py     # Geração do PDF da avaliação com ReportLab
    ├── db.py             # Persistência em SQLite (histórico de avaliações)
    └── requirements.txt
```

O frontend é servido como arquivos estáticos pela biblioteca padrão do Python na porta 3000. O backend roda com Uvicorn na porta 8000.

---

## Tipos de questao suportados

| Tipo              | Descricao                                              |
|-------------------|--------------------------------------------------------|
| `multipla_escolha`| 4 alternativas (ou 5 no nivel dificil)                 |
| `verdadeiro_falso`| Afirmacao para ser julgada como verdadeira ou falsa    |
| `lacuna`          | Frase com espaco em branco para preenchimento          |
| `conceitual`      | Definicao ou explicacao de um conceito do material     |
| `dissertativa`    | Resposta aberta, avaliada pelo agente corretor via RAG |

---

## Niveis de dificuldade

- **Facil**: testa memorização direta. Enunciado curto, distratores óbvios.
- **Medio**: testa compreensão e aplicação. Distratores plausíveis com erros sutis.
- **Dificil**: testa análise crítica e síntese. Enunciado longo com cenário ou caso prático, distratores altamente ilusivos, podendo extrapolar o material com conhecimento complementar relacionado.

---

## Endpoints da API

| Método | Rota           | Descricao                                                   |
|--------|----------------|-------------------------------------------------------------|
| GET    | `/`            | Verifica se a API esta no ar                                |
| POST   | `/upload`      | Envia um PDF e indexa o conteudo no banco vetorial          |
| GET    | `/collections` | Lista os materiais ja indexados                             |
| POST   | `/summarize`   | Gera resumo e pontos-chave do material de uma colecao       |
| POST   | `/generate`    | Gera questoes com revisao automatica por agente             |
| POST   | `/grade`       | Corrige a resposta de um aluno com nota e feedback          |
| POST   | `/export-pdf`  | Exporta as questoes e gabarito em PDF para download         |

A documentação interativa da API fica disponível em `http://localhost:8000/docs` após iniciar o backend.

---

## Requisitos

- Python 3.10 ou superior
- Uma chave de API da OpenAI

---

## Configuracao

Antes de iniciar, crie o arquivo `backend/.env` com o seguinte conteúdo:

```env
OPENAI_API_KEY=sk-...
```

---

## Instalacao e execucao

```bash
# Instale as dependências do backend
cd backend
pip install -r requirements.txt
cd ..

# Inicie o frontend e o backend juntos
python start.py
```

Após a inicialização:

- **Frontend**: http://localhost:3000
- **Backend / API**: http://localhost:8000
- **Documentacao da API**: http://localhost:8000/docs

---

## Dependencias principais

| Pacote                 | Funcao                                              |
|------------------------|-----------------------------------------------------|
| `fastapi`              | Framework da API REST                               |
| `uvicorn`              | Servidor ASGI para o FastAPI                        |
| `pdfplumber`           | Extracao de texto de PDFs                           |
| `chromadb`             | Banco vetorial para armazenamento dos embeddings    |
| `sentence-transformers`| Geracao de embeddings locais (all-MiniLM-L6-v2)    |
| `openai`               | Cliente para o modelo GPT-4o mini                  |
| `langgraph`            | Orquestracao dos agentes em grafo de estados        |
| `langchain-core`       | Primitivas base para o LangGraph                   |
| `reportlab`            | Geracao do PDF de exportacao                        |
| `python-dotenv`        | Leitura das variaveis de ambiente do arquivo .env   |

---

## Observacoes

- O banco vetorial (ChromaDB) é persistido localmente em `backend/chroma_db/`. Cada upload sobrescreve a coleção correspondente, mantendo sempre o material mais recente.
- O histórico de avaliações geradas e correções realizadas é salvo automaticamente em `backend/avaliaia.db` (SQLite), sem necessidade de configuração adicional.
- PDFs escaneados (imagens sem texto selecionável) não são suportados. O material deve ter texto extraível.
- O modelo de linguagem utilizado é o `gpt-4o-mini`. Para alterar, basta modificar a constante `MODEL` em `backend/agents.py`.
