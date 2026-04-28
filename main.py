from dotenv import load_dotenv
load_dotenv()
import os
import time
import base64
import httpx
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Image Generation Service",
    description="HuggingFace Inference API wrapper for image generation",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Config from environment variables ────────────────────────────────────────
HF_API_TOKEN      = os.getenv("HF_API_TOKEN", "")
MODEL_ID          = os.getenv("MODEL_ID", "stabilityai/stable-diffusion-xl-base-1.0")
MAX_RETRIES       = int(os.getenv("MAX_RETRIES", "5"))
RETRY_DELAY       = int(os.getenv("RETRY_DELAY_SECONDS", "10"))
HF_INFERENCE_URL  = f"https://router.huggingface.co/hf-inference/models/{MODEL_ID}"
# ── Prompt enhancement ────────────────────────────────────────────────────────
QUALITY_SUFFIX = (
    ", highly detailed, sharp focus, 4k resolution, "
    "professional photography, cinematic lighting"
)
NEGATIVE_PROMPT = (
    "blurry, bad anatomy, extra limbs, poorly drawn, "
    "low quality, watermark, text, signature"
)


def enhance_prompt(raw_prompt: str) -> str:
    """Append quality boosters to any user prompt."""
    cleaned = raw_prompt.strip().rstrip(".,")
    return cleaned + QUALITY_SUFFIX


# ── Request / Response schemas ────────────────────────────────────────────────
class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500,
                        description="What to generate")
    negative_prompt: Optional[str] = Field(
        None, description="What to avoid in the image"
    )
    width: Optional[int]  = Field(1024, description="Image width  (default 1024)")
    height: Optional[int] = Field(1024, description="Image height (default 1024)")
    num_inference_steps: Optional[int] = Field(
        30, ge=10, le=50, description="Diffusion steps (10-50)"
    )


class GenerateResponse(BaseModel):
    status: str
    image_base64: Optional[str] = None
    prompt_used: Optional[str]  = None
    model_used: str             = MODEL_ID
    message: Optional[str]      = None


# ── Core HuggingFace call with retry loop ────────────────────────────────────
async def call_hf_api(payload: dict) -> bytes:
    """
    POST to the HuggingFace Inference API.
    Retries on 503 (model loading / cold start) up to MAX_RETRIES times.
    Returns raw image bytes on success.
    """
    headers = {"Authorization": f"Bearer {HF_API_TOKEN}"}

    async with httpx.AsyncClient(timeout=120.0) as client:
        for attempt in range(1, MAX_RETRIES + 1):
            logger.info(f"HF API attempt {attempt}/{MAX_RETRIES} → {HF_INFERENCE_URL}")
            response = await client.post(HF_INFERENCE_URL,
                                         headers=headers,
                                         json=payload)

            if response.status_code == 200:
                logger.info("HF API returned 200 ✓")
                return response.content          # raw image bytes

            if response.status_code == 503:
                logger.warning(
                    f"Model loading (503). "
                    f"Waiting {RETRY_DELAY}s before retry…"
                )
                time.sleep(RETRY_DELAY)
                continue

            # Any other error — fail fast
            logger.error(f"HF API error {response.status_code}: {response.text}")
            raise HTTPException(
                status_code=502,
                detail=f"HuggingFace API error {response.status_code}: {response.text}",
            )

    raise HTTPException(
        status_code=504,
        detail=(
            f"Model did not become ready after {MAX_RETRIES} retries. "
            "The model may still be loading on HuggingFace servers. "
            "Please retry in a minute."
        ),
    )


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Used by Render health checks and UptimeRobot pings."""
    return {"status": "ok", "model": MODEL_ID}


@app.post("/generate", response_model=GenerateResponse)
async def generate_image(req: GenerateRequest):
    """
    Main image generation endpoint.
    Accepts a prompt, enhances it, calls HuggingFace, returns base64 image.
    """
    if not HF_API_TOKEN:
        raise HTTPException(
            status_code=500,
            detail="HF_API_TOKEN environment variable is not set.",
        )

    enhanced = enhance_prompt(req.prompt)
    neg      = req.negative_prompt or NEGATIVE_PROMPT

    payload = {
    "inputs": enhanced,
    "negative_prompt": neg,
    "width":  req.width,
    "height": req.height,
    "num_inference_steps": req.num_inference_steps,
    }

    logger.info(f"Generating image for prompt: '{enhanced}'")
    image_bytes  = await call_hf_api(payload)
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")

    return GenerateResponse(
        status="success",
        image_base64=image_base64,
        prompt_used=enhanced,
        model_used=MODEL_ID,
    )
