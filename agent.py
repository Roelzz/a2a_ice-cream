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
import json
import copy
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


# Initial inventory configuration
INITIAL_INVENTORY = {
    "flavors": {
        "vanilla": 20,
        "chocolate": 15,
        "strawberry": 12,
        "mint": 18,
        "cookie": 10,
        "pistachio": 8,
        "lemon": 14
    },
    "containers": {
        "cup": 50,
        "cone": 30
    },
    "max_scoops_per_order": 10
}


class InventoryManager:
    """Manages ice cream shop inventory in-memory"""

    def __init__(self):
        # Deep copy to avoid modifying the constant
        self.inventory = copy.deepcopy(INITIAL_INVENTORY)
        logger.info("Initialized inventory")
        logger.info(f"Flavors: {self.inventory['flavors']}")
        logger.info(f"Containers: {self.inventory['containers']}")

    def get_stock(self, item_type: str, item_name: str = None) -> dict:
        """Get stock level(s)"""
        if item_type == "flavor":
            if item_name:
                return {"item": item_name, "stock": self.inventory["flavors"].get(item_name, 0)}
            return {"items": self.inventory["flavors"]}
        elif item_type == "container":
            if item_name:
                return {"item": item_name, "stock": self.inventory["containers"].get(item_name, 0)}
            return {"items": self.inventory["containers"]}
        return {"error": "Unknown item type"}

    def place_order(self, flavor: str, scoops: int, container: str) -> dict:
        """Place an order - subtract from inventory"""
        logger.info(f"Attempting to place order: {scoops} scoops of {flavor} in a {container}")

        # Validate flavor
        if flavor not in self.inventory["flavors"]:
            return {"success": False, "error": f"Flavor '{flavor}' not available"}

        # Check flavor stock
        if self.inventory["flavors"][flavor] <= 0:
            return {"success": False, "error": f"Sorry, {flavor} is out of stock"}

        # Validate container
        if container not in self.inventory["containers"]:
            return {"success": False, "error": f"Container '{container}' not available"}

        # Check container stock
        if self.inventory["containers"][container] <= 0:
            return {"success": False, "error": f"Sorry, {container}s are out of stock"}

        # Validate scoops
        if scoops > self.inventory["max_scoops_per_order"]:
            return {"success": False, "error": f"Maximum {self.inventory['max_scoops_per_order']} scoops per order"}

        # Subtract from inventory
        self.inventory["flavors"][flavor] -= 1  # Each order uses 1 unit of flavor
        self.inventory["containers"][container] -= 1

        logger.info(f"Order placed successfully")
        logger.info(f"Updated inventory - {flavor}: {self.inventory['flavors'][flavor]}, {container}: {self.inventory['containers'][container]}")

        return {
            "success": True,
            "order": {
                "flavor": flavor,
                "scoops": scoops,
                "container": container
            },
            "remaining_stock": {
                "flavor": self.inventory["flavors"][flavor],
                "container": self.inventory["containers"][container]
            }
        }

    def restock(self, user_name: str) -> dict:
        """Restock inventory - only Gary can do this"""
        logger.info(f"Restock requested by: {user_name}")

        # Check if user is Gary
        if user_name.lower() != "gary":
            logger.warning(f"Restock denied - user is not Gary: {user_name}")
            return {
                "success": False,
                "error": "Only Gary can restock the shop"
            }

        # Reset inventory
        self.inventory = copy.deepcopy(INITIAL_INVENTORY)
        logger.info("Inventory restocked to initial levels")

        return {
            "success": True,
            "message": "Inventory fully restocked",
            "inventory": self.inventory
        }

    def get_inventory_summary(self) -> str:
        """Get formatted inventory for LLM"""
        summary = "Current Inventory:\n"
        summary += "Flavors:\n"
        for flavor, stock in self.inventory["flavors"].items():
            status = "✓" if stock > 5 else "⚠️" if stock > 0 else "✗"
            summary += f"  {status} {flavor}: {stock} available\n"

        summary += "\nContainers:\n"
        for container, stock in self.inventory["containers"].items():
            status = "✓" if stock > 10 else "⚠️" if stock > 0 else "✗"
            summary += f"  {status} {container}: {stock} available\n"

        return summary


