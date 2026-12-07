"""
AI Personal Finance Manager - CSV Parser

Parses CSV files containing financial transaction data.
"""

import pandas as pd
from typing import Optional, Dict, Any, List
from pathlib import Path

from utils.normalizer import DataNormalizer


class CSVParser:
    """Parser for CSV transaction files"""
    
    def __init__(self):
        self.normalizer = DataNormalizer()
    
    def parse(
        self,
        file_path: str,
        encoding: Optional[str] = None,
        **kwargs
    ) -> Optional[pd.DataFrame]:
        """
        Parse a CSV file
        
        Args:
            file_path: Path to CSV file
            encoding: File encoding (auto-detected if None)
            **kwargs: Additional pandas read_csv options
            
        Returns:
            DataFrame with parsed data or None if parsing fails
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Try different encodings
        encodings = [encoding] if encoding else ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        
        for enc in encodings:
            try:
                df = pd.read_csv(file_path, encoding=enc, **kwargs)
                return df
            except UnicodeDecodeError:
                continue
            except Exception as e:
                raise ValueError(f"Error parsing CSV: {e}")
        
        raise ValueError("Could not decode CSV file with any encoding")
    
    def detect_columns(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        Detect standard column names from DataFrame
        
        Args:
            df: DataFrame with transaction data
            
        Returns:
            Dictionary mapping standard names to detected column names
        """
        column_mappings = {
            'date': ['date', 'transaction_date', 'date_posted', 'posting_date', 'date posted', 'transaction date'],
            'description': ['description', 'transaction_description', 'desc', 'narrative', 'memo', 'payee', 'name'],
            'amount': ['amount', 'transaction_amount', 'value', 'sum', 'total'],
            'debit': ['debit', 'debit_amount', 'withdrawal', 'money_out'],
            'credit': ['credit', 'credit_amount', 'deposit', 'money_in'],
            'category': ['category', 'transaction_category', 'type'],
        }
        
        detected = {}
        df_columns_lower = {col.lower(): col for col in df.columns}
        
        for standard, possible in column_mappings.items():
            for p in possible:
                if p in df_columns_lower:
                    detected[standard] = df_columns_lower[p]
                    break
        
        return detected
    
    def standardize_columns(
        self,
        df: pd.DataFrame,
        column_mapping: Optional[Dict[str, str]] = None
    ) -> pd.DataFrame:
        """
        Standardize column names
        
        Args:
            df: DataFrame with transaction data
            column_mapping: Optional custom column mapping
            
        Returns:
            DataFrame with standardized column names
        """
        df = df.copy()
        
        if column_mapping is None:
            column_mapping = self.detect_columns(df)
        
        # Rename columns
        rename_map = {v: k for k, v in column_mapping.items() if v}
        df.rename(columns=rename_map, inplace=True)
        
        return df


# Convenience function
def parse_csv(file_path: str, **kwargs) -> Optional[pd.DataFrame]:
    """Parse a CSV file"""
    parser = CSVParser()
    return parser.parse(file_path, **kwargs)
