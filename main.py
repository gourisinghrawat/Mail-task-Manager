"""
TaskManager - Main Entry Point

Automatically organize interview, test, and deadline emails into Google Tasks.
Uses only free tools - no paid APIs required.
"""

import os
import sys
import logging
import argparse
from datetime import datetime
from colorama import init, Fore, Style

from gmail_agent import GmailAgent
from task_agent import TaskAgent
from event_parser import EventParser
from attachment_checker import AttachmentChecker
from campus_notice_parser import CampusNoticeParser
from utils import load_processed_emails, save_processed_emails, setup_logging

# Initialize colorama for colored terminal output
init(autoreset=True)


def process_campus_notice(email: dict, gmail_agent, campus_parser, task_agent, processed_emails: set) -> int:
    """
    Process a Campus Notice email and create a task with parsed information.
    
    Args:
        email: Email dictionary
        gmail_agent: GmailAgent instance
        campus_parser: CampusNoticeParser instance
        task_agent: TaskAgent instance
        processed_emails: Set of processed email IDs
        
    Returns:
        Number of tasks created (0 or 1)
    """
    logger = logging.getLogger(__name__)
    
    try:
        # Check for .docx or .pdf attachment
        attachments = email.get('attachments', [])
        
        # Log all attachments for debugging
        if attachments:
            logger.debug(f"Campus Notice has {len(attachments)} attachment(s):")
            for att in attachments:
                logger.debug(f"  - {att.get('filename', 'unknown')}")
        
        docx_attachments = [att for att in attachments 
                           if att.get('filename', '').lower().endswith(('.docx', '.doc'))]
        
        if not docx_attachments:
            logger.info(f"No .docx attachment found in Campus Notice email. Found: {[att.get('filename', '') for att in attachments]}")
            print(f"{Fore.YELLOW}⚠️  Campus Notice without .docx - {email['subject'][:60]}{Style.RESET_ALL}")
            
            # Still create a basic task without parsed data
            logger.info("Creating basic campus notice task without parsing")
            title = f"📋 {email['subject']}"
            notes = "📋 CAMPUS PLACEMENT NOTICE\n\n⚠️ No .docx attachment found for automatic parsing.\nPlease check the email for details.\n\n⚡ ACTION REQUIRED:\n   1. Review the notice manually\n   2. Note down important details\n   3. Fill any required forms"
            
            task = task_agent.create_task(
                title=title,
                due_date=None,
                notes=notes,
                email_link=email.get('link', '')
            )
            
            if task:
                print(f"{Fore.CYAN}📋 Created basic campus notice task{Style.RESET_ALL}")
                processed_emails.add(email['id'])
                return 1
            else:
                processed_emails.add(email['id'])
                return 0
        
        # Download and parse the first .docx attachment
        attachment = docx_attachments[0]
        filename = attachment.get('filename', 'campus_notice.docx')
        
        logger.info(f"Downloading campus notice: {filename}")
        attachment_data = gmail_agent.download_attachment(
            email['id'],
            attachment['attachmentId'],
            filename
        )
        
        if not attachment_data:
            logger.warning(f"Failed to download {filename}")
            processed_emails.add(email['id'])
            return 0
        
        # Parse the notice
        notice_data = campus_parser.parse_notice(attachment_data, filename)
        
        if not notice_data:
            logger.warning("Failed to parse campus notice")
            processed_emails.add(email['id'])
            return 0
        
        # Build task title and notes
        title = f"📋 {email['subject']}"
        notes = campus_parser.format_notice_info(notice_data)
        
        # Use deadline from parsed notice, or default to 3 days from now
        due_date = notice_data.get('deadline')
        
        # Create task
        print(f"{Fore.CYAN}📋 NEW CAMPUS NOTICE - {email['subject']}{Style.RESET_ALL}")
        
        task = task_agent.create_task(
            title=title,
            due_date=due_date,
            notes=notes,
            email_link=email.get('link', '')
        )
        
        if task:
            print(f"{Fore.GREEN}✅ Created Campus Notice task{Style.RESET_ALL}")
            if due_date:
                print(f"   ⏰ Deadline: {due_date.strftime('%d %b %Y, %I:%M %p')}")
            if notice_data.get('form_links'):
                print(f"   📝 {len(notice_data['form_links'])} form(s) to fill")
            
            processed_emails.add(email['id'])
            return 1
        else:
            logger.warning("Failed to create task for campus notice")
            return 0
            
    except Exception as e:
        logger.error(f"Error processing campus notice: {e}")
        return 0


