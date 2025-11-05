"""
Attachment Checker - Checks Excel/CSV files for student information

Specifically designed to check shortlisting attachments for Thapar students.
"""

import os
import io
import logging
from typing import Optional, Dict, List
import pandas as pd
import openpyxl

logger = logging.getLogger(__name__)


class AttachmentChecker:
    """Checker for analyzing email attachments for student information."""
    
    # Student information to search for
    STUDENT_INFO = {
        'name': 'gouri singh rawat',
        'roll_number': '102216122',
        'thapar_email': 'grawat_be22@thapar.edu',
        'personal_email': 'gouri03work@gmail.com'
    }
    
    def __init__(self, gmail_agent=None):
        """
        Initialize attachment checker.
        
        Args:
            gmail_agent: GmailAgent instance for downloading attachments
        """
        self.gmail_agent = gmail_agent
    
    def check_attachments_for_student(self, email: Dict) -> Dict:
        """
        Check all attachments in an email for student information.
        
        Args:
            email: Email dictionary with attachments list
            
        Returns:
            Dictionary with found status and details
        """
        result = {
            'found': False,
            'files_checked': [],
            'matched_in': None,
            'match_details': None
        }
        
        attachments = email.get('attachments', [])
        
        if not attachments:
            logger.debug("No attachments to check")
            return result
        
        logger.info(f"Checking {len(attachments)} attachment(s) for student info")
        
        for attachment in attachments:
            filename = attachment.get('filename', '')
            result['files_checked'].append(filename)
            
            # Skip non-Excel/CSV files
            if not any(ext in filename.lower() for ext in ['.xlsx', '.xls', '.csv']):
                logger.debug(f"Skipping non-Excel file: {filename}")
                continue
            
            # Download attachment
            if not self.gmail_agent:
                logger.warning("No Gmail agent provided, cannot download attachments")
                continue
            
            attachment_data = self.gmail_agent.download_attachment(
                email['id'],
                attachment['attachmentId'],
                filename
            )
            
            if not attachment_data:
                logger.warning(f"Failed to download: {filename}")
                continue
            
            # Check Excel/CSV file
            match_info = self._check_file_for_student(attachment_data, filename)
            
            if match_info['found']:
                result['found'] = True
                result['matched_in'] = filename
                result['match_details'] = match_info
                logger.info(f"✅ Student found in {filename}!")
                break
        
        return result
    
    def _check_file_for_student(self, file_data: bytes, filename: str) -> Dict:
        """
        Check a single Excel/CSV file for student information.
        
        Args:
            file_data: File content as bytes
            filename: Original filename
            
        Returns:
            Dictionary with found status and match details
        """
        result = {
            'found': False,
            'matched_field': None,
            'matched_value': None,
            'row_number': None
        }
        
        try:
            # Try to read as Excel or CSV
            df = self._read_file_to_dataframe(file_data, filename)
            
            if df is None or df.empty:
                logger.warning(f"Could not read or empty file: {filename}")
                return result
            
            logger.debug(f"Loaded file with {len(df)} rows and {len(df.columns)} columns")
            
            # Search for student information
            match = self._search_dataframe_for_student(df)
            
            if match:
                result.update(match)
            
            return result
            
        except Exception as e:
            logger.error(f"Error checking file {filename}: {e}")
            return result
    
    def _read_file_to_dataframe(self, file_data: bytes, filename: str) -> Optional[pd.DataFrame]:
        """Read Excel or CSV file into pandas DataFrame."""
        try:
            file_stream = io.BytesIO(file_data)
            
            if filename.lower().endswith('.csv'):
                # Try different encodings for CSV
                for encoding in ['utf-8', 'latin-1', 'cp1252']:
                    try:
                        file_stream.seek(0)
                        df = pd.read_csv(file_stream, encoding=encoding)
                        logger.debug(f"Successfully read CSV with {encoding} encoding")
                        return df
                    except UnicodeDecodeError:
                        continue
                
            elif filename.lower().endswith(('.xlsx', '.xls')):
                # Read Excel file
                df = pd.read_excel(file_stream, engine='openpyxl' if filename.endswith('.xlsx') else None)
                logger.debug(f"Successfully read Excel file")
                return df
            
            return None
            
        except Exception as e:
            logger.error(f"Error reading file to DataFrame: {e}")
            return None
    
    def _search_dataframe_for_student(self, df: pd.DataFrame) -> Optional[Dict]:
        """
        Search DataFrame for student information.
        
        Args:
            df: pandas DataFrame to search
            
        Returns:
            Match information if found, None otherwise
        """
        # Convert all columns to string for searching
        df_str = df.astype(str).apply(lambda x: x.str.lower())
        
        # Search criteria (in order of priority)
        search_criteria = [
            ('roll_number', self.STUDENT_INFO['roll_number'].lower()),
            ('thapar_email', self.STUDENT_INFO['thapar_email'].lower()),
            ('name', self.STUDENT_INFO['name'].lower()),
            ('personal_email', self.STUDENT_INFO['personal_email'].lower()),
        ]
        
        for field_name, search_value in search_criteria:
            # Search in all columns
            for col_idx, column in enumerate(df_str.columns):
                # Check if any cell in this column contains the search value
                mask = df_str[column].str.contains(search_value, na=False, regex=False)
                
                if mask.any():
                    # Found a match!
                    row_idx = mask.idxmax()  # Get first matching row
                    
                    logger.info(f"Match found: {field_name} = {search_value} in column '{column}' at row {row_idx + 2}")
                    
                    return {
                        'found': True,
                        'matched_field': field_name,
                        'matched_value': search_value,
                        'row_number': int(row_idx) + 2,  # +2 for Excel (1-indexed + header)
                        'column': str(column)
                    }
        
        logger.debug("No match found in file")
        return None
    
    def format_result_message(self, check_result: Dict) -> str:
        """
        Format the check result into a user-friendly message.
        
        Args:
            check_result: Result from check_attachments_for_student
            
        Returns:
            Formatted message string
        """
        if not check_result['found']:
            # Don't show "not found" message - we just won't create the task
            return ""
        
        filename = check_result['matched_in']
        details = check_result['match_details']
        
        message_parts = [
            f"🎉 YOU'RE SHORTLISTED!",
            f"📎 Found in: {filename}",
            f"✓ Matched: {details['matched_field']} ({details['matched_value']})",
            f"📍 Row {details['row_number']}, Column '{details['column']}'"
        ]
        
        return '\n'.join(message_parts)
