from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ncp_services.routes import router as ncp_router
from shared.utils import custom_logger
import uvicorn

from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

# Imports required for scheduling
from pytz import timezone
from adoption_metrics import adoptionmetrics
import os
from fastapi import FastAPI
from datetime import datetime
from contextlib import asynccontextmanager
from apscheduler.schedulers.background import BackgroundScheduler  # runs tasks in the background
from apscheduler.triggers.cron import CronTrigger  # allows us to specify a recurring time for execution
from apscheduler.triggers.interval import IntervalTrigger # allows us to specify a delay based recurring execution


# Ensure the scheduler is a singleton
scheduler = None

def my_daily_task():
    print(f"Task is running at {datetime.now()}")
    _ = adoptionmetrics.main()

def start_scheduler():
    global scheduler
    if not scheduler:  # Initialize only if not already initialized
        print(f"Initializing scheduler in process ID: {os.getpid()}")
        scheduler = BackgroundScheduler()
        # CronTrigger for every Sunday at 9 PM IST
        ist = timezone("Asia/Kolkata")
        trigger = CronTrigger(day_of_week="sun", hour=21, minute=0, timezone=ist)
        # trigger = IntervalTrigger(seconds=30)
        scheduler.add_job(my_daily_task, trigger)
        scheduler.start()

app = FastAPI()

class MaxRequestBodySizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Change the max size to whatever you need (in bytes)
        request.state.max_body_size = 5 * 1024 * 1024 * 1024  # 5 GB
        response = await call_next(request)
        return response
 
log = custom_logger.logger

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Add Max Request Body Size Middleware
app.add_middleware(MaxRequestBodySizeMiddleware)

# Custom Middleware for adding security headers
@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    # response.headers["Content-Security-Policy"] = "default-src 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response

# Include routes from sara
app.include_router(ncp_router, prefix="/ncp", tags=["NCP"])

# Ensure the scheduler shuts down properly on application exit.
@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if scheduler:
        scheduler.shutdown()

if __name__ == "__main__":
  start_scheduler()  # Start the scheduler
  uvicorn.run("app:app", host="0.0.0.0", port=8080 ,workers=3) # ,workers=3, reload=True, loop="asyncio"