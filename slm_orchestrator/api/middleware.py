import uuid
import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from slm_orchestrator.utils.logger import get_logger, configure_logger

configure_logger()
log = get_logger("Middleware")

class EnterpriseMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start_time = time.time()
        
        # Add Request ID to logger context
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        try:
            response = await call_next(request)
            process_time = time.time() - start_time
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = str(process_time)
            
            log.info("api_call_success", 
                     path=request.url.path, 
                     method=request.method, 
                     status=response.status_code,
                     duration=process_time)
            
            return response
        except Exception as e:
            log.error("api_call_failed", error=str(e), path=request.url.path)
            raise e # Let Global Exception Handler catch it