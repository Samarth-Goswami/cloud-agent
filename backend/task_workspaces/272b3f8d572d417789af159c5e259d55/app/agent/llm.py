
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=api_key)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


async def generate_response(prompt: str) -> str:
    """Send a prompt to Gemini and return its response."""

    response = await client.aio.models.generate_content(
        model=MODEL,
        contents=prompt
    )

    return response.text or ""
