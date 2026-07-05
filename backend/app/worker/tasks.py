import os
import logging
import time
import boto3
from botocore.exceptions import NoCredentialsError, ClientError

from app.worker.celery_app import celery_app
from app.core.config import settings
from app.scraper.fallback import scrape_google_maps
from app.scraper.parser import generate_excel

logger = logging.getLogger(__name__)

# Ensure local downloads folder exists for fallback file storage
DOWNLOADS_DIR = "/tmp/google_maps_scraper_downloads"
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

def is_address_in_india(address) -> bool:
    if not address or not isinstance(address, str) or address == "N/A":
        return False
    addr_lower = address.lower()
    
    # Check for direct "india" mention with word boundaries
    import re
    if re.search(r'\bindia\b', addr_lower):
        return True
        
    # Check for Indian states, union territories, or major cities
    indian_locations = [
        "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa", "gujarat", 
        "haryana", "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", 
        "maharashtra", "manipur", "meghalaya", "mizoram", "nagaland", "odisha", "punjab", 
        "rajasthan", "sikkim", "tamil nadu", "telangana", "tripura", "uttar pradesh", 
        "uttarakhand", "west bengal", "andaman and nicobar", "chandigarh", "dadra and nagar haveli", 
        "daman and diu", "delhi", "jammu", "kashmir", "ladakh", "lakshadweep", "puducherry", 
        "pondicherry", "mumbai", "bengaluru", "bangalore", "hyderabad", "ahmedabad", "chennai", 
        "kolkata", "surat", "pune", "jaipur", "lucknow", "kanpur", "nagpur", "indore", "thane", 
        "bhopal", "patna", "vadodara", "ghaziabad", "ludhiana", "agra", "nashik", "faridabad", 
        "meerut", "rajkot", "varanasi", "srinagar", "amritsar", "navi mumbai", "allahabad", 
        "prayagraj", "howrah", "coimbatore", "vijayawada", "jodhpur", "madurai", "raipur", 
        "guwahati", "solapur", "hubli", "dharwad", "mysore", "mysuru", "gurugram", "gurgaon", "noida"
    ]
    
    import re
    for loc in indian_locations:
        pattern = r'\b' + re.escape(loc) + r'\b'
        if re.search(pattern, addr_lower):
            return True
            
    return False

