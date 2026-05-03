---
name: README Adaptive Diagram Update
overview: Update architecture documentation so adaptive behaviour is explicitly shown in the `src/README.md` Architecture Overview and tied to runtime flow.
todos:
  - id: confirm-gap
    content: Confirm that adaptive behavior is currently not explicit in the Architecture Overview diagram.
    status: completed
  - id: update-diagram
    content: Add explicit adaptive behaviour nodes and feedback loop in the README architecture Mermaid diagram.
    status: completed
  - id: update-flow-text
    content: Adjust execution flow text to mention the adaptation loop across turns.
    status: completed
  - id: verify-readability
    content: Review the updated section for clarity, rendering, and consistency with the rest of README.
    status: completed
isProject: false
---

# Add Adaptive Behaviour to Architecture Overview

## Goal
Make adaptive behaviour explicitly visible in architecture visuals and surrounding flow text in the final product README.

## Why this update is needed
In [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/README.md), adaptive behaviour is described in prose but not shown as a distinct architectural component in the Mermaid diagram under `## 2) Architecture Overview`.

## Planned changes
- Update the Mermaid flowchart in [`/Users/h0t01cp/Documents/IITM Agentic AI/Capstone/capstoneProject/src/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/README.md) to add explicit adaptive modules:
  - `FeedbackSignals` (thumbs + allowlisted tags)
  - `AdaptationRulesEngine` (safe parameter adjustment)
  - `EffectiveRuntimeParams` (strategy, top-k, threshold)
- Show the adaptation feedback loop feeding back into turn execution (from response/feedback into next-turn planning/ReAct configuration).
- Keep existing nodes (safety, retrieval, planner/memory, ReAct, tools, logs) intact.
- Update the nearby `Execution flow` sentence to include the adaptive loop in one concise line.

## Proposed diagram shape (conceptual)
```mermaid
flowchart LR
  user[CustomerOrOperator] --> ui[StreamlitUIOrCLI]
  ui --> safety[SafetyPrecheck]
  safety --> retrieval[MandatoryPolicyRAG]
  retrieval --> planning[PlannerAndMemoryContext]
  planning --> react[ReActToolRuntime]
  react --> tools[wm_apiTools]
  react --> response[FinalCustomerResponse]
  response --> feedback[FeedbackSignals]
  feedback --> adapt[AdaptationRulesEngine]
  adapt --> runtimeParams[EffectiveRuntimeParams]
  runtimeParams --> planning
  response --> logs[JSONLObservability]
```

## Verification
- Ensure Mermaid renders correctly in `src/README.md`.
- Confirm adaptive loop is understandable without reading deeper sections.
- Verify no broken section flow in the surrounding Architecture/Execution text.