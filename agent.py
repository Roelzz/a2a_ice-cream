#!/usr/bin/env python3
"""
A2A Agent with Message/Task Response Pattern

This agent implements the emulator pattern for Microsoft Copilot Studio:
- Returns Message objects for complete requests
- Returns Task objects with input-required for incomplete requests
"""

import logging
import os
import re
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, Task, TaskState, TaskStatus
from a2a.utils import new_agent_text_message
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
import json

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Configuration
PORT = int(os.getenv("PORT", "8000"))
BASE_URL = os.getenv("BASE_URL", f"http://localhost:{PORT}")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all incoming requests and responses for debugging MCS integration"""

    async def dispatch(self, request: Request, call_next):
        # Log request details
        logger.info("=" * 80)
        logger.info(f"INCOMING REQUEST:")
        logger.info(f"  Method: {request.method}")
        logger.info(f"  URL: {request.url}")
        logger.info(f"  Path: {request.url.path}")
        logger.info(f"  Query: {request.url.query}")
        logger.info(f"  Client: {request.client.host}:{request.client.port}" if request.client else "  Client: Unknown")

        # Log headers
        logger.info(f"  Headers:")
        for header, value in request.headers.items():
            logger.info(f"    {header}: {value}")

        # Log body for POST requests
        if request.method == "POST":
            try:
                body = await request.body()
                if body:
                    try:
                        body_json = json.loads(body.decode('utf-8'))
                        logger.info(f"  Body (JSON):")
                        logger.info(f"    {json.dumps(body_json, indent=2)}")
                    except:
                        logger.info(f"  Body (raw): {body.decode('utf-8')[:500]}")

                    # Rebuild request with body for next middleware
                    async def receive():
                        return {"type": "http.request", "body": body}
                    request._receive = receive
            except Exception as e:
                logger.error(f"  Error reading body: {e}")

        # Process request
        response = await call_next(request)

        # Log response details
        logger.info(f"OUTGOING RESPONSE:")
        logger.info(f"  Status: {response.status_code}")
        logger.info(f"  Headers:")
        for header, value in response.headers.items():
            logger.info(f"    {header}: {value}")

        # Log response body
        try:
            response_body = b""
            async for chunk in response.body_iterator:
                response_body += chunk

            if response_body:
                try:
                    response_json = json.loads(response_body.decode('utf-8'))
                    logger.info(f"  Body (JSON):")
                    logger.info(f"    {json.dumps(response_json, indent=2)}")
                except:
                    logger.info(f"  Body (raw): {response_body.decode('utf-8')[:500]}")

            # Rebuild response with body
            from starlette.responses import Response
            response = Response(
                content=response_body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type
            )
        except Exception as e:
            logger.error(f"  Error reading response body: {e}")

        logger.info("=" * 80)

        return response


class OpenAIService:
    """Simple OpenAI service for generating responses"""

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in .env")

        self.client = OpenAI(api_key=api_key)
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        self.system_prompt = """You are a friendly ice cream sales person.

Available flavors: vanilla, chocolate, strawberry, mint, cookie, pistachio, lemon

Your job:
- Help customers order ice cream (flavor, number of scoops, cup or cone)
- Answer any questions they have
- Be warm and conversational