class OpenAIService:
    """LLM service with function calling for inventory management"""

    def __init__(self, inventory_manager: InventoryManager):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in .env")

        self.client = OpenAI(api_key=api_key)
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.inventory = inventory_manager

        self.system_prompt = """You are a friendly ice cream shop assistant managing inventory.

Your responsibilities:
1. Help customers order ice cream (flavor, scoops, container)
2. Check inventory before confirming orders
3. Handle restock requests (ONLY from Gary)
4. Be conversational and helpful

Rules:
- Always check inventory before placing an order
- If an item is out of stock, suggest alternatives
- Maximum 10 scoops per order
- Restock command only works if the user explicitly says they are Gary
- Be warm and friendly

IMPORTANT - When someone wants to order:
1. Check inventory for both the flavor AND container
2. IMMEDIATELY call place_order function to complete the order (don't just say you will)
3. After placing the order, respond with a natural confirmation message

When someone says "restock" or "refill stock":
- If they say "I'm Gary" or identify as Gary, use restock_shop with their name
- Otherwise, ask "Are you Gary?" before restocking
"""

        # Define tools for function calling
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "check_inventory",
                    "description": "Check current stock levels for flavors or containers",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "item_type": {
                                "type": "string",
                                "enum": ["flavor", "container"],
                                "description": "Type of item to check"
                            },
                            "item_name": {
                                "type": "string",
                                "description": "Optional: specific item name to check"
                            }
                        },
                        "required": ["item_type"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "place_order",
                    "description": "Place an ice cream order and subtract from inventory",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "flavor": {
                                "type": "string",
                                "enum": ["vanilla", "chocolate", "strawberry", "mint", "cookie", "pistachio", "lemon"]
                            },
                            "scoops": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 10
                            },
                            "container": {
                                "type": "string",
                                "enum": ["cup", "cone"]
                            }
                        },
                        "required": ["flavor", "scoops", "container"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "restock_shop",
                    "description": "Restock all inventory to initial levels. ONLY Gary can do this.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "user_name": {
                                "type": "string",
                                "description": "Name of the person requesting restock"
                            }
                        },
                        "required": ["user_name"]
                    }
                }
            }
        ]

    async def process_message(
        self,
        user_message: str,
        chat_history: list[dict]
    ) -> str:
        """Process message with function calling"""
        try:
            # Build inventory summary
            inventory_summary = self.inventory.get_inventory_summary()

            # Build messages
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "system", "content": f"\n{inventory_summary}"}
            ]

            # Add chat history
            messages.extend(chat_history[-5:])

            # Add current message
            messages.append({"role": "user", "content": user_message})

            logger.info(f"Calling OpenAI with function calling enabled")

            # Call OpenAI with tools
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice="auto",
                temperature=0.7,
                max_tokens=300
            )

            # Process response
            message = response.choices[0].message

            # Handle tool calls
            if message.tool_calls:
                logger.info(f"LLM requested {len(message.tool_calls)} tool call(s)")

                # Add assistant message with tool calls
                tool_calls_list = []
                for tc in message.tool_calls:
                    tool_calls_list.append({
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments
                        }
                    })

                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": tool_calls_list
                })

                # Execute each tool call and add results
                for tool_call in message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    logger.info(f"Executing function: {function_name} with args: {function_args}")

                    # Execute the function
                    result = self._execute_function(function_name, function_args)

                    logger.info(f"Function result: {result}")

                    # Add tool result message
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": json.dumps(result)
                    })

                # Get final response from LLM (with tools for potential follow-up calls)
                second_response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=self.tools,
                    tool_choice="auto",
                    temperature=0.7,
                    max_tokens=300
                )

                # Check if there are more tool calls
                second_message = second_response.choices[0].message
                if second_message.tool_calls:
                    # Recursively handle additional tool calls
                    logger.info(f"LLM requested {len(second_message.tool_calls)} additional tool call(s)")

                    # Add assistant message with tool calls
                    tool_calls_list = []
                    for tc in second_message.tool_calls:
                        tool_calls_list.append({
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        })

                    messages.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": tool_calls_list
                    })

                    # Execute each tool call
                    for tool_call in second_message.tool_calls:
                        function_name = tool_call.function.name
                        function_args = json.loads(tool_call.function.arguments)

                        logger.info(f"Executing function: {function_name} with args: {function_args}")

                        result = self._execute_function(function_name, function_args)

                        logger.info(f"Function result: {result}")

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": function_name,
                            "content": json.dumps(result)
                        })

                    # Get final response
                    final_response = self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        temperature=0.7,
                        max_tokens=300
                    )

                    return final_response.choices[0].message.content

                return second_message.content

            # No tool calls - return direct response
            return message.content

        except Exception as e:
            logger.error(f"OpenAI error: {e}", exc_info=True)
            return "I'm having trouble right now. Please try again!"

    def _execute_function(self, function_name: str, arguments: dict) -> dict:
        """Execute inventory functions"""
        if function_name == "check_inventory":
            return self.inventory.get_stock(
                arguments.get("item_type"),
                arguments.get("item_name")
            )

        elif function_name == "place_order":
            return self.inventory.place_order(
                arguments.get("flavor"),
                arguments.get("scoops"),
                arguments.get("container")
            )

        elif function_name == "restock_shop":
            return self.inventory.restock(
                arguments.get("user_name")
            )

        return {"error": "Unknown function"}


