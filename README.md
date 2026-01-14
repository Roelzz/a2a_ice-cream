# A2A Ice Cream Agent - LLM-Powered Conversational AI

This agent implements the **emulator pattern** for Microsoft Copilot Studio compatibility with **OpenAI-powered natural conversation**:
- Returns **Task objects with completed status** for complete requests
- Returns **Task objects with input-required** for incomplete requests
- Uses **OpenAI LLM** to generate natural, conversational responses
- Handles **any questions** beyond hardcoded logic

## Key Features

- ✅ **LLM-Powered Responses**: Natural conversation using OpenAI GPT-4o-mini
- ✅ **Smart Order Extraction**: Regex-based extraction for reliability
- ✅ **Flexible Conversations**: Answers questions about flavors, menu, anything
- ✅ **Multi-turn Support**: Maintains context across conversation
- ✅ **MCS Compatible**: Confirmed by Copilot Studio PM
- ✅ **Full Chat History**: Integrates with MCS conversation tracking
- ✅ **Graceful Fallback**: Works even if OpenAI API fails

## Architecture

```
User Input → Regex Extraction → Order State
               ↓
         OpenAI LLM (Response Generation)
               ↓
         Natural Response Text
               ↓
         A2A Protocol (Message/Task)
```

The agent keeps the proven regex extraction for order details (flavor, scoops, container) while using OpenAI to generate intelligent, conversational responses that can handle any user question.

## Installation

### 1. Install Dependencies

```bash
# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e .
```

### 2. Configure Environment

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

### 3. Run the Agent

```bash
python agent.py
```

Or with uvicorn:
```bash
uvicorn agent:app --host 0.0.0.0 --port 2009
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

#### Models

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

## Usage Examples

### Example 1: Complete Request → Completed Task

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
          "text": "Perfect! I've got your order for 2 scoops of mint ice cream in a cup. That sounds delicious! Enjoy your ice cream! 🍦"
        }],
        "messageId": "msg-response-1",
        "kind": "message"
      }
    },
    "history": [...]
  }
}
```

**Note:** The LLM generates natural, friendly responses instead of templates.

### Example 2: Question Handling → Task with Input-Required

**Request:**
```bash
curl -X POST http://localhost:2009 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "2",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "What flavors do you have?"}],
        "messageId": "msg-2"
      }
    }
  }'
```

**Response:**
The LLM generates a natural response listing available flavors:
```
"We have some wonderful flavors available! You can choose from vanilla, chocolate, strawberry, mint, cookie dough, pistachio, and lemon. Which one sounds good to you? 😊"
```

### Example 3: Multi-Turn Conversation

**Flow:**
1. **User:** "hi"
   - **Agent:** "Hello! Welcome to our ice cream shop! I'd be happy to help you order some delicious ice cream. What flavor would you like?"

2. **User:** "strawberry please"
   - **Agent:** "Great choice! Strawberry is delicious. How many scoops would you like?"

3. **User:** "3 scoops"
   - **Agent:** "Perfect! 3 scoops of strawberry coming up. Would you like that in a cup or a cone?"

4. **User:** "in a cup"
   - **Agent:** "Excellent! I've got your order for 3 scoops of strawberry ice cream in a cup. Enjoy! 🍓"

**Key Characteristics:**
- Natural, conversational responses from LLM
- Maintains order state via regex extraction
- Returns Task with `input-required` until complete
- Returns Task with `completed` when order is done

### Example 4: Off-Topic Questions

**User:** "Do you have coffee?"
**Agent:** "We specialize in ice cream here! While we don't have coffee, we do have some amazing ice cream flavors. Would you like to try one of our flavors like chocolate, vanilla, or mint? They're all delicious!"

**User:** "What's the weather like?"
**Agent:** "I'm here to help you order ice cream! 😊 While I can't help with the weather, I can definitely help you cool down with some delicious ice cream. What flavor sounds good to you?"

The LLM handles any question gracefully while steering the conversation back to ice cream orders.

## LLM System Prompt

The agent uses this system prompt to guide OpenAI:

```
You are a friendly ice cream sales person.

Available flavors: vanilla, chocolate, strawberry, mint, cookie, pistachio, lemon

Your job:
- Help customers order ice cream (flavor, number of scoops, cup or cone)
- Answer any questions they have
- Be warm and conversational

The system will tell you what order information we have so far.
Generate natural, helpful responses based on the current order state.
```

The system provides the current order state to each LLM call:
```
Current order: {
  "flavor": "strawberry",
  "scoops": 3,
  "container": "not selected"
}
```

## Decision Logic

The agent uses this logic to determine response type:

```python
# Extract order info using regex (existing logic)
order.extract_from_text(user_input)

# Generate response using OpenAI
response_text = openai_service.generate_response(
    user_message=user_input,
    order_state=order.to_dict(),
    chat_history=formatted_history
)

# Agent decides Message vs Task based on order completion
if order.is_complete():
    return Task(state=completed)  # Repository pattern
else:
    return Task(state=input_required)  # Multi-turn
```

**Complete Order Criteria:**
- ✅ Flavor specified (vanilla, chocolate, strawberry, mint, cookie, pistachio, lemon)
- ✅ Number of scoops specified (1-10)
- ✅ Container type specified (cup or cone)

## Architecture Details

### Hybrid Approach

The agent uses a **hybrid architecture** combining the best of both worlds:

1. **Regex Extraction** (Reliable, Predictable)
   - Extracts flavor from text using pattern matching
   - Extracts number of scoops using regex
   - Extracts container type (cup/cone)
   - Maintains order state across conversation

2. **OpenAI LLM** (Natural, Flexible)
   - Generates conversational responses
   - Handles any user question
   - Provides context-aware answers
   - Creates friendly, engaging experience

3. **A2A Protocol** (MCS Compatible)
   - Agent validates order completion
   - Returns correct Message/Task responses
   - Maintains conversation history
   - Follows emulator pattern

### Benefits of This Approach

✅ **Reliable Order Extraction**: Regex ensures consistent parsing
✅ **Natural Conversation**: LLM provides human-like responses
✅ **Handles Edge Cases**: LLM answers unexpected questions
✅ **Cost Effective**: Only calls LLM for responses (~$0.0001/order)
✅ **Graceful Degradation**: Falls back to simple response if LLM fails
✅ **MCS Compatible**: Maintains A2A protocol compliance

## Testing

### Check Health Status

```bash
curl http://localhost:2009/health
```

Response:
```json
{
  "status": "healthy",
  "service": "ice-cream-agent",
  "version": "1.0.0"
}
```

### Test Complete Order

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

**Expected**: Task with `"state": "completed"` and natural LLM-generated completion message

### Test Question Handling

```bash
curl -X POST http://localhost:2009 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-2",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "what flavors do you have?"}],
        "messageId": "msg-2"
      }
    }
  }' | jq
```

**Expected**: Task with `"state": "input-required"` and natural response listing flavors

### Test Multi-Turn

Send multiple messages in sequence to test conversation flow:

1. "hi"
2. "strawberry please"
3. "2 scoops"
4. "in a cup"

**Expected**:
- Messages 1-3: Task with `input-required`
- Message 4: Task with `completed`
- All responses are natural and conversational

## Implementation Details

### Key Files

- **`agent.py`** - Main agent implementation
  - `OpenAIService` - Handles OpenAI API calls
  - `IceCreamOrder` - Order state tracking with regex extraction
  - `IceCreamAgentExecutor` - Main execution logic with LLM integration
  - Decision logic for Message vs Task responses

- **`pyproject.toml`** - Dependencies
  - `a2a-sdk[http-server]>=0.3.22`
  - `uvicorn>=0.30.0`
  - `python-dotenv>=1.0.0`
  - `openai>=1.0.0`

- **`.env`** - Configuration (API keys, models, logging)

### How It Works

1. **User sends message** via A2A protocol (JSON-RPC 2.0)

2. **Regex extraction** parses order details:
   ```python
   order.extract_from_text("I want 2 scoops of mint in a cup")
   # → flavor="mint", scoops=2, container="cup"
   ```

3. **OpenAI generates response**:
   ```python
   response = openai_service.generate_response(
       user_message="I want 2 scoops of mint in a cup",
       order_state={"flavor": "mint", "scoops": 2, "container": "cup"},
       chat_history=[...]
   )
   # → "Perfect! I've got your order for 2 scoops of mint in a cup. Enjoy!"
   ```

4. **Agent validates completion**:
   ```python
   if order.is_complete():  # Has flavor, scoops, container?
       return Task(state="completed", message=response)
   else:
       return Task(state="input-required", message=response)
   ```

5. **MCS receives response** and displays to user

## Microsoft Copilot Studio Integration

This agent follows the **repository pattern** confirmed by Microsoft Copilot Studio PM:

1. **Complete requests** return Task with `completed` status
2. **Incomplete requests** return Task with `input-required` status
3. **LLM responses** make conversations natural and engaging
4. **Message history** is preserved in Task responses

This differs from pure Message responses but is confirmed to work correctly with MCS.

## Troubleshooting

### "OPENAI_API_KEY not found in .env"

**Solution:** Add your OpenAI API key to `.env`:
```bash
OPENAI_API_KEY=sk-proj-your-actual-key-here
```

### Messages not displaying in Copilot Studio?

Check the response `kind` field:
- `"kind": "task"` with `"state": "completed"` - Should display completion message
- `"kind": "task"` with `"state": "input-required"` - Should continue conversation

### LLM generating incorrect responses?

**Solution:** The system prompt guides the LLM. Check logs to see what order state is being passed:
```bash
LOG_LEVEL=DEBUG python agent.py
```

### High OpenAI costs?

**Solution:** The agent uses efficient settings:
- Model: `gpt-4o-mini` (cheapest GPT-4 class model)
- Max tokens: 200 (keeps responses concise)
- History limit: Last 5 messages (reduces context size)

Average cost: ~$0.0001 per order (less than 1 cent per 100 orders)

### Order not being completed?

Required fields must all be present:
- **Flavor**: vanilla, chocolate, strawberry, mint, cookie, pistachio, or lemon
- **Scoops**: number (e.g., "2 scoops", "3")
- **Container**: "cup" or "cone"

Example complete order: "I want 2 scoops of mint in a cup"

## References

- [A2A Python SDK](https://github.com/google/agent-to-agent)
- [OpenAI API Documentation](https://platform.openai.com/docs)
- [Microsoft Copilot Studio](https://www.microsoft.com/en-us/microsoft-copilot/microsoft-copilot-studio)
- A2A Protocol Specification

## License

MIT
