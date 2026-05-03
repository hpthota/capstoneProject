---
name: RAG Assistant Locked Requirements
overview: Lock project requirements and constraints from your answers and rubric so implementation can begin with minimal ambiguity and maximum scoring alignment.
todos:
  - id: freeze-data-plan
    content: Finalize 5 public documents and source links with quality checks
    status: completed
  - id: define-project-structure
    content: Set module layout for ingestion, retrieval, chat loop, memory, and UI
    status: completed
  - id: implement-ingestion
    content: Implement ingest pipeline with chunking, embeddings, and FAISS persistence
    status: completed
  - id: implement-chat
    content: Implement grounded chat with retrieval, strict refusal, and persisted memory
    status: completed
  - id: add-streamlit-bonus
    content: Add Streamlit interface reusing core chat pipeline
    status: completed
  - id: validate-with-conversations
    content: Prepare 5+ conversation logs demonstrating normal, follow-up, and refusal cases
    status: completed
  - id: write-readme
    content: Write complete README with setup, run flow, env vars, and source links
    status: completed
isProject: false
---

# Locked Requirements for RAG Assistant

## Source Inputs

- Base requirement: [Project Requirement.txt](/Users/h0t01cp/Documents/IITM Agentic AI/Week 18 Graded Assignment/Project Requirement.txt)
- Grading rubric: shared in chat (100-point rubric across architecture, retrieval, prompting, context, code quality, docs)

## Final Scope (Locked)

- Build a **retail-domain RAG conversational assistant** using **mixed document types/topics** (returns, shipping, product/help policies).
- Use **publicly available documents** (not restricted to official-only sources).
- Include **5 documents** in final dataset.
- Must run as a **local Python project**.
- Provide **CLI chatbot + Streamlit UI (bonus)**.
- Use **OpenAI API directly** (no alternative provider wrappers).
- Use **LangChain** and modular Python code.
- Use **FAISS** for local vector store.
- Chat should work from **locally ingested documents at runtime** (no runtime web fetch dependency).

## Behavior Requirements (Locked)

- Enforce strict grounding: answers only from retrieved chunks.
- If unsupported, return **exactly**:
  - `I don’t have enough information in the provided documents.`
- Retrieval strictness: **very strict refusal policy** when support is weak.
- Conversation memory: **persist locally across runs**.
- Citations: **not required** in final answers.

## Data/Content Quality Rules (Locked)

- If PDF extraction quality is poor, **replace that document** with a cleaner public source.
- Keep ingestion corpus stable and versioned in local project folders.

## Configurability Level (Locked)

Moderate configurability required via CLI/env/config:

- Document folder path
- FAISS index output path
- Chunk size and overlap
- Top-k retrieval value
- Model names
- Retrieval/refusal threshold(s)
- Memory storage file path

## Evidence & Evaluation Deliverables (Locked)

- Mandatory files:
  - `ingest.py`
  - `chatbot.py` or `app.py`
  - `README.md`
  - Sample conversation logs/screenshots
- Sample evidence depth: **5+ conversations**.
- Evaluation style: **manual examples only** (no mandatory automated benchmark).
- Quality priority: **RAG quality/refusal correctness** over UI/doc polish.

## Score-Driven Acceptance Targets (From Rubric)

- Architecture (20): clear ingest → index → retrieve → generate, with clean separation between ingestion and chat modules.
- Retrieval quality (25): consistently relevant chunks; answers demonstrably grounded; robust refusal for missing context.
- Prompting (20): explicit anti-hallucination and refusal instructions; clean context injection format.
- Context awareness (15): follow-ups resolved correctly using memory + retrieval.
- Code quality (10): modular and readable; graceful error handling.
- Documentation (10): reproducible setup/run, document links, env vars, example runs.

## Locked Technical Defaults (Decided for You)

- Chat model tier: balanced quality/cost (use one current balanced OpenAI chat model).
- Embedding model: OpenAI default recommendation (current broadly used embedding model).
- Retrieval strategy: similarity search first; keep implementation simple and rubric-focused.

## Remaining Non-Blocking Choices (Can be finalized during implementation)

- Exact chat model ID and embedding model ID at coding time.
- Specific folder structure names (as long as mandatory deliverables exist).
- Optional extras beyond Streamlit (e.g., feedback mechanism) only if time permits.

## Build-Readiness Verdict

Requirements are sufficiently clarified to start implementation with low ambiguity and strong rubric alignment.