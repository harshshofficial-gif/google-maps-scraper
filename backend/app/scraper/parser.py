import os
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

def generate_excel(data: list[dict], file_path: str) -> None:
    """
    Takes list of scraped details, converts them to a Pandas DataFrame,
    and formats them as a clean, styled Excel sheet using openpyxl.
    """
    if not data:
        # Create an empty excel file with headers just in case
        data = [{
            "name": "",
            "address": "",
            "phone": "",
            "website": "",
            "rating": "",
            "reviews_count": "",
            "maps_url": "",
            "source": ""
        }]

    # Define standard columns mapping
    df = pd.DataFrame(data)
    
    # Rename columns for presentation
    column_mapping = {
        "name": "Company Name",
        "address": "Address",
        "phone": "Phone Number",
        "website": "Website",
        "rating": "Rating",
        "reviews_count": "Review Count",
        "maps_url": "Google Maps Link",
        "source": "Data Source"
    }
    
    # Dynamically include AI columns if present in the data
    ai_mapping = {
        "Industry": "Industry",
        "Target_Audience": "Target Audience",
        "Lead_Quality_Score": "Lead Quality Score",
        "AI_Summary": "AI Summary"
    }
    
    has_ai = any(col in df.columns for col in ai_mapping.keys())
    if has_ai:
        column_mapping.update(ai_mapping)
        
    # Ensure all mapping columns exist
    for col in column_mapping.keys():
        if col not in df.columns:
            df[col] = ""
            
    df = df[list(column_mapping.keys())] # reorder columns
    df = df.rename(columns=column_mapping)

    # Save to Excel using openpyxl engine
    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Scrape Results", index=False)
        
        # Get sheet object to style it
        workbook = writer.book
        worksheet = writer.sheets["Scrape Results"]
        
        # Design Styles
        header_font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid") # Dark Blue
        data_font = Font(name="Segoe UI", size=10)
        
        border_side = Side(border_style="thin", color="D9D9D9")
        thin_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
        
        # Style header row
        for col_idx in range(1, len(df.columns) + 1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = thin_border
            
        # Soft pastel color fills for each column to make them distinct and easy to read
        column_colors = [
            "F1F5F9",  # Slate (Company Name)
            "F8FAFC",  # White/Slate (Address)
            "ECFDF5",  # Emerald (Phone Number)
            "EFF6FF",  # Blue (Website)
            "FEF3C7",  # Amber (Rating)
            "FFF7ED",  # Orange (Review Count)
            "F5F3FF",  # Violet (Google Maps Link)
            "FAFAF9",  # Stone (Data Source)
            "ECFEFF",  # Cyan (Industry)
            "FFF1F2",  # Rose (Target Audience)
            "F0FDF4",  # Green (Lead Quality Score)
            "FAF5FF"   # Purple (AI Summary)
        ]

        # Style data rows
        for row_idx in range(2, len(df) + 2):
            for col_idx in range(1, len(df.columns) + 1):
                cell = worksheet.cell(row=row_idx, column=col_idx)
                cell.font = data_font
                cell.border = thin_border
                
                # Apply column specific background color
                col_color = column_colors[(col_idx - 1) % len(column_colors)]
                cell.fill = PatternFill(start_color=col_color, end_color=col_color, fill_type="solid")
                
                # Alignments
                col_name = df.columns[col_idx - 1]
                if col_name in ["Rating", "Review Count", "Data Source", "Lead Quality Score"]:
                    cell.alignment = Alignment(horizontal="center")
                else:
                    cell.alignment = Alignment(horizontal="left")
                    
        # Auto-adjust column widths with minimum sizes
        for col in worksheet.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val = str(cell.value or '')
                if len(val) > max_len:
                    max_len = len(val)
            
            # Set width with padding
            worksheet.column_dimensions[col_letter].width = max(max_len + 3, 12)
            
        # Set specific row heights
        worksheet.row_dimensions[1].height = 28  # Header
        for r in range(2, len(df) + 2):
            worksheet.row_dimensions[r].height = 20  # Data rows
