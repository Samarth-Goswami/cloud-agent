
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.agent.llm import generate_response
from app.agent.runtime import run_agent

app = FastAPI(
    title="Cloud Coding Agent",
    description="AI-powered cloud coding agent platform",
    version="1.0.0"
)


class ChatRequest(BaseModel):
    prompt: str


@app.get("/")
def home():
    return {
        "message": "Welcome to Cloud Coding Agent!",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/chat")
async def chat(request: ChatRequest):
    try:
        answer = await generate_response(request.prompt)

        return {
            "prompt": request.prompt,
            "response": answer
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"LLM request failed: {str(error)}"
        )


@app.post("/agent")
async def agent(request: ChatRequest):
    try:
        result = await run_agent(request.prompt)
        return result

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
