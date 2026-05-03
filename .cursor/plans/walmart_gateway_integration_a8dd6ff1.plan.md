---
name: Walmart Gateway Integration
overview: Replace the LangChain/OpenAI stack in app.py with direct calls to the Walmart LLM gateway using wmtllm.py, while preserving per-session conversation memory.
todos:
  - id: env
    content: Add Walmart gateway config vars to .env
    status: pending
  - id: app-imports
    content: Remove LangChain imports, add walmart_llm_acomplete import in app.py
    status: pending
  - id: app-env
    content: Replace OPENAI_API_KEY loading with Walmart env var loading in app.py
    status: pending
  - id: app-chain
    content: Remove LangChain llm/prompt/chain/conversation setup blocks in app.py
    status: pending
  - id: app-history
    content: Update history_store to use plain list-of-dicts per session
    status: pending
  - id: app-endpoint
    content: Rewrite /chat as async def, building prompt from history and calling walmart_llm_acomplete
    status: pending
isProject: false
---

# Walmart LLM Gateway Integration

## What Changes

### 1. `[.env](.env)` — add Walmart config

```
WALMART_LLM_API_KEY=your-walmart-api-key
WALMART_GATEWAY_URL=https://wmtllmgateway.stage.walmart.com/wmtllmgateway/
WALMART_MODEL=gpt-4.1
WALMART_VERSION=2024-10-21
WALMART_PATH=v1/openai
```

### 2. `[app.py](app.py)` — full replacement of LangChain stack

**Remove:**

- All LangChain imports (`ChatOpenAI`, `ChatPromptTemplate`, `MessagesPlaceholder`, `RunnableWithMessageHistory`, `ChatMessageHistory`)
- `SecretStr` from pydantic
- `OPENAI_API_KEY` loading + validation
- `llm`, `prompt`, `chain`, `conversation` setup blocks

**Add:**

- Import `walmart_llm_acomplete` from `wmtllm`
- Load Walmart env vars:

```python
  WALMART_API_KEY = os.getenv("WALMART_LLM_API_KEY")
  WALMART_GATEWAY_URL = os.getenv("WALMART_GATEWAY_URL", "https://wmtllmgateway.stage.walmart.com/wmtllmgateway/")
  WALMART_MODEL = os.getenv("WALMART_MODEL", "gpt-4.1")
  WALMART_VERSION = os.getenv("WALMART_VERSION", "2024-10-21")
  WALMART_PATH = os.getenv("WALMART_PATH", "v1/openai")
  

```

**Keep:**

- `history_store = {}` — but change type to `dict[str, list[dict]]` (list of `{"role": ..., "content": ...}`)

**Rewrite `/chat` endpoint** to:

1. Retrieve (or create) this session's message list from `history_store`
2. Append `{"role": "user", "content": request.message}`
3. Build a single prompt string from history:

```
   System: You are a helpful conversational AI assistant.

   User: <msg1>
   Assistant: <resp1>
   User: <msg2>
   

```

1. Call `await walmart_llm_acomplete(api_key=..., prompt=..., gateway_url=..., path=..., model=..., version=..., model_family="gpt")`
2. Append `{"role": "assistant", "content": <response>}` to history
3. Return `{"session_id": ..., "response": ...}`

**Make `/chat` async** (`async def chat`) since `walmart_llm_acomplete` is an async function.

## Data Flow

```mermaid
flowchart TD
    Client -->|"POST /chat"| chatEndpoint["chat() endpoint"]
    chatEndpoint --> historyStore["history_store[session_id]"]
    historyStore -->|"build prompt from history"| promptBuilder["Format messages as string"]
    promptBuilder -->|"await"| walmartGateway["walmart_llm_acomplete()"]
    walmartGateway -->|"HTTPS POST"| Gateway["Walmart LLM Gateway"]
    Gateway -->|"response text"| walmartGateway
    walmartGateway --> saveHistory["Append assistant reply to history"]
    saveHistory --> Client
```



## No changes needed to `wmtllm.py`

