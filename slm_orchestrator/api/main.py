import yaml
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slm_orchestrator.services.chat_service import OrchestratorService
from slm_orchestrator.api.middleware import EnterpriseMiddleware
from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from slm_orchestrator.api.limiter import RateLimitMiddleware

def load_config():
    with open("slm_orchestrator/configs/orchestrator_config.yaml", "r") as f:
        return yaml.safe_load(f)

config = load_config()
app = FastAPI(title="Enterprise SLM Orchestrator")

# Add Middleware
app.add_middleware(EnterpriseMiddleware)
app.add_middleware(RateLimitMiddleware, config=config)
orchestrator = OrchestratorService(config)

class ChatRequest(BaseModel):
    session_id: str
    query: str
    user_role: str = "employee"

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": "Internal Server Error", "detail": str(exc), "request_id": request.headers.get("X-Request-ID")}
    )

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    result = await orchestrator.handle_chat(
        session_id=request.session_id,
        query=request.query,
        user_role=request.user_role
    )
    return result

@app.post("/chat/stream")
async def chat_stream_endpoint(request: ChatRequest):
    """
    Returns a stream of Server-Sent Events (SSE) compatible JSON lines.
    """
    return StreamingResponse(
        orchestrator.handle_chat_stream(
            session_id=request.session_id,
            query=request.query,
            user_role=request.user_role
        ),
        media_type="application/x-ndjson" # Newline Delimited JSON
    )


# 2. Feedback Request Model
class FeedbackRequest(BaseModel):
    session_id: str
    rating: int # 1 or -1
    comment: str = None

@app.post("/feedback")
async def feedback_endpoint(request: FeedbackRequest):
    """
    Receives user thumbs up/down. 
    Retrieves the last Q/A from memory and saves to Dataset.
    """
    # Retrieve the actual text conversation from Redis Memory
    # (We assume the UI sends the ID, and we look up what was said)
    # For simplicity, we assume the Frontend sends the context, 
    # OR we implement a 'get_last_turn' in Memory.
    
    # Simple version: Retrieve last user/assistant pair from Redis
    history = await orchestrator.memory.get_history(request.session_id, limit=2)
    if len(history) >= 2:
        # history format is ["User: ...", "Assistant: ..."]
        # Parse it back (Basic parsing)
        query = history[0].split(":", 1)[1].strip()
        response = history[1].split(":", 1)[1].strip()
        
        await orchestrator.feedback_mgr.save_feedback(
            session_id=request.session_id,
            query=query,
            response=response,
            rating=request.rating,
            comment=request.comment
        )
        return {"status": "recorded"}
    else:
        return {"status": "error", "message": "Session history not found"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config['app']['host'], port=config['app']['port'])