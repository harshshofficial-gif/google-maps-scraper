import os
import json
import logging
from openai import OpenAI
from pydantic import BaseModel
from app.core.config import settings

logger = logging.getLogger(__name__)

# Pydantic model for structured output validation
class LeadEnrichment(BaseModel):
    Industry: str
    Target_Audience: str
    Lead_Quality_Score: int
    AI_Summary: str

def enrich_lead_data(business_data: dict) -> dict:
    """
    Enriches business lead data using OpenAI's structured outputs.
    Takes a dictionary containing fields like 'name', 'address', 'website', 'rating', 'reviews_count'.
    Returns a dictionary matching the schema:
    {
      "Industry": str,
      "Target_Audience": str,
      "Lead_Quality_Score": int,
      "AI_Summary": str
    }
    """
    # Default values in case LLM fails or is not configured
    default_response = {
        "Industry": "N/A",
        "Target_Audience": "N/A",
        "Lead_Quality_Score": 1,
        "AI_Summary": "AI lead enrichment not performed or failed."
    }

    # Retrieve API key
    api_key = settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.warning("OPENAI_API_KEY is not configured. Returning default fallback values.")
        return default_response

    try:
        # Initialize client with retrieved key
        client = OpenAI(api_key=api_key)
        
        # Extract inputs safely
        name = business_data.get("name") or "N/A"
        address = business_data.get("address") or "N/A"
        website = business_data.get("website") or "N/A"
        rating = business_data.get("rating") or "N/A"
        reviews_count = business_data.get("reviews_count") or "N/A"
        
        user_prompt = (
            f"Business Name: {name}\n"
            f"Address: {address}\n"
            f"Website: {website}\n"
            f"Rating: {rating}\n"
            f"Reviews Count: {reviews_count}\n"
        )
        
        # Attempt structured output parsing using client.beta.chat.completions.parse
        try:
            completion = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an expert B2B Data Analyst. Your job is to enrich lead data for businesses. "
                            "Based on the provided business name, address, website, and reviews, classify the primary "
                            "industry, define the key target audience, score the lead quality from 1 to 10 (where 10 is "
                            "an excellent high-value B2B lead and 1 is a low-quality lead/irrelevant), and write a short summary "
                            "explaining the score."
                        )
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                response_format=LeadEnrichment,
                timeout=15.0
            )
            
            parsed_response = completion.choices[0].message.parsed
            if parsed_response:
                return parsed_response.model_dump()
        except AttributeError:
            # Fallback for older openai versions that lack client.beta.chat.completions.parse
            completion = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an expert B2B Data Analyst. Your job is to enrich lead data for businesses. "
                            "Based on the provided business name, address, website, and reviews, classify the primary "
                            "industry, define the key target audience, score the lead quality from 1 to 10 (where 10 is "
                            "an excellent high-value B2B lead and 1 is a low-quality lead/irrelevant), and write a short summary "
                            "explaining the score. "
                            "You must return a JSON object with the exact keys: Industry, Target_Audience, Lead_Quality_Score, AI_Summary."
                        )
                    },
                    {
                        "role": "user",
                        "content": user_prompt
                    }
                ],
                response_format={"type": "json_object"},
                timeout=15.0
            )
            content = completion.choices[0].message.content
            if content:
                data = json.loads(content)
                # Validate and return
                return LeadEnrichment(**data).model_dump()
        
        logger.error("Failed to parse OpenAI response.")
        return default_response
            
    except Exception as e:
        logger.error(f"Error enriching lead data via OpenAI: {str(e)}", exc_info=True)
        return default_response
