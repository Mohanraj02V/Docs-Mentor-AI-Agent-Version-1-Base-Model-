import time
import logging

logger = logging.getLogger(__name__)

class LoggingMiddleware:
    """Middleware for request logging"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # Start timer
        start_time = time.time()
        
        # Process request
        response = self.get_response(request)
        
        # Calculate response time
        response_time = time.time() - start_time
        
        # Log request details
        logger.info(
            f"Method: {request.method}, "
            f"Path: {request.path}, "
            f"Status: {response.status_code}, "
            f"Response Time: {response_time:.2f}s, "
            f"User: {request.user if request.user.is_authenticated else 'Anonymous'}"
        )
        
        return response