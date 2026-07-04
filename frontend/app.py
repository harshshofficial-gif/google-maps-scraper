import time
import io
import requests
import pandas as pd
import streamlit as st

# Page Configuration
st.set_page_config(
    page_title="Maps Extract — Lead Intelligence Platform",
    page_icon="📍",
    layout="wide",  # Upgraded to wide layout for rich dashboard feel
    initial_sidebar_state="expanded"
)

# Premium Custom CSS Injection
st.markdown("""
<style>
    /* Import modern typography */
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }
    
    /* Hide default Streamlit clutter */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Custom container designs */
    .dashboard-header {
        text-align: left;
        margin-bottom: 2rem;
        padding-bottom: 1.5rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    .title-gradient {
        background: linear-gradient(135deg, #00D2FF 0%, #00A3FF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 2.5rem;
        letter-spacing: -0.05em;
    }
    
    .subtitle {
        color: #94A3B8;
        font-size: 1rem;
        margin-top: 0.5rem;
    }
    
    /* Sidebar styling */
    .sidebar .sidebar-content {
        background-color: #121A2E;
    }
    
    /* Metrics panel card wrapper */
    div[data-testid="metric-container"] {
        background-color: #121A2E !important;
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
        padding: 1.25rem !important;
        border-radius: 12px !important;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
    }
    
    div[data-testid="metric-container"] label {
        color: #94A3B8 !important;
        font-size: 0.85rem !important;
        font-weight: 500 !important;
    }
    
    div[data-testid="metric-container"] div[data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-size: 1.75rem !important;
        font-weight: 700 !important;
    }

    /* Status containers and tables */
    .stTable {
        border-radius: 12px;
        overflow: hidden;
    }
    
    .success-card {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(5, 150, 105, 0.05) 100%);
        border: 1px solid rgba(16, 185, 129, 0.2);
        border-radius: 12px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar Configuration
st.sidebar.image("https://img.icons8.com/nolan/96/map-marker.png", width=64)
st.sidebar.markdown("## **📍 Maps Extract**")
st.sidebar.caption("v2.1 Lead Intelligence Platform")
st.sidebar.markdown("---")

st.sidebar.markdown("### ⚙️ Settings")
backend_url = st.sidebar.text_input(
    "FastAPI Backend URL",
    value="http://backend:8000",
    help="Define target backend API address for task execution requests."
)

enable_ai_scoring = st.sidebar.toggle(
    "Enable AI Lead Enrichment",
    value=False,
    help="Check to enrich extracted B2B lead profiles with Industry Classification, Target Audience, Lead Quality Score, and AI Summaries using OpenAI's GPT-4o-mini."
)

st.sidebar.markdown("---")
st.sidebar.markdown("""
### 💡 Core Pipeline
1. **Search Query**: Crawls listings matching keywords.
2. **Scraper Extraction**: Fetches telephone, rating, and authority sites.
3. **AI Classification**: Evaluates business value score (1-10).
4. **Excel Export**: Delivers formatted XLS spreadsheets.
""")

# Dashboard Main Header
st.markdown("""
<div class="dashboard-header">
    <span class="title-gradient">📍 Maps Extract Studio</span>
    <div class="subtitle">Search, extract, and score targeted B2B leads from Google Maps instantly.</div>
</div>
""", unsafe_allow_html=True)

# Main form container centered
col_left, col_center, col_right = st.columns([1, 4, 1])
with col_center:
    with st.container():
        # Setup form block
        with st.form("scraper_form", border=True):
            st.markdown("##### 🔍 Configure Extraction Job")
            
            company_input = st.text_input(
                "Search query / Company Name",
                placeholder="e.g. Software companies in Munich, Dental clinics London, Stripe...",
                help="Type target location keywords or specific company name queries."
            )
            
            location_filter = st.radio(
                "Filter Regional Listings",
                options=["All", "India Only", "Outside India"],
                index=0,
                horizontal=True,
                help="Exclude or include addresses containing Indian regional tags."
            )
            
            st.markdown("<br>", unsafe_allow_html=True)
            submit_btn = st.form_submit_button("🚀 Start Lead Extraction", use_container_width=True)

# Process Results & Polling
if submit_btn:
    if not company_input.strip():
        st.warning("Please specify a search query or company name.")
    else:
        try:
            # POST request payload to initialize scrape
            response = requests.post(
                f"{backend_url}/api/v1/scrape",
                json={
                    "company": company_input,
                    "location_filter": location_filter,
                    "enable_ai_scoring": enable_ai_scoring
                },
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                job_id = data.get("job_id")
                
                # Dynamic feedback container
                with st.status("Initializing extraction task in background...", expanded=True) as status_box:
                    completed = False
                    polling_delay = 3
                    
                    while not completed:
                        try:
                            status_response = requests.get(
                                f"{backend_url}/api/v1/status/{job_id}",
                                timeout=5
                            )
                            
                            if status_response.status_code == 200:
                                status_data = status_response.json()
                                status_str = status_data.get("status")
                                progress = status_data.get("progress", 0)
                                message = status_data.get("message", "")
                                
                                # Update progress bar and status panel dynamically
                                status_box.update(
                                    label=f"[{progress}%] {message}", 
                                    state="running" if status_str in ["PENDING", "PROGRESS"] else "complete"
                                )
                                
                                if status_str == "SUCCESS":
                                    completed = True
                                    status_box.update(label="🎉 Extraction successfully completed!", state="complete", expanded=False)
                                    
                                    result_data = status_data.get("result", {})
                                    if isinstance(result_data, dict) and "result" in result_data:
                                        result_data = result_data.get("result", {})
                                    
                                    raw_url = result_data.get("download_url", "")
                                    results_count = result_data.get("results_count", 0)
                                    used_s3 = result_data.get("used_s3", False)
                                    
                                    if raw_url.startswith("/"):
                                        download_url = f"{backend_url}{raw_url}"
                                    else:
                                        download_url = raw_url
                                        
                                    storage_mode = "Cloud S3 Storage" if used_s3 else "Local Disk Storage"
                                    
                                    # Fetch Excel file content
                                    file_response = requests.get(download_url, timeout=10)
                                    if file_response.status_code == 200:
                                        file_bytes = file_response.content
                                        
                                        # Parse results inside Pandas for preview and metrics
                                        df_preview = pd.read_excel(io.BytesIO(file_bytes))
                                        
                                        st.markdown("---")
                                        st.markdown("### 📊 Lead Analytics Summary")
                                        
                                        # Render Metric Columns
                                        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
                                        with col_m1:
                                            st.metric("Total Leads Extracted", f"📇 {len(df_preview)}")
                                            
                                        with col_m2:
                                            phone_col = "Phone Number" if "Phone Number" in df_preview.columns else "phone"
                                            if phone_col in df_preview.columns:
                                                valid_phones = df_preview[phone_col].dropna().astype(str).str.strip().str.len() > 5
                                                phone_count = valid_phones.sum()
                                            else:
                                                phone_count = 0
                                            st.metric("Leads with Phone Numbers", f"📞 {phone_count}")
                                            
                                        with col_m3:
                                            rating_col = "Rating" if "Rating" in df_preview.columns else "rating"
                                            if rating_col in df_preview.columns:
                                                valid_ratings = pd.to_numeric(df_preview[rating_col], errors='coerce').dropna()
                                                avg_rating = round(valid_ratings.mean(), 1) if not valid_ratings.empty else 0.0
                                            else:
                                                avg_rating = 0.0
                                            st.metric("Average Rating", f"⭐ {avg_rating}" if avg_rating > 0 else "N/A")
                                            
                                        with col_m4:
                                            if "Industry" in df_preview.columns:
                                                valid_industries = df_preview["Industry"].dropna().astype(str).str.strip()
                                                industry_mode = valid_industries.mode()
                                                top_industry = industry_mode.iloc[0] if not industry_mode.empty else "N/A"
                                                if len(str(top_industry)) > 15:
                                                    top_industry = str(top_industry)[:15] + "..."
                                                st.metric("Top Industry Class", top_industry)
                                            else:
                                                web_col = "Website" if "Website" in df_preview.columns else "website"
                                                if web_col in df_preview.columns:
                                                    valid_webs = df_preview[web_col].dropna().astype(str).str.strip().str.len() > 5
                                                    web_count = valid_webs.sum()
                                                else:
                                                    web_count = 0
                                                st.metric("Websites Discovered", f"🌐 {web_count}")
                                                
                                        # Render styled table preview
                                        st.markdown("### 📋 Leads Preview")
                                        st.dataframe(
                                            df_preview,
                                            use_container_width=True,
                                            hide_index=True
                                        )
                                        
                                        # Primary Call To Action Download Button
                                        st.markdown("---")
                                        resolved_filter = result_data.get("location_filter", location_filter)
                                        ai_enriched = "Yes (GPT-4o-mini)" if result_data.get("enable_ai_scoring", False) else "No"
                                        
                                        col_info, col_dl = st.columns([2, 1])
                                        with col_info:
                                            st.markdown(f"""
                                            **Extraction metadata:**
                                            * Filter Scope: `{resolved_filter}`
                                            * AI Enrichment: `{ai_enriched}`
                                            * Storage Engine: `{storage_mode}`
                                            """)
                                        with col_dl:
                                            st.download_button(
                                                label="📥 Download Formatted Excel Sheet",
                                                data=file_bytes,
                                                file_name=result_data.get("filename", "scrape_results.xlsx"),
                                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                use_container_width=True,
                                                type="primary"
                                            )
                                    else:
                                        st.error("Failed to download generated Excel report from backend server.")
                                        
                                elif status_str == "FAILURE":
                                    completed = True
                                    status_box.update(label="❌ Scraping Job failed!", state="error", expanded=True)
                                    st.error(f"Task failure reason: {message}")
                                else:
                                    # Sleep and keep polling
                                    time.sleep(polling_delay)
                            else:
                                st.error(f"Backend API returned server error status: {status_response.status_code}")
                                completed = True
                                
                        except requests.exceptions.RequestException as poll_err:
                            st.error(f"Polling connection failure: {str(poll_err)}")
                            completed = True
            else:
                st.error(f"Scraper job submission failed: {response.text}")
                
        except requests.exceptions.RequestException as e:
            st.error(f"Could not connect to FastAPI server. Please check backend URL connection configuration. Error: {str(e)}")
