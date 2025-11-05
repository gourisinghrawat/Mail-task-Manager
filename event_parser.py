"""
Event Parser - Extracts structured data from emails using free NLP tools

Uses regex patterns and dateparser (free) to extract event information.
No paid APIs required - all processing is local.
"""

import re
import logging
from typing import Optional, Dict
from datetime import datetime, timedelta

import dateparser

logger = logging.getLogger(__name__)


class EventParser:
    """Parser for extracting event information from emails."""
    
    # Keywords for different event types (Thapar placement workflow)
    EVENT_KEYWORDS = {
        'campus_notice': [
            'campus notice', 'campus notices', 'new application', 'new applications',
            'apply', 'application open', 'registration', 'register', 'new opportunity'
        ],
        'shortlisting': [
            'shortlist', 'shortlisted', 'shortlisting', 'selected for', 
            'eligible', 'eligibility', 'cleared', 'qualified'
        ],
        'venue_timing': [
            'venue', 'timing', 'timings', 'schedule', 'scheduled', 'reporting time',
            'report at', 'location', 'room', 'hall', 'block'
        ],
        'online_assessment': [
            'OA', 'online assessment', 'test link', 'online test', 'coding test',
            'assessment link', 'hackerrank', 'codility', 'hirepro', 'amcat'
        ],
        'incampus_assessment': [
            'incampus assessment', 'in-campus assessment', 'on-campus test',
            'campus test', 'written test', 'pen paper', 'offline test'
        ],
        'interview': [
            'interview', 'round', 'discussion', 'meet', 'call',
            'screening', 'conversation', 'talk', 'chat', 'technical round',
            'HR round', 'online interview', 'incampus interview', 'in-campus interview'
        ],
        'deadline': [
            'deadline', 'due', 'submit', 'submission', 'last date',
            'expires', 'closing date', 'apply by', 'register by', 'before'
        ],
        'offer': [
            'offer', 'offer letter', 'congratulations', 'selected',
            'joining', 'onboarding', 'placement', 'placed'
        ]
    }
    
    # Company name patterns (common tech companies)
    COMPANY_PATTERNS = [
        r'\b(Google|Microsoft|Amazon|Apple|Meta|Facebook|Netflix|Tesla|'
        r'IBM|Oracle|Adobe|Salesforce|Intel|NVIDIA|AMD|PayPal|Uber|'
        r'Lyft|Airbnb|Twitter|LinkedIn|Spotify|Zoom|Slack|Atlassian|'
        r'Shopify|Square|Stripe|Coinbase|TCS|Infosys|Wipro|HCL|'
        r'Accenture|Cognizant|Capgemini|Deloitte|EY|KPMG|PwC)\b',
    ]
    
    # Date/time patterns
    DATE_PATTERNS = [
        r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',  # DD/MM/YYYY or MM/DD/YYYY
        r'\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b',    # YYYY-MM-DD
        r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b',
        r'\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b',
    ]
    
    TIME_PATTERNS = [
        r'\b\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)\b',
        r'\b\d{1,2}:\d{2}\b',
    ]
    
    def __init__(self):
        """Initialize the parser."""
        self.company_regex = re.compile('|'.join(self.COMPANY_PATTERNS), re.IGNORECASE)
    
    def parse_email(self, email: Dict) -> Optional[Dict]:
        """
        Parse an email and extract event information.
        
        Args:
            email: Email dictionary with subject, body, snippet, etc.
            
        Returns:
            Dictionary with extracted event data or None
        """
        try:
            subject = email.get('subject', '')
            body = email.get('body', '')
            snippet = email.get('snippet', '')
            
            # Combine text for analysis
            full_text = f"{subject}\n{snippet}\n{body[:1000]}"  # Limit body to 1000 chars
            
            # Detect event type
            event_type = self._detect_event_type(full_text)
            if not event_type:
                logger.debug(f"No event type detected in email: {subject[:50]}")
                return None
            
            # Extract company name
            company = self._extract_company(full_text, email.get('from', ''))
            
            # Extract date/time
            due_date = self._extract_datetime(full_text)
            
            # Build title
            title = self._build_title(event_type, company, subject)
            
            # Extract notes
            notes = self._extract_notes(full_text, event_type)
            
            event_data = {
                'title': title,
                'event_type': event_type,
                'company': company,
                'due_date': due_date,
                'notes': notes,
            }
            
            logger.info(f"Parsed event: {title}")
            return event_data
            
        except Exception as e:
            logger.error(f"Error parsing email: {e}")
            return None
    
    def _detect_event_type(self, text: str) -> Optional[str]:
        """Detect the type of event from text."""
        text_lower = text.lower()
        
        # Count keyword matches for each event type
        scores = {}
        for event_type, keywords in self.EVENT_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            scores[event_type] = score
        
        # Return event type with highest score
        if max(scores.values()) > 0:
            return max(scores, key=scores.get)
        
        return None
    
    def _extract_company(self, text: str, from_email: str) -> Optional[str]:
        """Extract company name from text or email address."""
        # Try to find company name in text
        match = self.company_regex.search(text)
        if match:
            return match.group(0)
        
        # Try to extract from email domain
        email_match = re.search(r'@([a-zA-Z0-9-]+)\.[a-zA-Z]{2,}', from_email)
        if email_match:
            domain = email_match.group(1)
            # Clean up common email domains
            if domain.lower() not in ['gmail', 'yahoo', 'outlook', 'hotmail', 'mail', 'email']:
                return domain.title()
        
        return None
    
    def _extract_datetime(self, text: str) -> Optional[datetime]:
        """Extract date and time from text using dateparser."""
        try:
            # Try dateparser with various settings
            settings = {
                'PREFER_DATES_FROM': 'future',
                'RELATIVE_BASE': datetime.now(),
                'RETURN_AS_TIMEZONE_AWARE': False,
            }
            
            # Find potential date strings
            date_matches = []
            for pattern in self.DATE_PATTERNS:
                matches = re.findall(pattern, text, re.IGNORECASE)
                date_matches.extend(matches)
            
            # Find time strings
            time_matches = []
            for pattern in self.TIME_PATTERNS:
                matches = re.findall(pattern, text, re.IGNORECASE)
                time_matches.extend(matches)
            
            # Try to parse date and time combinations
            for date_str in date_matches:
                for time_str in time_matches:
                    combined = f"{date_str} {time_str}"
                    parsed = dateparser.parse(combined, settings=settings)
                    if parsed and parsed > datetime.now():
                        logger.debug(f"Parsed datetime: {parsed} from '{combined}'")
                        return parsed
            
            # Try just dates
            for date_str in date_matches:
                parsed = dateparser.parse(date_str, settings=settings)
                if parsed and parsed.date() >= datetime.now().date():
                    logger.debug(f"Parsed date: {parsed} from '{date_str}'")
                    return parsed
            
            # Try parsing the entire text (dateparser is smart)
            parsed = dateparser.parse(text[:500], settings=settings)
            if parsed and parsed > datetime.now():
                logger.debug(f"Parsed datetime from full text: {parsed}")
                return parsed
            
            logger.debug("No valid date/time found")
            return None
            
        except Exception as e:
            logger.error(f"Error extracting datetime: {e}")
            return None
    
    def _build_title(self, event_type: str, company: Optional[str], 
                    subject: str) -> str:
        """Build a task title from extracted information."""
        # Use the email subject directly as the task title
        # This avoids confusion from extracting wrong company names (like "Google" from Google Meet links)
        
        # Clean subject of common email prefixes
        subject_clean = re.sub(r'^(Re:|Fwd:|FW:|RE:)\s*', '', subject, flags=re.IGNORECASE)
        subject_clean = subject_clean.strip()
        
        # If subject is empty or too generic, add event type
        if not subject_clean or len(subject_clean) < 5:
            event_type_map = {
                'campus_notice': 'New Application',
                'shortlisting': 'Shortlisted',
                'venue_timing': 'Venue & Timing',
                'online_assessment': 'Online Assessment',
                'incampus_assessment': 'In-Campus Assessment',
                'interview': 'Interview',
                'deadline': 'Deadline',
                'offer': 'Offer'
            }
            return event_type_map.get(event_type, event_type.title())
        
        # Use subject as-is (it already contains company name and context)
        return subject_clean
    
    def _extract_notes(self, text: str, event_type: str) -> str:
        """Extract relevant notes from the email text."""
        notes = []
        
        # Extract meeting links (Zoom, Google Meet, Teams, etc.)
        link_patterns = [
            r'https://[^\s]*zoom\.us/[^\s]*',
            r'https://meet\.google\.com/[^\s]*',
            r'https://teams\.microsoft\.com/[^\s]*',
            r'https://[^\s]*webex\.com/[^\s]*',
        ]
        
        for pattern in link_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                notes.append(f"🔗 Meeting link: {match}")
        
        # Extract test/assessment links
        test_link_patterns = [
            r'https://[^\s]*hackerrank\.com/[^\s]*',
            r'https://[^\s]*codility\.com/[^\s]*',
            r'https://[^\s]*hirepro\.com/[^\s]*',
            r'https://[^\s]*amcat\.com/[^\s]*',
            r'https://[^\s]*mettl\.com/[^\s]*',
        ]
        
        for pattern in test_link_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                notes.append(f"🎯 Test link: {match}")
        
        # Extract phone numbers
        phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
        phones = re.findall(phone_pattern, text)
        if phones:
            notes.append(f"📞 Phone: {phones[0]}")
        
        # Extract venue information
        venue_keywords = ['venue', 'room', 'hall', 'block', 'location']
        for keyword in venue_keywords:
            pattern = rf'{keyword}[:\s]+([A-Z0-9][^\n,.]+)'
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                notes.append(f"📍 Venue: {matches[0].strip()}")
                break
        
        # Add event type specific notes
        if event_type == 'campus_notice':
            notes.append("📋 New application available - Check eligibility and apply!")
        elif event_type == 'shortlisting':
            notes.append("🎉 You've been shortlisted - Prepare for next round!")
        elif event_type == 'venue_timing':
            notes.append("⏰ Note the venue and reporting time carefully")
        elif event_type == 'online_assessment':
            notes.append("💻 Prepare for online coding/assessment")
        elif event_type == 'incampus_assessment':
            notes.append("📝 In-campus test - Be on time!")
        elif event_type == 'interview':
            notes.append("� Review resume and prepare for interview")
        elif event_type == 'deadline':
            notes.append("⚠️ Important deadline - don't miss!")
        elif event_type == 'offer':
            notes.append("🎊 Congratulations on the offer!")
        
        return '\n'.join(notes) if notes else ''
