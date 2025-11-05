"""
Gmail Agent - Handles Gmail API connection and email fetching

Uses Google Gmail API (free) to fetch emails matching career-related keywords.
"""

import os
import base64
import logging
from typing import List, Dict, Optional
from datetime import datetime, timedelta

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

logger = logging.getLogger(__name__)


class GmailAgent:
    """Agent for interacting with Gmail API."""
    
    def __init__(self, credentials_path: str = 'config/credentials.json', 
                 token_path: str = 'config/token.json'):
        """
        Initialize Gmail agent.
        
        Args:
            credentials_path: Path to Google OAuth credentials file
            token_path: Path to store/load authentication token
        """
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.service = self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Gmail API using OAuth2."""
        creds = None
        
        # Load existing token if available
        if os.path.exists(self.token_path):
            logger.debug(f"Loading existing token from {self.token_path}")
            creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)
        
        # If no valid credentials, authenticate
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("Refreshing expired credentials...")
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_path):
                    raise FileNotFoundError(
                        f"Credentials file not found at {self.credentials_path}\n"
                        "Please download credentials.json from Google Cloud Console and "
                        "place it in the config folder."
                    )
                
                logger.info("Starting OAuth2 authentication flow...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save credentials for future use
            logger.debug(f"Saving credentials to {self.token_path}")
            with open(self.token_path, 'w') as token:
                token.write(creds.to_json())
        
        logger.info("Successfully authenticated with Gmail API")
        return build('gmail', 'v1', credentials=creds)
    
    def fetch_career_emails(self, max_results: int = 50, 
                           days_back: int = 7) -> List[Dict]:
        """
        Fetch career-related emails (interviews, tests, deadlines).
        Specifically targets Thapar University placement emails.
        
        Args:
            max_results: Maximum number of emails to fetch
            days_back: How many days back to search (default: 1 for last 24 hours)
            
        Returns:
            List of email dictionaries with id, subject, snippet, date, etc.
        """
        try:
            # Build search query for Thapar placement emails
            # Target specific senders and placement-related keywords
            query_parts = [
                '(from:spr@thapar.edu OR from:CampusNotice2026@thapar.edu OR from:sprthapar2026@googlegroups.com)',
                'OR',
                'subject:("Campus Notice" OR "CAMPUS NOTICE" OR shortlist OR shortlisted OR venue OR timings OR '
                '"test link" OR "OA" OR "Online Assessment" OR "assessment" OR "interview" OR '
                '"HR round" OR "technical round" OR "incampus" OR "in-campus" OR deadline OR '
                '"last date" OR "apply" OR "registration" OR offer OR selected)',
                f'newer_than:{days_back}d',
                'is:unread OR is:read'  # Get both read and unread
            ]
            query = ' '.join(query_parts)
            
            logger.info(f"Searching emails with query: {query}")
            
            # Call Gmail API
            results = self.service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()
            
            messages = results.get('messages', [])
            
            if not messages:
                logger.info("No messages found matching criteria")
                return []
            
            logger.info(f"Found {len(messages)} messages, fetching details...")
            
            # Fetch full details for each message
            emails = []
            for msg in messages:
                try:
                    email_data = self._fetch_email_details(msg['id'])
                    if email_data:
                        emails.append(email_data)
                except Exception as e:
                    logger.error(f"Error fetching details for message {msg['id']}: {e}")
                    continue
            
            logger.info(f"Successfully fetched {len(emails)} emails")
            return emails
            
        except HttpError as error:
            logger.error(f"Gmail API error: {error}")
            raise
    
    def _fetch_email_details(self, msg_id: str) -> Optional[Dict]:
        """
        Fetch detailed information for a specific email.
        
        Args:
            msg_id: Gmail message ID
            
        Returns:
            Dictionary with email details
        """
        try:
            message = self.service.users().messages().get(
                userId='me',
                id=msg_id,
                format='full'
            ).execute()
            
            headers = message.get('payload', {}).get('headers', [])
            
            # Extract important headers
            subject = self._get_header(headers, 'Subject')
            from_email = self._get_header(headers, 'From')
            date_str = self._get_header(headers, 'Date')
            
            # Get email body
            body = self._get_email_body(message)
            
            # Get snippet (preview text)
            snippet = message.get('snippet', '')
            
            # Get attachments
            attachments = self._get_attachments(message)
            
            # Generate Gmail web link
            link = f"https://mail.google.com/mail/u/0/#inbox/{msg_id}"
            
            email_data = {
                'id': msg_id,
                'subject': subject or 'No Subject',
                'from': from_email or 'Unknown',
                'date': date_str or '',
                'snippet': snippet,
                'body': body,
                'link': link,
                'labels': message.get('labelIds', []),
                'attachments': attachments
            }
            
            logger.debug(f"Fetched email: {subject[:50]}...")
            return email_data
            
        except HttpError as error:
            logger.error(f"Error fetching message {msg_id}: {error}")
            return None
    
    def _get_header(self, headers: List[Dict], name: str) -> Optional[str]:
        """Extract specific header value from email headers."""
        for header in headers:
            if header.get('name', '').lower() == name.lower():
                return header.get('value')
        return None
    
    def _get_email_body(self, message: Dict) -> str:
        """Extract email body text from message payload."""
        try:
            payload = message.get('payload', {})
            
            # Try to get plain text body
            if 'parts' in payload:
                for part in payload['parts']:
                    if part.get('mimeType') == 'text/plain':
                        data = part.get('body', {}).get('data', '')
                        if data:
                            return base64.urlsafe_b64decode(data).decode('utf-8')
                    # Recursively check nested parts
                    elif 'parts' in part:
                        for subpart in part['parts']:
                            if subpart.get('mimeType') == 'text/plain':
                                data = subpart.get('body', {}).get('data', '')
                                if data:
                                    return base64.urlsafe_b64decode(data).decode('utf-8')
            
            # Fallback to body data if no parts
            body_data = payload.get('body', {}).get('data', '')
            if body_data:
                return base64.urlsafe_b64decode(body_data).decode('utf-8')
            
            return ""
            
        except Exception as e:
            logger.error(f"Error extracting email body: {e}")
            return ""
    
    def _get_attachments(self, message: Dict) -> List[Dict]:
        """
        Extract attachment information from message.
        
        Returns:
            List of attachment dictionaries with filename, mimeType, and attachmentId
        """
        attachments = []
        
        try:
            payload = message.get('payload', {})
            
            # Check parts for attachments
            if 'parts' in payload:
                for part in payload['parts']:
                    self._extract_attachment_from_part(part, attachments)
            
            return attachments
            
        except Exception as e:
            logger.error(f"Error extracting attachments: {e}")
            return []
    
    def _extract_attachment_from_part(self, part: Dict, attachments: List[Dict]) -> None:
        """Recursively extract attachments from message parts."""
        # Check if this part has a filename (is an attachment)
        filename = part.get('filename', '')
        
        if filename:
            attachment_id = part.get('body', {}).get('attachmentId')
            mime_type = part.get('mimeType', '')
            size = part.get('body', {}).get('size', 0)
            
            # Only track Excel files and common document formats
            if any(ext in filename.lower() for ext in ['.xlsx', '.xls', '.csv', '.pdf']):
                attachments.append({
                    'filename': filename,
                    'mimeType': mime_type,
                    'attachmentId': attachment_id,
                    'size': size
                })
                logger.debug(f"Found attachment: {filename} ({mime_type})")
        
        # Recursively check nested parts
        if 'parts' in part:
            for subpart in part['parts']:
                self._extract_attachment_from_part(subpart, attachments)
    
    def download_attachment(self, msg_id: str, attachment_id: str, filename: str) -> Optional[bytes]:
        """
        Download an attachment from an email.
        
        Args:
            msg_id: Gmail message ID
            attachment_id: Attachment ID
            filename: Filename for logging
            
        Returns:
            Attachment data as bytes, or None if failed
        """
        try:
            logger.info(f"Downloading attachment: {filename}")
            
            attachment = self.service.users().messages().attachments().get(
                userId='me',
                messageId=msg_id,
                id=attachment_id
            ).execute()
            
            data = attachment.get('data')
            if data:
                file_data = base64.urlsafe_b64decode(data)
                logger.debug(f"Downloaded {len(file_data)} bytes")
                return file_data
            
            return None
            
        except HttpError as error:
            logger.error(f"Error downloading attachment {filename}: {error}")
            return None
    
    def mark_as_read(self, msg_id: str) -> bool:
        """
        Mark an email as read.
        
        Args:
            msg_id: Gmail message ID
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.service.users().messages().modify(
                userId='me',
                id=msg_id,
                body={'removeLabelIds': ['UNREAD']}
            ).execute()
            logger.debug(f"Marked email {msg_id} as read")
            return True
        except HttpError as error:
            logger.error(f"Error marking email as read: {error}")
            return False
