# STRIDE Threat Modeling Assessment: Shopping Assistant Agent

This document presents a systematic STRIDE threat modeling assessment for the `shopping-assistant` agent codebase and architecture.

---

## 1. System Boundaries & Data Flows
The following architecture boundary diagram maps the trust boundaries and interactions within the application:

```mermaid
graph TD
    User([End User / API Client]) -- "HTTP Prompt Request" --> FastAPI[FastAPI App: fast_api_app.py]
    FastAPI -- "User Query" --> ADK[ADK App / root_agent]
    ADK -- "Model Call with API Key" --> GeminiAPI[Gemini API Endpoint]
    ADK -- "Python Tool Call" --> RedeemTool[redeem_discount_code Tool]
    RedeemTool -- "Read / Write" --> InMemoryDB[(In-Memory Stores: DISCOUNT_CODES, REGISTERED_USERS)]

    subgraph Trust Boundary (Local Agent Process)
        FastAPI
        ADK
        RedeemTool
        InMemoryDB
    end
```

### Assets under Protection:
1. **Mock API Key**: Access token for model invocation.
2. **Discount Database State**: The single-use constraint of coupons.
3. **Host System Integrity**: Preventing arbitrary shell commands or resource access.

---

## 2. STRIDE Assessment

| Pillar | Threat Description | Severity | Mitigation Status & Recommendations |
| :--- | :--- | :--- | :--- |
| **Spoofing** | A user spoofing their identity by passing a `user_id` that they do not own to redeem discount codes belonging to others. | **High** | **Vulnerable**: The `redeem_discount_code` tool expects a `user_id` parameter but performs no cryptographic verification or session authorization checks to prove the caller actually owns that ID. <br><br> *Recommendation*: Integrate session authentication (e.g. JWT tokens) in FastAPI and propagate validated user claims to the agent context. |
| **Tampering** | A concurrent race condition (TOCTOU) allowing double-redemption of single-use codes before the database state updates. | **Medium** | **Vulnerable**: The in-memory dict `DISCOUNT_CODES` is not thread-safe. Multiple overlapping async tasks in FastAPI could read `redeemed: False` simultaneously and execute success actions. <br><br> *Recommendation*: Wrap mutation blocks with an asynchronous lock (`asyncio.Lock`) or use a transactional database (e.g., SQLite/Redis). |
| **Repudiation** | An attacker successfully redeems codes, and because data is completely in-memory, logs are lost on process restart. | **Low** | **Vulnerable**: No persistent audit trail of redemptions exists. Reboots wipe the state, making trace back impossible. <br><br> *Recommendation*: Log transaction outcomes to a secure, write-only persistent audit log or database table. |
| **Information Disclosure** | Hardcoded secrets in source files or API responses leaking internal stack traces / keys. | **High** | **Partially Mitigated**: The custom `APIKeyGemini` subclass hardcodes `"AIzaSyD-mock-key-value-12345"`. Our custom Semgrep rule and pre-commit hook block this key from being pushed to Git, but the secret remains in memory.<br><br> *Recommendation*: Load API keys from environment variables at runtime instead of hardcoding. |
| **Denial of Service** | Abuse of the FastAPI endpoint to flood requests, exhausting LLM token quota or causing system resource starvation. | **Medium** | **Vulnerable**: No rate limiting or request size constraints are implemented on the endpoint. <br><br> *Recommendation*: Implement rate-limiting middleware (e.g., `slowapi`) on FastAPI routes. |
| **Elevation of Privilege** | An unauthenticated external client directly calling private agent tools or executing commands on the host. | **High** | **Mitigated (System Level)**: The `PreToolUse` hook runs `validate_tool_call.py` to block dangerous commands (like `rm -rf /`) from executing on the host. However, the application API itself is completely public.<br><br> *Recommendation*: Restrict API access using standard HTTP Authorization headers. |

---

## 3. Threat Modeling Sign-Off & Next Steps
- **Immediate Fixes**:
  - Remove hardcoded secrets from `app/agent.py` and replace with runtime environment variables.
  - Implement a thread-safe lock for `DISCOUNT_CODES` updates.
- **Production Enhancements**:
  - Expose authenticated session claims to the agent runtime.
  - Configure CORS and request rate limits.
