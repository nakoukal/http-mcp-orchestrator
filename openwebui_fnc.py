from typing import Optional, Callable, Awaitable
from pydantic import BaseModel, Field
import os
import time
import requests
import asyncio


class Pipe:
    class Valves(BaseModel):
        dwh_assistant_url: str = Field(default="http://localhost:8090/query")
        dwh_bearer_token: str = Field(
            default="", description="Optional bearer token for authentication"
        )
        emit_interval: float = Field(
            default=2.0, description="Interval in seconds between status emissions"
        )
        enable_status_indicator: bool = Field(
            default=True, description="Enable or disable status indicator emissions"
        )
        request_timeout: int = Field(
            default=120, description="Timeout in seconds for DWH Assistant calls"
        )
        include_raw_data: bool = Field(
            default=False, description="Include raw response data for debugging"
        )

    def __init__(self):
        self.type = "pipe"
        self.id = "dwh_assistant_pipe"
        self.name = "DWH Assistant Pipe"
        self.valves = self.Valves()
        self.last_emit_time = 0

    async def emit_status(
        self,
        __event_emitter__: Callable[[dict], Awaitable[None]],
        level: str,
        message: str,
        done: bool,
    ):
        current_time = time.time()
        if (
            __event_emitter__
            and self.valves.enable_status_indicator
            and (
                current_time - self.last_emit_time >= self.valves.emit_interval or done
            )
        ):
            await __event_emitter__(
                {
                    "type": "status",
                    "data": {
                        "status": "complete" if done else "in_progress",
                        "level": level,
                        "description": message,
                        "done": done,
                    },
                }
            )
            self.last_emit_time = current_time

    async def pipe(
        self,
        body: dict,
        __user__: Optional[dict] = None,
        __event_emitter__: Callable[[dict], Awaitable[None]] = None,
        __event_call__: Callable[[dict], Awaitable[dict]] = None,
    ) -> Optional[dict]:
        await self.emit_status(
            __event_emitter__, "info", "Connecting to DWH Assistant...", False
        )

        messages = body.get("messages", [])

        if messages:
            # Extract user question from the last message
            question = messages[-1]["content"]
            if "Prompt: " in question:
                question = question.split("Prompt: ")[-1]

            try:
                # Prepare headers
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                }

                # Add bearer token if provided
                if self.valves.dwh_bearer_token:
                    headers["Authorization"] = f"Bearer {self.valves.dwh_bearer_token}"

                # Prepare payload for DWH Assistant orchestrator
                payload = {
                    "text": question,
                    "context": {"domain": "data_warehouse"},
                    "prefer_servers": ["qdrant_server"],
                    "include_raw_data": self.valves.include_raw_data,
                }

                await self.emit_status(
                    __event_emitter__,
                    "info",
                    "Processing query with AI orchestrator...",
                    False,
                )

                async def call_dwh_assistant():
                    try:
                        response = requests.post(
                            self.valves.dwh_assistant_url,
                            json=payload,
                            headers=headers,
                            timeout=self.valves.request_timeout,
                        )
                        response.raise_for_status()
                        result = response.json()

                        # Extract the AI-processed response
                        if result.get("success") and "response" in result:
                            return result["response"]
                        else:
                            error_msg = result.get(
                                "error", "Unknown error from DWH Assistant"
                            )
                            raise Exception(f"DWH Assistant error: {error_msg}")

                    except requests.Timeout:
                        raise Exception(
                            f"DWH Assistant call timed out after {self.valves.request_timeout} seconds"
                        )
                    except requests.RequestException as e:
                        raise Exception(f"Error calling DWH Assistant: {str(e)}")
                    except Exception as e:
                        raise Exception(
                            f"Error processing DWH Assistant response: {str(e)}"
                        )

                dwh_response = await asyncio.create_task(call_dwh_assistant())

                # Add the response to messages for context
                body["messages"].append({"role": "assistant", "content": dwh_response})

                await self.emit_status(
                    __event_emitter__, "info", "Query completed successfully", True
                )

                # Return the DWH Assistant response directly
                return dwh_response

            except Exception as e:
                error_message = f"Error during DWH Assistant query: {str(e)}"
                await self.emit_status(
                    __event_emitter__,
                    "error",
                    error_message,
                    True,
                )

                # Return error message directly
                error_response = f"Omlouvám se, ale došlo k chybě při komunikaci s DWH Assistant: {str(e)}"
                body["messages"].append(
                    {"role": "assistant", "content": error_response}
                )
                return error_response
        else:
            await self.emit_status(
                __event_emitter__,
                "error",
                "No messages found in the request body",
                True,
            )
            error_response = "Nebyla nalezena žádná zpráva v požadavku."
            body["messages"].append(
                {
                    "role": "assistant",
                    "content": error_response,
                }
            )
            return error_response
