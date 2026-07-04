import os
from typing import Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from celery.result import AsyncResult

from app.worker.celery_app import celery_app
from app.worker.tasks import scrape_company_task, DOWNLOADS_DIR

router = APIRouter()

class ScrapeRequest(BaseModel):
    company: str
    location_filter: str = "All"
    enable_ai_scoring: bool = False

class ScrapeResponse(BaseModel):
    job_id: str
    status: str

@router.post("/scrape", response_model=ScrapeResponse)
def trigger_scrape(request: ScrapeRequest):
    """
    Endpoint to trigger an asynchronous scraping job for a company.
    Returns the job ID to poll for status.
    """
    if not request.company.strip():
        raise HTTPException(status_code=400, detail="Company query string cannot be empty")
        
    task = scrape_company_task.delay(
        request.company,
        request.location_filter,
        request.enable_ai_scoring
    )
    return {"job_id": task.id, "status": "PENDING"}


@router.get("/status/{job_id}")
def get_scrape_status(job_id: str):
    """
    Endpoint to check the status of a scraping job.
    Returns status, percentage progress, and S3/local download URL if completed.
    """
    task_result = AsyncResult(job_id, app=celery_app)
    
    response = {
        "job_id": job_id,
        "status": task_result.status,
        "progress": 0,
        "message": "",
        "result": None
    }
    
    if task_result.status == "PENDING":
        response["message"] = "Task is pending in queue..."
    elif task_result.status == "PROGRESS":
        info = task_result.info or {}
        response["progress"] = info.get("percent", 0)
        response["message"] = info.get("status", "Task in progress...")
    elif task_result.status == "SUCCESS":
        response["progress"] = 100
        response["message"] = "Completed"
        response["result"] = task_result.result
    elif task_result.status == "FAILURE":
        response["progress"] = 100
        response["message"] = str(task_result.info or "Unknown error occurred")
        
    return response


@router.get("/download/{filename}")
def download_local_file(filename: str):
    """
    Fallback endpoint to download generated Excel files directly from
    the container storage if S3 was not used or failed.
    """
    # Prevent directory traversal attacks
    safe_filename = os.path.basename(filename)
    file_path = os.path.join(DOWNLOADS_DIR, safe_filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Requested file not found or has expired")
        
    return FileResponse(
        path=file_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=safe_filename
    )