def main():
    """Main function to orchestrate the email sync process."""
    parser = argparse.ArgumentParser(
        description='TaskManager - Sync career emails to Google Tasks'
    )
    parser.add_argument(
        '--sync',
        action='store_true',
        help='Run the email sync process'
    )
    parser.add_argument(
        '--max-emails',
        type=int,
        default=50,
        help='Maximum number of emails to process (default: 50)'
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug logging'
    )
    
    args = parser.parse_args()
    
    # Setup logging
    logger = setup_logging(debug=args.debug)
    
    print(f"\n{Fore.CYAN}{'='*60}")
    print(f"{Fore.CYAN}🧠 TaskManager")
    print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}\n")
    
    if not args.sync:
        parser.print_help()
        return
    
    try:
        # Initialize agents
        logger.info("Initializing Gmail agent...")
        gmail = GmailAgent()
        
        logger.info("Initializing Task agent...")
        task_agent = TaskAgent()
        
        logger.info("Initializing Event parser...")
        parser_instance = EventParser()
        
        logger.info("Initializing Attachment checker...")
        attachment_checker = AttachmentChecker(gmail_agent=gmail)
        
        logger.info("Initializing Campus Notice parser...")
        campus_parser = CampusNoticeParser()
        
        # Load processed emails to avoid duplicates
        processed_emails = load_processed_emails()
        logger.info(f"Loaded {len(processed_emails)} previously processed emails")
        
        # Fetch emails
        print(f"{Fore.YELLOW}📬 Fetching emails...{Style.RESET_ALL}")
        emails = gmail.fetch_career_emails(max_results=args.max_emails)
        logger.info(f"Fetched {len(emails)} emails")
        
        if not emails:
            print(f"{Fore.GREEN}✅ No new emails found{Style.RESET_ALL}")
            return
        
        # Filter out already processed emails
        new_emails = [e for e in emails if e['id'] not in processed_emails]
        logger.info(f"Found {len(new_emails)} new emails to process")
        
        if not new_emails:
            print(f"{Fore.GREEN}✅ All emails already processed{Style.RESET_ALL}")
            return
        
        # Process emails
        print(f"\n{Fore.YELLOW}🧩 Processing {len(new_emails)} new emails...{Style.RESET_ALL}\n")
        
        tasks_created = 0
        for email in new_emails:
            try:
                subject = email.get('subject', '').lower()
                body = email.get('body', '').lower()
                
                # Check if this is a Campus Notice email
                is_campus_notice = any(keyword in subject or keyword in body 
                                      for keyword in ['campus notice', 'campus placement notice', 
                                                      'new application', 'placement notice'])
                
                if is_campus_notice:
                    # Handle Campus Notice email
                    logger.info(f"Processing Campus Notice: {email['subject'][:50]}")
                    tasks_created += process_campus_notice(
                        email, gmail, campus_parser, task_agent, processed_emails
                    )
                    continue
                
                # Handle regular shortlist emails (existing logic)
                # Check if email has any attachments
                if not email.get('attachments'):
                    # No attachments - skip this email (we only want emails with shortlists)
                    logger.debug(f"Email has no attachments, skipping: {email['subject'][:50]}")
                    processed_emails.add(email['id'])
                    continue
                
                # Check attachments for student information
                attachment_result = {'found': False}
                has_shortlist_attachment = False
                
                # Check if any attachment looks like a shortlist
                attachment_names = [att.get('filename', '').lower() for att in email['attachments']]
                has_shortlist_attachment = any(
                    keyword in name 
                    for name in attachment_names 
                    for keyword in ['short', 'list', 'eligible', 'selected', 'qualified', 'xlsx', 'xls', 'csv']
                )
                
                if has_shortlist_attachment:
                    logger.debug(f"Email has {len(email['attachments'])} attachment(s) that look like shortlists, checking...")
                    attachment_result = attachment_checker.check_attachments_for_student(email)
                
                # Only create task if student is found in the shortlist
                if not attachment_result['found']:
                    logger.info(f"Student not found in shortlist. Skipping task creation for: {email['subject'][:50]}")
                    print(f"{Fore.YELLOW}⚠️  Not shortlisted - {email['subject'][:60]}{Style.RESET_ALL}")
                    processed_emails.add(email['id'])
                    continue
                
                # Student found in shortlist! Create task
                # Parse email content
                event_data = parser_instance.parse_email(email)
                
                if event_data:
                    # Add attachment check result to notes
                    attachment_message = attachment_checker.format_result_message(attachment_result)
                    if attachment_message:
                        event_data['notes'] = f"{attachment_message}\n\n{event_data.get('notes', '')}"
                    
                    # Mark with star since student is shortlisted
                    event_data['title'] = f"⭐ {event_data['title']}"
                    print(f"{Fore.GREEN}🎉 YOU'RE SHORTLISTED! - {event_data['title']}{Style.RESET_ALL}")
                    
                    # Create task
                    task = task_agent.create_task(
                        title=event_data['title'],
                        due_date=event_data.get('due_date'),
                        notes=event_data.get('notes', ''),
                        email_link=email.get('link', '')
                    )
                    
                    if task:
                        tasks_created += 1
                        print(f"{Fore.GREEN}✅ Created task: {event_data['title']}{Style.RESET_ALL}")
                        if event_data.get('due_date'):
                            print(f"   📅 Due: {event_data['due_date']}")
                        
                        # Mark as processed
                        processed_emails.add(email['id'])
                    else:
                        logger.warning(f"Failed to create task for email: {email['id']}")
                else:
                    logger.debug(f"No event data extracted from email: {email['id']}")
                    # Still mark as processed to avoid re-processing
                    processed_emails.add(email['id'])
                    
            except Exception as e:
                logger.error(f"Error processing email {email['id']}: {str(e)}")
                continue
        
        # Save processed emails
        save_processed_emails(processed_emails)
        
        # Summary
        print(f"\n{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}✅ Sync complete!{Style.RESET_ALL}")
        print(f"{Fore.CYAN}📊 Summary:{Style.RESET_ALL}")
        print(f"   • Emails fetched: {len(emails)}")
        print(f"   • New emails: {len(new_emails)}")
        print(f"   • Tasks created: {tasks_created}")
        print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}\n")
        
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}⚠️  Sync interrupted by user{Style.RESET_ALL}")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}", exc_info=True)
        print(f"\n{Fore.RED}❌ Error: {str(e)}{Style.RESET_ALL}")
        sys.exit(1)


if __name__ == "__main__":
    main()