@celery_app.task(bind=True)
def scrape_company_task(self, company: str, location_filter: str = "All", enable_ai_scoring: bool = False):
    """
    Celery task to scrape Google Maps data for a given company.
    Saves results to Excel and uploads to AWS S3 (or falls back to local storage).
    """
    logger.info(f"Task {self.request.id} started for company: {company} with filter: {location_filter}")
    
    # Update state to PROGRESS
    self.update_state(
        state="PROGRESS",
        meta={"status": "Starting search on Google Maps...", "percent": 10}
    )
    
    try:
        # Step 1: Scrape Maps data (SerpApi with Playwright fallback)
        self.update_state(
            state="PROGRESS",
            meta={"status": f"Scraping data for {location_filter} (SerpApi/Playwright)...", "percent": 30}
        )
        
        # Modify query if needed for regional targeting
        search_query = company
        if location_filter == "India Only" and "india" not in company.lower():
            search_query = f"{company} India"
        elif location_filter == "Outside India":
            intl_keywords = [
                "usa", "uk", "london", "singapore", "california", "america", "europe", "germany", 
                "france", "australia", "canada", "new york", "san francisco", "dubai", "japan", 
                "tokyo", "paris", "berlin", "sydney", "toronto", "seattle"
            ]
            company_lower = company.lower()
            if not any(kw in company_lower for kw in intl_keywords):
                search_query = f"{company} USA"
            
        results = scrape_google_maps(search_query)
        
        # Post-scrape filtering
        if location_filter == "India Only":
            results = [r for r in results if is_address_in_india(r.get("address", ""))]
        elif location_filter == "Outside India":
            results = [r for r in results if not is_address_in_india(r.get("address", ""))]
        
        if not results:
            logger.warning(f"No results found for company: {company}")
            self.update_state(
                state="PROGRESS",
                meta={"status": "No details found, creating empty report...", "percent": 60}
            )
            
        # Step 1.5: AI Lead Enrichment
        if enable_ai_scoring and results:
            self.update_state(
                state="PROGRESS",
                meta={"status": "Enriching lead details with AI classification...", "percent": 45}
            )
            from app.llm.analyzer import enrich_lead_data
            total_results = len(results)
            for idx, record in enumerate(results):
                self.update_state(
                    state="PROGRESS",
                    meta={
                        "status": f"Enriching lead {idx + 1}/{total_results} with AI...",
                        "percent": int(45 + (idx / total_results) * 20)
                    }
                )
                ai_data = enrich_lead_data(record)
                record["Industry"] = ai_data.get("Industry", "N/A")
                record["Target_Audience"] = ai_data.get("Target_Audience", "N/A")
                record["Lead_Quality_Score"] = ai_data.get("Lead_Quality_Score", 1)
                record["AI_Summary"] = ai_data.get("AI_Summary", "AI summary unavailable.")

        # Step 2: Format & Generate Excel file
        self.update_state(
            state="PROGRESS",
            meta={"status": "Formatting results to Excel...", "percent": 70}
        )
        filename = f"scrape_results_{self.request.id}.xlsx"
        local_file_path = os.path.join(DOWNLOADS_DIR, filename)
        
        generate_excel(results, local_file_path)
        logger.info(f"Generated local Excel file at {local_file_path}")

        # Step 3: Upload Excel to S3 or fallback to local serving
        self.update_state(
            state="PROGRESS",
            meta={"status": "Uploading Excel file...", "percent": 85}
        )
        
        download_url = None
        used_s3 = False
        
        if settings.S3_BUCKET_NAME and settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
            try:
                logger.info(f"Uploading {filename} to S3 bucket {settings.S3_BUCKET_NAME}")
                s3_client = boto3.client(
                    "s3",
                    aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                    region_name=settings.AWS_REGION
                )
                
                s3_client.upload_file(local_file_path, settings.S3_BUCKET_NAME, filename)
                
                # Generate pre-signed URL (valid for 24 hours)
                download_url = s3_client.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': settings.S3_BUCKET_NAME, 'Key': filename},
                    ExpiresIn=86400
                )
                used_s3 = True
                logger.info(f"S3 upload successful. Pre-signed URL: {download_url}")
            except (NoCredentialsError, ClientError) as e:
                logger.error(f"S3 upload failed: {str(e)}. Falling back to local serving.")
        
        # Local fallback if S3 is not configured or failed
        if not download_url:
            # We will serve this file via a FastAPI download endpoint
            download_url = f"/api/v1/download/{filename}"
            logger.info(f"Using local download fallback: {download_url}")

        self.update_state(
            state="SUCCESS",
            meta={
                "status": "Task completed successfully",
                "percent": 100,
                "result": {
                    "company": company,
                    "location_filter": location_filter,
                    "enable_ai_scoring": enable_ai_scoring,
                    "results_count": len(results),
                    "download_url": download_url,
                    "used_s3": used_s3,
                    "filename": filename
                }
            }
        )
        
        return {
            "status": "COMPLETED",
            "company": company,
            "location_filter": location_filter,
            "enable_ai_scoring": enable_ai_scoring,
            "results_count": len(results),
            "download_url": download_url,
            "used_s3": used_s3,
            "filename": filename
        }

    except Exception as e:
        logger.error(f"Task failed: {str(e)}", exc_info=True)
        self.update_state(
            state="FAILURE",
            meta={
                "status": f"Task failed: {str(e)}",
                "percent": 100
            }
        )
        raise e
