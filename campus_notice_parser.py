"""
Campus Notice Parser - Extracts information from placement notice documents

Parses .docx campus notice attachments to extract:
- Google Form links
- Deadlines
- Stipend/CTC
- CGPA criteria
- Eligible branches
"""

import re
import io
import logging
from typing import Optional, Dict, List
from datetime import datetime
import dateparser

try:
    from docx import Document
except ImportError:
    Document = None

logger = logging.getLogger(__name__)


class CampusNoticeParser:
    """Parser for campus placement notice documents."""
    
    # Patterns for extracting information
    FORM_LINK_PATTERNS = [
        r'https://forms\.gle/[A-Za-z0-9]+',
        r'https://docs\.google\.com/forms/[^\s\)]+',
        r'https://forms\.google\.com/[^\s\)]+',
    ]
    
    CTC_PATTERNS = [
        r'(?:CTC|Package|Salary|Stipend)[:\s]*(?:Rs\.?|INR|₹)?\s*([\d,\.]+)\s*(?:LPA|Lakhs?|K|per month|PM|/month)?',
        r'(?:Rs\.?|INR|₹)\s*([\d,\.]+)\s*(?:LPA|Lakhs?|CTC|per annum|PA|/annum)',
        r'(?:Stipend|Internship)[:\s]*(?:Rs\.?|INR|₹)?\s*([\d,\.]+)\s*(?:K|per month|PM|/month)?',
    ]
    
    CGPA_PATTERNS = [
        r'(?:CGPA|GPA|Percentage)[:\s]*(?:>=|>|≥|above|minimum)?\s*([\d\.]+)',
        r'(?:Minimum|Min\.?)\s*(?:CGPA|GPA|Percentage)[:\s]*([\d\.]+)',
        r'([\d\.]+)\s*(?:CGPA|GPA|Percentage)\s*(?:and above|or above|onwards)',
    ]
    
    BRANCH_PATTERNS = [
        r'\b(?:CSE|CS|Computer Science|Computer Engineering)\b',
        r'\b(?:ECE|Electronics|Electronics and Communication)\b',
        r'\b(?:EEE|EE|Electrical|Electrical and Electronics)\b',
        r'\b(?:MECH|ME|Mechanical|Mechanical Engineering)\b',
        r'\b(?:CIVIL|CE|Civil Engineering)\b',
        r'\b(?:COE|Computer Engineering)\b',
        r'\b(?:IT|Information Technology)\b',
        r'\b(?:All branches|All Branches|All B\.?E\.?|All B\.?Tech)\b',
    ]
    
    def __init__(self):
        """Initialize the parser."""
        if Document is None:
            logger.warning("python-docx not installed. Campus notice parsing will be limited.")
    
    def parse_notice(self, file_data: bytes, filename: str) -> Optional[Dict]:
        """
        Parse a campus notice document.
        
        Args:
            file_data: Document file as bytes
            filename: Original filename
            
        Returns:
            Dictionary with extracted information
        """
        try:
            # Extract text from document
            text = self._extract_text_from_docx(file_data, filename)
            
            if not text:
                logger.warning(f"Could not extract text from {filename}")
                return None
            
            logger.info(f"Extracted {len(text)} characters from {filename}")
            
            # Parse the text
            result = {
                'form_links': self._extract_form_links(text),
                'deadline': self._extract_deadline(text),
                'ctc_stipend': self._extract_ctc_stipend(text),
                'cgpa': self._extract_cgpa(text),
                'branches': self._extract_branches(text),
                'raw_text': text[:500]  # First 500 chars for reference
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error parsing campus notice {filename}: {e}")
            return None
    
    def _extract_text_from_docx(self, file_data: bytes, filename: str) -> Optional[str]:
        """Extract text from a .docx file."""
        try:
            if Document is None:
                logger.warning("python-docx not available")
                return None
            
            # Load document
            file_stream = io.BytesIO(file_data)
            doc = Document(file_stream)
            
            # Extract text from paragraphs
            paragraphs = []
            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text.strip())
            
            # Extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            paragraphs.append(cell.text.strip())
            
            full_text = '\n'.join(paragraphs)
            logger.debug(f"Extracted text from {len(doc.paragraphs)} paragraphs and {len(doc.tables)} tables")
            
            return full_text
            
        except Exception as e:
            logger.error(f"Error extracting text from docx: {e}")
            return None
    
    def _extract_form_links(self, text: str) -> List[str]:
        """Extract Google Form links from text."""
        links = []
        
        for pattern in self.FORM_LINK_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            links.extend(matches)
        
        # Remove duplicates while preserving order
        unique_links = []
        for link in links:
            if link not in unique_links:
                unique_links.append(link)
        
        logger.info(f"Found {len(unique_links)} form link(s)")
        return unique_links
    
    def _extract_deadline(self, text: str) -> Optional[datetime]:
        """Extract deadline from text."""
        try:
            # Keywords that indicate deadline information
            deadline_keywords = [
                'deadline', 'last date', 'apply by', 'submit by', 'before',
                'registration closes', 'closing date', 'due date', 'expires on'
            ]
            
            # Find sentences with deadline keywords
            sentences = text.split('\n')
            deadline_text = []
            
            for sentence in sentences:
                if any(keyword in sentence.lower() for keyword in deadline_keywords):
                    deadline_text.append(sentence)
            
            # Try to parse dates from deadline sentences
            settings = {
                'PREFER_DATES_FROM': 'future',
                'RELATIVE_BASE': datetime.now(),
                'RETURN_AS_TIMEZONE_AWARE': False,
            }
            
            for sentence in deadline_text:
                parsed = dateparser.parse(sentence, settings=settings)
                if parsed and parsed > datetime.now():
                    logger.info(f"Found deadline: {parsed}")
                    return parsed
            
            # If not found in deadline sentences, try entire text
            parsed = dateparser.parse(text, settings=settings)
            if parsed and parsed > datetime.now():
                logger.info(f"Found deadline in full text: {parsed}")
                return parsed
            
            logger.debug("No deadline found")
            return None
            
        except Exception as e:
            logger.error(f"Error extracting deadline: {e}")
            return None
    
    def _extract_ctc_stipend(self, text: str) -> List[str]:
        """Extract CTC/Stipend information."""
        ctc_info = []
        
        for pattern in self.CTC_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[0] if match[0] else match[1] if len(match) > 1 else ""
                
                if match:
                    # Clean up the number
                    cleaned = match.replace(',', '').strip()
                    ctc_info.append(cleaned)
        
        # Remove duplicates
        unique_ctc = list(set(ctc_info))
        
        if unique_ctc:
            logger.info(f"Found CTC/Stipend: {unique_ctc}")
        
        return unique_ctc
    
    def _extract_cgpa(self, text: str) -> Optional[str]:
        """Extract CGPA criteria."""
        for pattern in self.CGPA_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                # Get the first match (usually the most relevant)
                cgpa = matches[0]
                if isinstance(cgpa, tuple):
                    cgpa = cgpa[0] if cgpa[0] else cgpa[1] if len(cgpa) > 1 else None
                
                if cgpa:
                    logger.info(f"Found CGPA criteria: {cgpa}")
                    return cgpa
        
        logger.debug("No CGPA criteria found")
        return None
    
    def _extract_branches(self, text: str) -> List[str]:
        """Extract eligible branches."""
        branches = []
        
        for pattern in self.BRANCH_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            branches.extend(matches)
        
        # Remove duplicates while preserving order
        unique_branches = []
        for branch in branches:
            # Normalize branch names
            branch_normalized = branch.strip()
            if branch_normalized not in unique_branches:
                unique_branches.append(branch_normalized)
        
        if unique_branches:
            logger.info(f"Found branches: {unique_branches}")
        
        return unique_branches
    
    def format_notice_info(self, notice_data: Dict) -> str:
        """
        Format parsed notice information into a readable string.
        
        Args:
            notice_data: Parsed notice information
            
        Returns:
            Formatted string for task notes
        """
        lines = []
        
        lines.append("📋 CAMPUS PLACEMENT NOTICE")
        lines.append("")
        
        # Form links
        if notice_data.get('form_links'):
            lines.append("📝 Google Forms:")
            for i, link in enumerate(notice_data['form_links'], 1):
                lines.append(f"   {i}. {link}")
            lines.append("")
        
        # Deadline
        if notice_data.get('deadline'):
            deadline = notice_data['deadline']
            lines.append(f"⏰ Deadline: {deadline.strftime('%d %B %Y, %I:%M %p')}")
            
            # Add urgency indicator
            days_left = (deadline - datetime.now()).days
            if days_left <= 1:
                lines.append("   ⚠️ URGENT - Less than 24 hours left!")
            elif days_left <= 3:
                lines.append(f"   ⚠️ Only {days_left} days left!")
            else:
                lines.append(f"   📅 {days_left} days remaining")
            lines.append("")
        
        # CTC/Stipend
        if notice_data.get('ctc_stipend'):
            lines.append("💰 CTC/Stipend:")
            for ctc in notice_data['ctc_stipend']:
                lines.append(f"   • {ctc}")
            lines.append("")
        
        # CGPA criteria
        if notice_data.get('cgpa'):
            lines.append(f"📊 CGPA Criteria: {notice_data['cgpa']}")
            lines.append("")
        
        # Branches
        if notice_data.get('branches'):
            lines.append("🎓 Eligible Branches:")
            for branch in notice_data['branches']:
                lines.append(f"   • {branch}")
            lines.append("")
        
        lines.append("⚡ ACTION REQUIRED:")
        lines.append("   1. Review eligibility criteria")
        lines.append("   2. Fill the Google Form")
        lines.append("   3. Submit before deadline!")
        
        return '\n'.join(lines)
