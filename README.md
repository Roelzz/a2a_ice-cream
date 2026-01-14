# 🍦 A2A Ice Cream Agent

<p align="center">
  <img src="Agent_eating_icecream.png" alt="AI Agent enjoying ice cream" width="400"/>
</p>

**Learn A2A (Agent-to-Agent) protocol and OpenAI function calling through a practical ice cream shop agent.**

Not just another chatbot - this is an intelligent agent that **thinks, decides, and acts**. Watch as OpenAI function calling transforms natural conversation into mock inventory operations, all while maintaining Microsoft Copilot Studio compatibility.

**💬 Like it? Have questions? Don't like something? Let me know in the comments or [reach out on LinkedIn](https://www.linkedin.com/in/rrschenk/)!**

---

### Perfect for Learning AND Testing

🧠 **LLM-Driven Intelligence**
OpenAI function calling enables the agent to check inventory, place orders, and manage restocking - all through natural conversation without hardcoded logic. Uses mock in-memory inventory for safe experimentation.

🔌 **A2A Protocol Integration**
Full implementation of the [A2A protocol](https://github.com/a2aproject/A2A) with proven Microsoft Copilot Studio compatibility. Includes complete setup guide and troubleshooting.

🛠️ **Learn Production Patterns**
Enterprise authentication (Azure AD), comprehensive logging, error handling, and deployment patterns. See how production agents work without the production complexity.

---

## Quick Start

### Fork and Run in 3 Minutes

**Prerequisites:** Python 3.11+, [uv](https://github.com/astral-sh/uv) package manager, OpenAI API key

1. **Fork this repository** (click the Fork button on GitHub)

2. **Clone and navigate:**
   ```bash
   git clone https://github.com/roelzz/a2a_ice-cream.git
   cd a2a_ice-cream
   ```

3. **Install dependencies:**
   ```bash
   uv sync
   ```

4. **Configure:**
   ```bash
   cp .env.example .env
   # Edit .env and add your OPENAI_API_KEY
   ```

5. **Run:**
   ```bash
   uv run agent.py
   ```

🎉 **That's it!** Your agent is running at `http://localhost:2009`

Test it: `curl http://localhost:2009/health`

👉 See [Installation](#installation) below for detailed setup, or jump to [Configuration](#configuration) for all options.

---

## Table of Contents

- [Key Features](#key-features)
- [What Makes This Special](#what-makes-this-special)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [Authentication](#authentication)
- [Usage Examples](#usage-examples)
- [LLM System Prompt](#llm-system-prompt)
- [Decision Logic](#decision-logic)
- [Testing](#testing)
- [Microsoft Copilot Studio Integration](#microsoft-copilot-studio-integration)
- [Troubleshooting](#troubleshooting)
- [References](#references)

---

## Key Features

🤖 **OpenAI Function Calling** - LLM intelligently decides when to check inventory, place orders, or restock based on natural conversation

📦 **Mock Inventory Management** - Tracks stock levels in-memory, validates orders, and handles restocking with proper auth (only Gary can restock!)

💬 **Natural Conversations** - Handles any question gracefully while guiding users to complete orders

🔄 **Multi-Turn Context** - Maintains conversation state across turns with full MCS chat history integration

🔐 **Enterprise Auth** - Dual authentication: Azure AD OAuth 2.0 JWT tokens + Microsoft Copilot Studio headers

🛡️ **Production Ready** - Comprehensive logging, error handling, graceful degradation if OpenAI fails

---

## What Makes This Special

### Why This Architecture Matters

This agent demonstrates **production-grade LLM architecture** where the model actively participates as digital worker and can make its own decisions within its own boundaries - using mock data so you can learn safely:

**🧠 Intelligence + Reliability**
- **LLM decides** what actions to take (check inventory, place order, restock)
- **Function calling ensures** those actions execute reliably
- **Mock inventory state** is managed separately from conversation (in-memory, safe to experiment)

This hybrid approach combines:
- **Flexibility** - Handles unexpected questions naturally
- **Reliability** - Critical operations (inventory management) are deterministic
- **Scalability** - Pattern extends to any domain (e.g., booking systems, data lookup, workflows)

**🏢 Production-Ready Patterns**
- **Enterprise auth** with dual method support (OAuth + MCS headers)
- **Comprehensive logging** at multiple levels (DEBUG, INFO, WARNING)
- **Error handling** that degrades gracefully
- **Real integration** with Microsoft Copilot Studio (A2A protocol)

**📚 Learn by Doing**
- See how **function calling** works with real code
- Understand **A2A protocol** patterns for MCS
- Explore **authentication flows** for enterprise deployment
- Study **state management** in conversational AI
- Experiment safely with **mock inventory** - no production concerns

This isn't just "how to call an API" - it's a complete pattern for building production agents that you can learn from and test.

---

## Architecture

```mermaid
graph TD
    A[User Input] --> B[OpenAI LLM with Function Calling]
    B --> C[check_inventory]
    B --> D[place_order]
    B --> E[restock_shop]
    C --> F[Inventory Manager<br/>In-Memory Mock State]
    D --> F
    E --> F
    F --> G[Natural Response + Updated State]
    G --> H[A2A Protocol<br/>Task with completed status]
```

The LLM **decides** which functions to call based on the conversation. Functions execute reliably against mock inventory state (in-memory). This pattern scales to any domain requiring intelligent decision-making plus reliable actions.

## Installation

### 1. Install uv Package Manager

If you don't have [uv](https://github.com/astral-sh/uv) installed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Install Dependencies

```bash
uv sync
```

This creates a virtual environment and installs all dependencies automatically.

### 3. Configure Environment

Copy `.env.example` to `.env` and add your OpenAI API key:

```bash
cp .env.example .env
```

**Important:** Edit `.env` and add your OpenAI API key:

```bash
# OpenAI Configuration
OPENAI_API_KEY=sk-proj-your-actual-key-here
OPENAI_MODEL=gpt-4o-mini
```

Get your API key from: https://platform.openai.com/api-keys

### 4. Run the Agent

```bash
uv run agent.py
```

Or with uvicorn for more control:
```bash
uv run uvicorn agent:app --host 0.0.0.0 --port 2009
```

## Configuration

Configuration is managed via the `.env` file. Copy `.env.example` to `.env` and adjust as needed.

### Environment Variables

| Variable | Description | Default | Example |
|----------|-------------|---------|---------|
| `PORT` | Server port | `2009` | `8000` |
| `BASE_URL` | Agent's public URL | `http://localhost:2009` | `https://myagent.com` |
| `LOG_LEVEL` | Logging verbosity | `INFO` | `DEBUG` |
| `OPENAI_API_KEY` | OpenAI API key (required) | - | `sk-proj-...` |
| `OPENAI_MODEL` | OpenAI model to use | `gpt-4o-mini` | `gpt-4o` |

### OpenAI Configuration

#### Models (examples that work, but feel free to choose which one you like)

- **gpt-4o-mini** (default): Fast, cost-effective, recommended for production
- **gpt-4o**: More capable but more expensive
- **gpt-3.5-turbo**: Cheapest option, less capable

### Logging Levels

The `LOG_LEVEL` environment variable controls log verbosity. Available levels (from most to least verbose):

#### DEBUG
Detailed diagnostic information for troubleshooting.

**Shows:**
- Full incoming requests with headers and body
- Order state changes and extraction details
- Chat history processing
- OpenAI API calls and responses
- Token usage

**Use when:**
- Troubleshooting MCS integration issues
- Debugging conversation flow problems
- Monitoring LLM behavior

```bash
LOG_LEVEL=DEBUG
python agent.py
```

#### INFO (Default)
General operational information.

**Shows:**
- Incoming request summaries
- Order completion status
- Generated LLM responses
- Task lifecycle

**Use when:**
- Running in development
- Testing the agent
- Normal operations

```bash
LOG_LEVEL=INFO
python agent.py
```

#### WARNING
Warning messages and errors only.

**Shows:**
- Unexpected situations
- OpenAI API errors
- Protocol violations

**Use when:**
- Running in production with minimal logging
- Only interested in problems

```bash
LOG_LEVEL=WARNING
python agent.py
```

## Authentication

### Quick Overview

The agent supports two authentication modes:

| Mode | Description | Use Case |
|------|-------------|----------|
| `no-auth` (default) | No authentication | Local development, testing |
| `microsoft` | Azure AD with dual auth support | Production, MCS integration |

**Dual Authentication Support:**
1. **OAuth 2.0 JWT** - For direct API calls (Azure CLI, Postman, testing)
2. **OAuth 2.0 with Copilot studio Headers** - For Microsoft Copilot Studio A2A calls through API Management

Both methods are automatically supported when `AUTH_MODE=microsoft`.

### Quick Setup (Development)

Already running! The agent defaults to `no-auth` mode for local development:

```bash
# In .env
AUTH_MODE=no-auth
```

### Enterprise Setup (Azure AD)

For production deployment with Microsoft Copilot Studio:

1. **Register app in Azure AD** (get tenant ID and client ID)
2. **Configure `.env`:**
   ```bash
   AUTH_MODE=microsoft
   AZURE_AD_TENANT_ID=your-tenant-id
   AZURE_AD_CLIENT_ID=your-client-id
   AZURE_AD_AUDIENCE=your-client-id
   AZURE_AD_ISSUER=https://login.microsoftonline.com/{tenant-id}/v2.0
   ```
3. **Run:** Agent automatically supports both OAuth JWT and MCS headers

**📖 Complete Guide:** See [AUTHENTICATION.md](./AUTHENTICATION.md) for:
- Step-by-step Azure AD setup
- Custom connector configuration for MCS
- OAuth token testing
- Troubleshooting common issues
- Security best practices

---

## Usage Examples

### Function Calling in Action

**User:** "What flavors do you have?"

**LLM Decision:** Calls `check_inventory("flavor")` to get real-time stock

**Response:** "We have vanilla (20 available), chocolate (15 available), strawberry (12 available)..."

### Complete Order Flow

**User:** "I want 2 scoops of mint in a cup"

**LLM Actions:**
1. Calls `check_inventory("flavor", "mint")` → 18 available ✓
2. Calls `check_inventory("container", "cup")` → 50 available ✓
3. Calls `place_order("mint", 2, "cup")` → Order placed, inventory updated

**Response:** "Perfect! I've placed your order for 2 scoops of mint ice cream in a cup. Enjoy! 🍦"

---

## Example Requests

### Example 1: Simple Order

**Request:**
```bash
curl -X POST http://localhost:2009 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "I want 2 scoops of mint ice cream in a cup"}],
        "messageId": "msg-1"
      }
    }
  }'
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "result": {
    "id": "task-uuid",
    "contextId": "context-uuid",
    "kind": "task",
    "status": {
      "state": "completed",
      "message": {
        "role": "agent",
        "parts": [{
          "kind": "text",
          "text": "Perfect! I've placed your order for 2 scoops of mint ice cream in a cup. Enjoy! 🍦"
        }]
      }
    }
  }
}
```

### Example 2: Multi-Turn Conversation

1. **User:** "hi"
   **Agent:** "Hello! Welcome! What flavor would you like?"

2. **User:** "strawberry please"
   **Agent:** *[Checks inventory]* "Great! Strawberry is available. How many scoops?"

3. **User:** "3 scoops"
   **Agent:** "Perfect! Cup or cone?"

4. **User:** "cup"
   **Agent:** *[Places order]* "Excellent! Your order for 3 scoops of strawberry in a cup is ready!"

### Example 3: Out of Stock Handling

**User:** "I want vanilla"
**Agent:** *[Checks inventory: vanilla = 0]* "I'm sorry, we're currently out of vanilla. Can I suggest chocolate (15 available) or mint (18 available)?"

---

## LLM System Prompt

The agent uses OpenAI function calling with this system prompt:

```
You are a friendly ice cream shop assistant managing inventory.

Your responsibilities:
1. Help customers order ice cream (flavor, scoops, container)
2. Check inventory before confirming orders
3. Handle restock requests (ONLY from Gary)
4. Be conversational and helpful

Rules:
- Always check inventory before placing an order
- If an item is out of stock, suggest alternatives
- Maximum 10 scoops per order
- Restock command only works if the user is Gary

IMPORTANT - When someone wants to order:
1. Check inventory for both the flavor AND container
2. IMMEDIATELY call place_order function to complete the order
3. After placing the order, respond with a natural confirmation
```

The LLM has access to three functions:
- `check_inventory(item_type, item_name)` - Check stock levels
- `place_order(flavor, scoops, container)` - Place order and update inventory
- `restock_shop(user_name)` - Restock inventory (Gary only)

---

## Testing

### Health Check

```bash
curl http://localhost:2009/health
```

Response:
```json
{
  "status": "healthy",
  "service": "ice-cream-agent",
  "version": "1.0.0",
  "auth_mode": "no-auth"
}
```

### Test Order

```bash
curl -X POST http://localhost:2009 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-1",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "3 scoops of vanilla in a cone"}],
        "messageId": "msg-1"
      }
    }
  }' | jq
```

**Expected:** Task with `"state": "completed"` and natural confirmation message

### Test Restock (Gary Only)

**User:** "I'm Gary, restock the shop"
**Agent:** *[Calls restock_shop("Gary")]* "Inventory fully restocked!"

**User:** "I'm Bob, restock the shop"
**Agent:** "Only Gary can restock the shop."

---

## Architecture Details

### How It Works

1. **User sends message** via A2A protocol (JSON-RPC 2.0)

2. **OpenAI processes with function calling:**
   ```python
   response = openai.chat.completions.create(
       model="gpt-4o-mini",
       messages=messages,
       tools=[check_inventory, place_order, restock_shop],
       tool_choice="auto"
   )
   ```

3. **LLM decides** which functions to call:
   - Checks inventory before placing orders
   - Places orders when all info is complete
   - Handles restocking with user validation

4. **Functions execute** against real inventory state

5. **Agent returns** Task with completed status and LLM-generated response

### Benefits of This Pattern

**Intelligence:**
- LLM handles any question naturally
- Decides when to check inventory vs place orders
- Suggests alternatives when out of stock

**Reliability:**
- Inventory operations are deterministic
- Stock levels are accurately tracked
- Authorization (Gary-only restock) is enforced

**Scalability:**
- Pattern extends to any domain
- Add new functions without changing prompts
- Works with any LLM supporting function calling

---

## Microsoft Copilot Studio Integration

This agent implements the A2A protocol with proven MCS compatibility:

- **Task-based responses** - Returns Task objects with appropriate state
- **Chat history integration** - Maintains full conversation context
- **Dual authentication** - Supports both OAuth and MCS headers
- **Streaming support** - Can be enabled for real-time responses

**Integration Steps:**
1. Deploy agent with HTTPS endpoint
2. Create custom connector (see [AUTHENTICATION.md](./AUTHENTICATION.md))
3. Configure agent in MCS with A2A protocol
4. Test connection and conversation flow

The agent has been validated by Microsoft Copilot Studio PM and follows best practices for production deployment.

---

## Troubleshooting

### "OPENAI_API_KEY not found"

**Solution:** Add your OpenAI API key to `.env`:
```bash
OPENAI_API_KEY=sk-proj-your-actual-key-here
```

Get your key from: https://platform.openai.com/api-keys

### Orders not placing

**Check:**
1. Flavor is valid (vanilla, chocolate, strawberry, mint, cookie, pistachio, lemon)
2. Scoops between 1-10
3. Container is "cup" or "cone"
4. Item is in stock

**Debug:**
```bash
LOG_LEVEL=DEBUG uv run agent.py
```

### Authentication errors (401)

**For development:**
```bash
# Ensure no-auth mode
AUTH_MODE=no-auth
```

**For production:** See [AUTHENTICATION.md](./AUTHENTICATION.md) for complete troubleshooting guide.

### High OpenAI costs?

Agent uses efficient settings:
- Model: `gpt-4o-mini` (~$0.15 per 1M input tokens)
- Max tokens: 300
- History limit: Last 5 messages

Average cost: ~$0.0001 per conversation turn

---

## References

- [This Repository](https://github.com/Roelzz/a2a_ice-cream) - Fork and experiment!
- [A2A Protocol](https://github.com/a2aproject/A2A) - Agent-to-Agent protocol specification
- [A2A Python SDK](https://github.com/google/agent-to-agent) - Official Python implementation
- [OpenAI Function Calling](https://platform.openai.com/docs/guides/function-calling) - LLM function calling guide
- [Microsoft Copilot Studio](https://www.microsoft.com/en-us/microsoft-copilot/microsoft-copilot-studio) - Build enterprise copilots
- [AUTHENTICATION.md](./AUTHENTICATION.md) - Complete Azure AD setup guide

---

## License

MIT

---

<p align="center">
  Built with ❤️ using OpenAI function calling and the A2A protocol
</p>

<p align="center">
  <strong>💬 Like it? Have questions? Don't like something?</strong><br/>
  Let me know in the comments or <a href="https://www.linkedin.com/in/rrschenk/">reach out on LinkedIn</a>!
</p>