The system will tell you what order information we have so far.
Generate natural, helpful responses based on the current order state."""

    async def generate_response(
        self,
        user_message: str,
        order_state: dict,
        chat_history: list[dict]
    ) -> str:
        """Generate a natural response using OpenAI"""
        try:
            # Build context about current order
            order_context = f"Current order: {order_state}"

            # Build messages
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "system", "content": order_context}
            ]

            # Add chat history (last 5 messages to keep it simple)
            messages.extend(chat_history[-5:])

            # Add current message
            messages.append({"role": "user", "content": user_message})

            # Call OpenAI
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=200
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            # Fallback to simple response
            return "I'm here to help you order ice cream! What would you like?"


class IceCreamOrder:
    """Tracks ice cream order information"""

    AVAILABLE_FLAVORS = ["vanilla", "chocolate", "strawberry", "mint", "cookie", "pistachio", "lemon"]

    def __init__(self):
        self.flavor: Optional[str] = None
        self.scoops: Optional[int] = None
        self.container: Optional[str] = None  # cup or cone
        self.conversation_context: list[str] = []  # Store conversation history

    def is_complete(self) -> bool:
        """Check if order has all required information"""
        return all([self.flavor, self.scoops, self.container])

    def extract_from_text(self, text: str) -> None:
        """Extract order details from text"""
        text_lower = text.lower()

        # Extract flavor - be more lenient with matching
        if not self.flavor:  # Only update if we don't have it yet
            for flavor in self.AVAILABLE_FLAVORS:
                if flavor in text_lower:
                    self.flavor = flavor
                    logger.info(f"Extracted flavor: {flavor}")
                    break

        # Extract scoops - look for various patterns
        if not self.scoops:  # Only update if we don't have it yet
            # Pattern: "9 scoops", "9 scoop", "9"
            scoop_match = re.search(r"(\d+)\s*(?:scoop|scop)", text_lower)
            if scoop_match:
                self.scoops = int(scoop_match.group(1))
                logger.info(f"Extracted scoops: {self.scoops}")
            # Just a number before flavor or ice
            elif re.search(r"(\d+)\s*(?:of|x)?\s*\w+\s*ice", text_lower):
                match = re.search(r"(\d+)", text_lower)
                if match:
                    self.scoops = int(match.group(1))
                    logger.info(f"Extracted scoops from pattern: {self.scoops}")

        # Extract container
        if not self.container:  # Only update if we don't have it yet
            if "cup" in text_lower:
                self.container = "cup"
                logger.info(f"Extracted container: cup")
            elif "cone" in text_lower:
                self.container = "cone"
                logger.info(f"Extracted container: cone")

    def extract_from_chat_history(self, chat_history: list) -> None:
        """Extract order information from full chat history"""
        logger.info(f"Processing {len(chat_history)} messages from chat history")

        # Process all user messages in chronological order
        for msg in chat_history:
            if msg.get("From") == "":  # Empty From means user message
                text = msg.get("Text", "")
                logger.info(f"Processing history message: {text}")
                self.extract_from_text(text)
                self.conversation_context.append(text)

    def get_missing_info(self) -> str:
        """Return what information is still needed"""
        missing = []
        if not self.flavor:
            missing.append("flavor")
        if not self.scoops:
            missing.append("number of scoops")
        if not self.container:
            missing.append("cup or cone")
        return ", ".join(missing)

    def get_helpful_response(self, user_message: str) -> str:
        """Generate a helpful response based on what's missing and user's question"""
        user_lower = user_message.lower()

        # Check if user is asking about flavors
        if "flavor" in user_lower or "flavour" in user_lower or "which" in user_lower or "what" in user_lower:
            return f"We have {', '.join(self.AVAILABLE_FLAVORS)}. Which would you like?"

        # Check if user is asking about their order
        if "what" in user_lower and ("order" in user_lower or "have" in user_lower):
            parts = []
            if self.flavor:
                parts.append(f"flavor: {self.flavor}")
            if self.scoops:
                parts.append(f"{self.scoops} scoops")
            if self.container:
                parts.append(f"in a {self.container}")

            if parts:
                return f"So far I have: {', '.join(parts)}. " + self._get_missing_prompt()
            else:
                return "I don't have any order details yet. " + self._get_missing_prompt()

        # Default response with missing info
        return self._get_missing_prompt()

    def _get_missing_prompt(self) -> str:
        """Get a prompt for missing information"""
        missing = self.get_missing_info()
        if missing:
            return f"I still need: {missing}."
        return "I have all the information I need!"

    def to_dict(self) -> dict:
        """Return order state as dictionary for OpenAI"""
        return {
            "flavor": self.flavor or "not selected",
            "scoops": self.scoops or "not selected",
            "container": self.container or "not selected"
        }

    def __str__(self) -> str:
        """Format order as string"""
        return f"{self.scoops} scoop(s) of {self.flavor} ice cream in a {self.container}"


class IceCreamAgentExecutor(AgentExecutor):
    """
    Ice cream ordering agent that implements the emulator pattern:
    - Complete requests → Message response
    - Incomplete requests → Task response with input-required
    """

    def __init__(self):
        super().__init__()
        # Store active orders by task_id (not context_id) for better tracking
        self.active_orders: dict[str, IceCreamOrder] = {}
        self.openai_service = OpenAIService()

    def _get_or_create_order(self, task_id: str) -> IceCreamOrder:
        """Get existing order or create new one using task_id"""
        if task_id not in self.active_orders:
            logger.info(f"Creating new order for task_id: {task_id}")
            self.active_orders[task_id] = IceCreamOrder()
        else:
            logger.info(f"Retrieved existing order for task_id: {task_id}")
        return self.active_orders[task_id]

    def _extract_chat_history(self, context: RequestContext) -> list:
        """Extract chat history from MCS metadata"""
        try:
            if not context.message:
                return []

            # MCS sends chat history in metadata
            metadata = getattr(context.message, 'metadata', {})
            if not metadata:
                return []

            # Look for the MCS chat history key
            chat_history_key = "copilotstudio.microsoft.com/a2a/chathistory"
            if chat_history_key in metadata:
                history_data = metadata[chat_history_key]

                # Handle the nested structure: [{"HasValue": true, "Value": [...]}]
                if isinstance(history_data, list) and len(history_data) > 0:
                    first_item = history_data[0]
                    if isinstance(first_item, dict) and first_item.get("HasValue"):
                        chat_history = first_item.get("Value", [])
                        logger.info(f"Extracted {len(chat_history)} messages from chat history")
                        return chat_history

            return []
        except Exception as e:
            logger.error(f"Error extracting chat history: {e}", exc_info=True)
            return []

    def _format_history_for_llm(self, chat_history: list) -> list[dict]:
        """Convert MCS chat history to OpenAI format"""
        messages = []
        for msg in chat_history:
            # Empty "From" means user message, otherwise it's agent
            role = "user" if msg.get("From") == "" else "assistant"
            content = msg.get("Text", "")
            if content:  # Only add non-empty messages
                messages.append({"role": role, "content": content})

        logger.debug(f"Formatted {len(messages)} messages for LLM")
        return messages

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute with LLM-generated responses"""
        try:
            user_input = context.get_user_input()
            logger.info(f"Received message: {user_input}")
            logger.info(f"Context ID: {context.context_id}, Task ID: {context.task_id}")

            # Get or create order
            order = self._get_or_create_order(context.task_id)

            # Extract chat history
            chat_history = self._extract_chat_history(context)

            # KEEP EXISTING EXTRACTION (regex-based)
            if chat_history:
                logger.info(f"Using chat history with {len(chat_history)} messages")
                order.extract_from_chat_history(chat_history)
            order.extract_from_text(user_input)

            # Format history for OpenAI
            formatted_history = self._format_history_for_llm(chat_history)

            # USE OPENAI TO GENERATE RESPONSE
            response_text = await self.openai_service.generate_response(
                user_message=user_input,
                order_state=order.to_dict(),
                chat_history=formatted_history
            )

            logger.info(f"Generated response: {response_text}")

            # KEEP EXISTING LOGIC for Message vs Task
            if order.is_complete():
                await self._handle_complete_order(context, event_queue, order, response_text)
            else:
                await self._handle_incomplete_order(context, event_queue, order, response_text)

        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
            await event_queue.close()
            raise

    def _strip_mcs_metadata(self, message):
        """Remove MCS internal metadata from a message before including in history"""
        from a2a.types import Message
        from copy import deepcopy

        # Create a clean copy of the message
        clean_message = deepcopy(message)

        # Remove MCS internal metadata
        if hasattr(clean_message, 'metadata') and clean_message.metadata:
            # Remove chat history metadata (MCS internal state)
            if 'copilotstudio.microsoft.com/a2a/chathistory' in clean_message.metadata:
                del clean_message.metadata['copilotstudio.microsoft.com/a2a/chathistory']

            # If metadata is now empty, set to None
            if not clean_message.metadata:
                clean_message.metadata = None

        return clean_message

    async def _handle_complete_order(
        self, context: RequestContext, event_queue: EventQueue, order: IceCreamOrder, response_text: str
    ) -> None:
        """Handle complete order - always return Task with completed status"""
        logger.info("Order is complete")
        logger.info(f"Final order: {order}")

        # Use LLM-generated response_text (already provided as parameter)
        response_message = new_agent_text_message(
            text=response_text,
            context_id=context.context_id,
            task_id=context.task_id
        )

        # Always return Task with completed status (repository pattern)
        # This works for both single-turn and multi-turn conversations
        logger.info("Returning Task with completed status (repository pattern)")

        # Build history - keep original message WITH metadata for completed tasks
        # MCS may need its metadata reflected back to properly close the task
        history = []
        if context.message:
            history.append(context.message)  # Keep original with metadata
        history.append(response_message)

        # Create Task with completed status and history
        task = Task(
            id=context.task_id,
            context_id=context.context_id,
            status=TaskStatus(
                state=TaskState.completed,
                message=response_message
            ),
            history=history
        )

        await event_queue.enqueue_event(task)
        await event_queue.close()

        # Clean up order by task_id
        if context.task_id in self.active_orders:
            logger.info(f"Cleaning up completed order for task_id: {context.task_id}")
            del self.active_orders[context.task_id]

    async def _handle_incomplete_order(
        self, context: RequestContext, event_queue: EventQueue, order: IceCreamOrder, response_text: str
    ) -> None:
        """Handle incomplete order with Task (input-required)"""
        logger.info("Order is incomplete - returning Task with input-required")
        logger.info(f"Current order state: flavor={order.flavor}, scoops={order.scoops}, container={order.container}")

        # Use LLM-generated response_text (already provided as parameter)
        response_message = new_agent_text_message(
            text=response_text,
            context_id=context.context_id,
            task_id=context.task_id
        )

        # Build history - strip MCS metadata from user message
        history = []
        if context.message:
            clean_user_message = self._strip_mcs_metadata(context.message)
            history.append(clean_user_message)
        history.append(response_message)

        # Create Task with input-required status
        task = Task(
            id=context.task_id,
            context_id=context.context_id,
            status=TaskStatus(
                state=TaskState.input_required,
                message=response_message
            ),
            history=history
        )

        await event_queue.enqueue_event(task)
        await event_queue.close()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Handle task cancellation"""
        logger.info(f"Cancelling task {context.task_id}")

        # Clean up order if exists
        if context.task_id in self.active_orders:
            logger.info(f"Cleaning up cancelled order for task_id: {context.task_id}")
            del self.active_orders[context.task_id]

        await event_queue.close()


# Define agent skill
skill = AgentSkill(
    id="ice-cream-order",
    name="Ice Cream Ordering",
    description="Order ice cream with your preferred flavor, scoops, and container type",
    tags=["ice-cream", "ordering", "food"],
    examples=[
        "I want a mint ice cream, with 2 scoops in a cup",
        "Give me 3 scoops of chocolate in a cone",
        "Order ice cream"
    ],
)

# Define agent card
agent_card = AgentCard(
    name="Ice Cream Agent",
    description="An agent that helps you order ice cream using Message/Task response pattern",
    version="1.0.0",
    url=BASE_URL,
    capabilities=AgentCapabilities(streaming=False),
    skills=[skill],
    defaultInputModes=["text"],
    defaultOutputModes=["text"],
)

# Create request handler with agent executor
request_handler = DefaultRequestHandler(
    agent_executor=IceCreamAgentExecutor(),
    task_store=InMemoryTaskStore(),
)

# Create A2A server
server = A2AStarletteApplication(
    agent_card=agent_card,
    http_handler=request_handler,
)

# Build ASGI application
app = server.build()

# Add request logging middleware for MCS debugging
app.add_middleware(RequestLoggingMiddleware)

# Add health endpoint
async def health_check(request):
    """Health check endpoint"""
    return JSONResponse({
        "status": "healthy",
        "service": "ice-cream-agent",
        "version": "1.0.0"
    })

app.add_route("/health", health_check, methods=["GET"])

if __name__ == "__main__":
    import uvicorn

    logger.info(f"Starting Ice Cream Agent on {BASE_URL}")
    logger.info("Agent implements emulator pattern:")
    logger.info("  - Complete requests → Message response")
    logger.info("  - Incomplete requests → Task response (input-required)")

    uvicorn.run(
        "agent:app",
        host="0.0.0.0",
        port=PORT,
        log_level=os.getenv("LOG_LEVEL", "INFO").lower(),
    )
