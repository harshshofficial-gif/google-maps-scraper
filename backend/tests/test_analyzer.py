import pytest
from unittest.mock import patch, MagicMock
from app.llm.analyzer import enrich_lead_data

def test_enrich_lead_data_missing_api_key():
    # Test that analyzer returns default mapping when api key is not set
    with patch("app.core.config.settings.OPENAI_API_KEY", ""):
        with patch("os.getenv", return_value=""):
            result = enrich_lead_data({"name": "Test"})
            assert result["Industry"] == "N/A"
            assert result["Lead_Quality_Score"] == 1
            assert "not performed or failed" in result["AI_Summary"]

def test_enrich_lead_data_success():
    # Test typical GPT-4o-mini structured output success path
    mock_client = MagicMock()
    class DummyParsed:
        def model_dump(self):
            return {
                "Industry": "SaaS",
                "Target_Audience": "Enterprises",
                "Lead_Quality_Score": 8,
                "AI_Summary": "Great B2B fit."
            }
            
    mock_choice = MagicMock()
    mock_choice.message.parsed = DummyParsed()
    mock_client.beta.chat.completions.parse.return_value.choices = [mock_choice]
    
    with patch("app.llm.analyzer.OpenAI", return_value=mock_client):
        with patch("app.core.config.settings.OPENAI_API_KEY", "test-key"):
            result = enrich_lead_data({"name": "Stripe", "website": "stripe.com"})
            assert result["Industry"] == "SaaS"
            assert result["Lead_Quality_Score"] == 8
            assert result["AI_Summary"] == "Great B2B fit."

def test_enrich_lead_data_fallback():
    # Test older library fallback (AttributeError on client.beta.chat.completions.parse)
    mock_client = MagicMock()
    # Delete beta completions attribute to trigger AttributeError
    del mock_client.beta
    
    mock_choice = MagicMock()
    mock_choice.message.content = '{"Industry": "Retail", "Target_Audience": "Consumers", "Lead_Quality_Score": 5, "AI_Summary": "B2C company."}'
    mock_client.chat.completions.create.return_value.choices = [mock_choice]
    
    with patch("app.llm.analyzer.OpenAI", return_value=mock_client):
        with patch("app.core.config.settings.OPENAI_API_KEY", "test-key"):
            result = enrich_lead_data({"name": "E-shop"})
            assert result["Industry"] == "Retail"
            assert result["Lead_Quality_Score"] == 5
            assert result["Target_Audience"] == "Consumers"
