"""
AI Personal Finance Manager - Excel Parser

Parses Excel files containing financial transaction data.
"""

import pandas as pd
from typing import Optional, Dict, Any, List
from pathlib import Path


class ExcelParser:
    """Parser for Excel transaction files"""
    
    def __init__(self):
        pass
    
    def parse(
        self,
        file_path: str,
        sheet_name: Optional[str] = None,
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Parse an Excel file
        
        Args:
            file_path: Path to Excel file
            sheet_name: Sheet name to parse (first sheet if None)
            **kwargs: Additional pandas read_excel options
            
        Returns:
            DataFrame with parsed data or None if parsing fails
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name, **kwargs)
            
            # If multiple sheets, return first or concat
            if isinstance(df, dict):
                if sheet_name:
                    return df.get(sheet_name)
                else:
                    # Return first sheet
                    return list(df.values())[0]
            
            return df
            
        except Exception as e:
            raise ValueError(f"Error parsing Excel file: {e}")
    
    def get_sheet_names(self, file_path: str) -> List[str]:
        """
        Get list of sheet names in Excel file
        
        Args:
            file_path: Path to Excel file
            
        Returns:
            List of sheet names
        """
        try:
            xl = pd.ExcelFile(file_path)
            return xl.sheet_names
        except Exception as e:
            raise ValueError(f"Error reading Excel file: {e}")
    
    def detect_header_row(
        self,
        file_path: str,
        sheet_name: Optional[str] = None,
        max_rows: int = 10
    ) -> int:
        """
        Detect the header row in an Excel file
        
        Args:
            file_path: Path to Excel file
            sheet_name: Sheet name to check
            max_rows: Maximum rows to check
            
        Returns:
            Row index of header (0-based)
        """
        try:
            # Read without header
            df = pd.read_excel(file_path, sheet_name=sheet_name, header=None, nrows=max_rows)
            
            # Look for row that looks like a header
            for i in range(len(df)):
                row = df.iloc[i]
                # Check if row contains common header keywords
                if any('date' in str(cell).lower() or 'amount' in str(cell).lower() 
                       for cell in row if pd.notna(cell)):
                    return i
            
            return 0  # Default to first row
            
        except Exception as e:
            raise ValueError(f"Error detecting header: {e}")


# Convenience function
def parse_excel(file_path: str, **kwargs) -> Optional[pd.DataFrame]:
    """Parse an Excel file"""
    parser = ExcelParser()
    return parser.parse(file_path, **kwargs)
