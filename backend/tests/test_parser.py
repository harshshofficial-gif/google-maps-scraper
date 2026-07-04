import os
import tempfile
import pandas as pd
import pytest
from app.scraper.parser import generate_excel

def test_generate_excel_without_ai():
    data = [
        {"name": "Company A", "address": "Addr A", "rating": 4.5},
        {"name": "Company B", "address": "Addr B", "rating": 3.8}
    ]
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp_path = tmp.name
        
    try:
        generate_excel(data, tmp_path)
        assert os.path.exists(tmp_path)
        
        # Read back and verify columns
        df = pd.read_excel(tmp_path, sheet_name="Scrape Results")
        assert "Company Name" in df.columns
        assert "Rating" in df.columns
        assert "Industry" not in df.columns # Ensure AI columns are not created if not present
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

def test_generate_excel_with_ai():
    data = [
        {
            "name": "Company A",
            "address": "Addr A",
            "rating": 4.5,
            "Industry": "Software",
            "Target_Audience": "SaaS",
            "Lead_Quality_Score": 8,
            "AI_Summary": "High score."
        }
    ]
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp_path = tmp.name
        
    try:
        generate_excel(data, tmp_path)
        assert os.path.exists(tmp_path)
        
        # Read back and verify columns
        df = pd.read_excel(tmp_path, sheet_name="Scrape Results")
        assert "Company Name" in df.columns
        assert "Industry" in df.columns
        assert "Lead Quality Score" in df.columns
        assert df.loc[0, "Lead Quality Score"] == 8
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
