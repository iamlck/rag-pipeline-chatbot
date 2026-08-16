from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from generation.llm_client import generate

load_dotenv()

app = FastAPI(title="Amazon Seller Support Assistant")

SYSTEM_PROMPT = (
    "You are a support assistant for third-party sellers on Amazon's "
    "marketplace, helping with fees, account rules, and code of conduct. "
    "You do not yet have retrieved policy documents to ground your answers "
    "in — retrieval is not wired up yet. If asked something requiring a "
    "specific fee amount or policy rule, say you don't have that "
    "information available yet rather than guessing. Do not answer "
    "questions from Amazon buyers/customers or about other platforms "
    "(eBay, Etsy, etc.) — explain this assistant is for Amazon sellers only."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    session_id: str
    query: str


class Citation(BaseModel):
    source: str
    page: int | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    # Scope guard, retrieval, and reranking are not wired in yet — this
    # calls the LLM directly with no document grounding.
    try:
        answer = generate(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": request.query},
            ]
        )
    except Exception as error:
        answer = f"Couldn't reach the LLM ({error}). Is it running?"

    return ChatResponse(answer=answer, citations=[])