class IceCreamAgentExecutor(AgentExecutor):
    """LLM-driven ice cream agent with inventory management"""

    def __init__(self):
        super().__init__()
        self.inventory = InventoryManager()
        self.openai_service = OpenAIService(self.inventory)
        logger.info("Ice cream agent initialized with inventory management")

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute with LLM-driven inventory management"""
        try:
            user_input = context.get_user_input()
            logger.info(f"Received message: {user_input}")
            logger.info(f"Context ID: {context.context_id}, Task ID: {context.task_id}")

            # Extract chat history
            chat_history = self._extract_chat_history(context)
            formatted_history = self._format_history_for_llm(chat_history)

            # Let LLM process everything (no regex extraction)
            response_text = await self.openai_service.process_message(
                user_message=user_input,
                chat_history=formatted_history
            )

            logger.info(f"Generated response: {response_text}")

            # Always return Task with completed status
            # (since LLM handles the entire interaction)
            await self._send_response(context, event_queue, response_text)

        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
            await event_queue.close()
            raise

    def _format_history_for_llm(self, chat_history: list) -> list[dict]:
        """Convert MCS chat history to OpenAI format"""
        messages = []
        for msg in chat_history:
            role = "user" if msg.get("From") == "" else "assistant"
            content = msg.get("Text", "")
            if content:
                messages.append({"role": role, "content": content})
        return messages

    def _extract_chat_history(self, context: RequestContext) -> list:
        """Extract chat history from MCS metadata"""
        try:
            if not context.message:
                return []

            metadata = getattr(context.message, 'metadata', {})
            if not metadata:
                return []

            chat_history_key = "copilotstudio.microsoft.com/a2a/chathistory"
            if chat_history_key in metadata:
                history_data = metadata[chat_history_key]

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

    async def _send_response(
        self, context: RequestContext, event_queue: EventQueue, response_text: str
    ) -> None:
        """Send response as completed Task"""
        response_message = new_agent_text_message(
            text=response_text,
            context_id=context.context_id,
            task_id=context.task_id
        )

        # Build history
        history = []
        if context.message:
            history.append(context.message)
        history.append(response_message)

        # Create Task with completed status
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

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Handle task cancellation"""
        logger.info(f"Cancelling task {context.task_id}")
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
