"""
Task Agent - Handles Google Tasks API and event creation

Uses Google Tasks API (free) to create and manage tasks.
"""

import os
import logging
from typing import Optional, Dict
from datetime import datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Google Tasks API scopes
SCOPES = ['https://www.googleapis.com/auth/tasks']

logger = logging.getLogger(__name__)


class TaskAgent:
    """Agent for interacting with Google Tasks API."""
    
    def __init__(self, credentials_path: str = 'config/credentials.json',
                 token_path: str = 'config/token_tasks.json',
                 task_list_name: str = 'TaskManager'):
        """
        Initialize Task agent.
        
        Args:
            credentials_path: Path to Google OAuth credentials file
            token_path: Path to store/load authentication token
            task_list_name: Name of the task list to use
        """
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.task_list_name = task_list_name
        self.service = self._authenticate()
        self.task_list_id = self._get_or_create_task_list()
    
    def _authenticate(self):
        """Authenticate with Google Tasks API using OAuth2."""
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
                        "Please download credentials.json from Google Cloud Console."
                    )
                
                logger.info("Starting OAuth2 authentication flow for Tasks API...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save credentials for future use
            logger.debug(f"Saving credentials to {self.token_path}")
            with open(self.token_path, 'w') as token:
                token.write(creds.to_json())
        
        logger.info("Successfully authenticated with Google Tasks API")
        return build('tasks', 'v1', credentials=creds)
    
    def _get_or_create_task_list(self) -> str:
        """
        Get or create the task list for TaskManager.
        
        Returns:
            Task list ID
        """
        try:
            # Get all task lists
            results = self.service.tasklists().list().execute()
            task_lists = results.get('items', [])
            
            # Check if our task list already exists
            for tl in task_lists:
                if tl['title'] == self.task_list_name:
                    logger.info(f"Found existing task list: {self.task_list_name}")
                    return tl['id']
            
            # Create new task list if not found
            logger.info(f"Creating new task list: {self.task_list_name}")
            new_list = self.service.tasklists().insert(
                body={'title': self.task_list_name}
            ).execute()
            
            return new_list['id']
            
        except HttpError as error:
            logger.error(f"Error getting/creating task list: {error}")
            # Fallback to default task list
            logger.warning("Falling back to default task list")
            return '@default'
    
    def create_task(self, title: str, due_date: Optional[datetime] = None,
                   notes: str = '', email_link: str = '') -> Optional[Dict]:
        """
        Create a new task in Google Tasks.
        
        Args:
            title: Task title
            due_date: Due date for the task
            notes: Additional notes/description
            email_link: Link to the original email
            
        Returns:
            Created task object or None if failed
        """
        try:
            # Build task body
            task_body = {
                'title': title,
            }
            
            # Add due date if provided (must be RFC3339 format)
            if due_date:
                # Google Tasks expects date in RFC3339 format
                # Format: YYYY-MM-DDTHH:MM:SS.000Z
                task_body['due'] = due_date.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            
            # Add notes with email link
            if notes or email_link:
                note_parts = []
                if notes:
                    note_parts.append(notes)
                if email_link:
                    note_parts.append(f"\n📧 Email: {email_link}")
                task_body['notes'] = '\n'.join(note_parts)
            
            # Create the task
            logger.debug(f"Creating task: {title}")
            task = self.service.tasks().insert(
                tasklist=self.task_list_id,
                body=task_body
            ).execute()
            
            logger.info(f"Created task: {title}")
            return task
            
        except HttpError as error:
            logger.error(f"Error creating task: {error}")
            return None
    
    def list_tasks(self, max_results: int = 100, 
                  show_completed: bool = False) -> list:
        """
        List tasks from the TaskManager task list.
        
        Args:
            max_results: Maximum number of tasks to return
            show_completed: Include completed tasks
            
        Returns:
            List of tasks
        """
        try:
            results = self.service.tasks().list(
                tasklist=self.task_list_id,
                maxResults=max_results,
                showCompleted=show_completed
            ).execute()
            
            tasks = results.get('items', [])
            logger.info(f"Found {len(tasks)} tasks")
            return tasks
            
        except HttpError as error:
            logger.error(f"Error listing tasks: {error}")
            return []
    
    def update_task(self, task_id: str, **kwargs) -> Optional[Dict]:
        """
        Update an existing task.
        
        Args:
            task_id: ID of the task to update
            **kwargs: Fields to update (title, notes, due, status)
            
        Returns:
            Updated task object or None if failed
        """
        try:
            # Get current task
            task = self.service.tasks().get(
                tasklist=self.task_list_id,
                task=task_id
            ).execute()
            
            # Update fields
            for key, value in kwargs.items():
                task[key] = value
            
            # Update the task
            updated_task = self.service.tasks().update(
                tasklist=self.task_list_id,
                task=task_id,
                body=task
            ).execute()
            
            logger.info(f"Updated task: {task_id}")
            return updated_task
            
        except HttpError as error:
            logger.error(f"Error updating task: {error}")
            return None
    
    def delete_task(self, task_id: str) -> bool:
        """
        Delete a task.
        
        Args:
            task_id: ID of the task to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.service.tasks().delete(
                tasklist=self.task_list_id,
                task=task_id
            ).execute()
            
            logger.info(f"Deleted task: {task_id}")
            return True
            
        except HttpError as error:
            logger.error(f"Error deleting task: {error}")
            return False
    
    def mark_complete(self, task_id: str) -> Optional[Dict]:
        """
        Mark a task as completed.
        
        Args:
            task_id: ID of the task to complete
            
        Returns:
            Updated task object or None if failed
        """
        return self.update_task(task_id, status='completed')
