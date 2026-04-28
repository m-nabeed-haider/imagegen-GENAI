"""
image_gen_tool.py
─────────────────
LangChain tool wrapper for the image generation service.
Drop this file into your main multi-agent / RAG project.

Usage
-----
from image_gen_tool import ImageGenerationTool

tools = [ImageGenerationTool()]          # add to your agent's tool list

The tool accepts a plain text prompt and returns either:
  • A dict  {"status": "success", "image_base64": "...", "prompt_used": "..."}
  • A dict  {"status": "error",   "message": "..."}

Your UI layer can render the base64 string directly:
  <img src="data:image/png;base64,{image_base64}" />
"""

import os
import httpx
from typing import Type
from pydantic import BaseModel, Field
from langchain.tools import BaseTool

# ── Config ────────────────────────────────────────────────────────────────────
# Set this in your main project's .env or environment
IMAGE_SERVICE_URL = os.getenv(
    "IMAGE_SERVICE_URL",
    "https://your-app.onrender.com",   # ← replace with your Render URL
)

# Must be long — cold starts can take 60-90 s (Render wakeup + HF model load)
REQUEST_TIMEOUT = float(os.getenv("IMAGE_SERVICE_TIMEOUT", "120"))


# ── Input schema (LangChain uses this for validation + agent descriptions) ────
class ImageGenInput(BaseModel):
    prompt: str = Field(
        ...,
        description=(
            "A clear, descriptive text prompt for the image to generate. "
            "Be specific about subject, style, mood, and setting. "
            "Example: 'a red fox sitting in a snowy forest at dusk'"
        ),
    )


# ── Tool ──────────────────────────────────────────────────────────────────────
class ImageGenerationTool(BaseTool):
    name: str = "image_generation"
    description: str = (
        "Use this tool whenever the user asks to generate, create, draw, "
        "or visualize an image. Input must be a descriptive text prompt. "
        "Returns a base64-encoded PNG image."
    )
    args_schema: Type[BaseModel] = ImageGenInput

    # return_direct=True means LangGraph will return the tool output
    # straight to the user without passing back through the LLM.
    # Set to False if you want the LLM to narrate the result first.
    return_direct: bool = False

    def _run(self, prompt: str) -> dict:
        """Synchronous call — used by standard LangChain AgentExecutor."""
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self._arun(prompt))

    async def _arun(self, prompt: str) -> dict:
        """
        Async call — preferred when running inside LangGraph async flows.
        Calls POST /generate on your Render service and returns the response.
        """
        url = f"{IMAGE_SERVICE_URL.rstrip('/')}/generate"

        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(
                    url,
                    json={"prompt": prompt},
                )

            if response.status_code == 200:
                data = response.json()
                return {
                    "status":       "success",
                    "image_base64": data.get("image_base64"),
                    "prompt_used":  data.get("prompt_used"),
                    "model_used":   data.get("model_used"),
                }

            # Non-200 from our own service
            return {
                "status":  "error",
                "message": f"Image service returned {response.status_code}: {response.text}",
            }

        except httpx.TimeoutException:
            return {
                "status":  "error",
                "message": (
                    "Image generation timed out. The model may be waking up — "
                    "please try again in 30 seconds."
                ),
            }
        except httpx.RequestError as exc:
            return {
                "status":  "error",
                "message": f"Could not reach image service: {exc}",
            }


# ── Quick smoke-test (run directly: python image_gen_tool.py) ─────────────────
if __name__ == "__main__":
    import asyncio, json

    async def test():
        tool   = ImageGenerationTool()
        result = await tool._arun("a futuristic city skyline at night")
        # Don't print base64 — just confirm keys and status
        print("status     :", result.get("status"))
        print("prompt_used:", result.get("prompt_used"))
        print("model_used :", result.get("model_used"))
        b64 = result.get("image_base64", "")
        print("image_base64 length:", len(b64), "chars")

    asyncio.run(test())
