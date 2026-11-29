# Conversation Flow

The browser UI keeps separate conversations in tab-scoped `sessionStorage`. Each
question sends the current message, recent messages from that chat, its visible summary,
and clarification count to the local FastAPI backend. The backend does not persist chat
content. Relevant implementation: [web/app.js](../web/app.js), [api.py](../api.py),
[src/backend_service.py](../src/backend_service.py), and
[src/safety.py](../src/safety.py).

```mermaid
flowchart TD
    Start([Open navigator]) --> Chats["Create or choose a separate chat"]
    Chats --> Input["Enter a question or answer a clarification"]
    Input --> Empty{"Input empty?"}
    Empty -->|Yes| EmptyMessage["Ask the user to enter a message; no lookup or model call"]
    EmptyMessage --> Input
    Empty -->|No| TabMemory["Read this chat's history and visible summary from tab sessionStorage"]
    TabMemory --> API["POST /api/ask to local FastAPI"]
    API --> Safety["Run local safety and privacy checks first"]
    Safety -->|Safety or privacy route| LocalReply["Return local response; no Groq or retrieval call"]
    Safety -->|Normal| Search["Search local index using question and recent user context"]
    Search --> Found{"Relevant source passages?"}
    Found -->|No, no clarifications yet| Model["Send question and context to Groq"]
    Found -->|No, already clarified| Rewrite["Prepare an English search query with Groq"]
    Rewrite --> Retry["Retry search against local index"]
    Retry --> RetryResult{"Passages found or clarification limit not reached?"}
    RetryResult -->|Yes| Model
    RetryResult -->|No passages and limit reached| Fallback["Explain source insufficiency"]
    Found -->|Yes| Model
    Model --> Decision{"First clarification or another detail needed?"}
    Decision -->|Yes| Clarify["Ask one useful, specific, non-identifying question"]
    Decision -->|No| Answer["Answer only from source excerpts or state limits"]
    Fallback --> Append["Add response and updated visible summary to this chat"]
    LocalReply --> Append
    Clarify --> Append
    Answer --> Cite["Attach citations from retrieved page metadata"]
    Cite --> Append
    Append --> TabMemory
    Append --> Clear["Keep in this tab only; clear when tab closes or user deletes chat"]
```

## Behavior and boundaries

- Each chat has separate messages, summary, and clarification count. New chat starts
  with no context; deleting a chat removes its temporary browser memory.
- Before answering a normal question, the assistant asks one relevant clarification,
  including for general questions. For personal situations, it responds warmly and can
  ask up to three useful questions, one at a time. It avoids vague or repeated questions
  and never asks for identifying details. It answers only what retrieved textbook
  excerpts support or states that the evidence is insufficient.
- When no passages are found initially, the assistant can still ask a clarification
  without making factual claims. After the user's reply, it can send a search query based
  on the recent messages to Groq for translation/rewriting, then retry the local search.
  If no evidence is found after the clarification limit, it does not invent an answer.
- Simplify and alternative-answer controls re-search using the latest question and prior
  user messages, so they use the same conversation context as the final answer. If that
  search finds nothing, they retry with a Groq-prepared English query.
- Responses follow the user's language and use simple words and short sentences.
  Reading-friendly answer styling is enabled by default; users can change text size and
  spacing from the accessibility settings.
- The visible, brief summary is returned to the user and included with follow-up context.
  The system does not create a persistent user profile.
- Chat messages and summaries are held in browser `sessionStorage`; they are not saved
  by the backend, but recent history is sent to Groq to generate follow-up responses.
  Users should not enter identifying or sensitive details.
- Safety checks run before retrieval and Groq. Safety-routed messages are handled
  locally. The system is not a crisis monitor or emergency service.
- Retrieved source excerpts and similarity scores can be inspected. Similarity is a
  ranking aid, not calibrated confidence.
- Feedback remains local and question-free.
