# Quick Start Guide - TaskManager

## Step-by-Step Setup (5 minutes)

### Step 1: Install Dependencies
Open PowerShell in this directory and run:
```powershell
pip install -r requirements.txt
```

### Step 2: Get Google Cloud Credentials

1. **Go to Google Cloud Console:**
   - Visit: https://console.cloud.google.com/
   - Sign in with your Google account

2. **Create a New Project:**
   - Click "Select a project" → "New Project"
   - Name it "TaskManager" or anything you like
   - Click "Create"

3. **Enable Required APIs:**
   - In the left menu, go to "APIs & Services" → "Library"
   - Search for "Gmail API" → Click it → Click "Enable"
   - Search for "Google Tasks API" → Click it → Click "Enable"

4. **Create OAuth Credentials:**
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth client ID"
   - If prompted, configure the consent screen:
     - Choose "External" → Click "Create"
     - Fill in app name (e.g., "TaskManager")
     - Add your email as developer contact
     - Click "Save and Continue" through the steps
   - Back to "Create OAuth client ID":
     - Application type: "Desktop app"
     - Name: "TaskManager Desktop"
     - Click "Create"
   - Click "Download JSON"
   - Save the downloaded file as `credentials.json` in the `config/` folder

### Step 3: First Run

Run the application:
```powershell
python main.py --sync
```

**What will happen:**
1. A browser window will open
2. You'll be asked to sign in to Google
3. Grant permissions to:
   - Read your Gmail messages
   - Manage your Google Tasks
4. The app will create `token.json` and `token_tasks.json` automatically
5. It will start syncing your emails!

### Step 4: Check Your Tasks

Open Google Tasks:
- Web: https://tasks.google.com/
- Mobile: Google Tasks app

You should see a new list called "TaskManager" with your career-related tasks!

---

## Troubleshooting

### Problem: "ModuleNotFoundError: No module named 'google'"
**Solution:** Install dependencies
```powershell
pip install -r requirements.txt
```

### Problem: "FileNotFoundError: credentials.json"
**Solution:** Make sure you:
1. Downloaded the credentials from Google Cloud Console
2. Renamed it to `credentials.json` (not `client_secret_xxx.json`)
3. Placed it in the `config/` folder

### Problem: "Access blocked: Authorization Error"
**Solution:** 
1. In Google Cloud Console, go to "OAuth consent screen"
2. Under "Test users", add your email address
3. Try authenticating again

### Problem: No emails found
**Solution:**
- Make sure you have career-related emails in your inbox
- Check emails from the last 7 days
- Keywords searched: interview, test, deadline, assessment, screening

---

## Next Steps

### Run Regularly
Create a scheduled task to run this daily or weekly:
```powershell
# Run every day at 9 AM
python main.py --sync
```

### Customize Email Search
Edit `gmail_agent.py` line 75 to change what emails are searched:
```python
'subject:(interview OR test OR deadline OR assessment OR screening OR '
'round OR offer OR technical OR HR OR coding OR assignment OR task)',
```

### View Logs
Check `logs/careersync_YYYYMMDD.log` for detailed information about what was processed.

---

## Privacy & Security

-  All processing happens locally on your computer
- No data is sent to third-party servers
- Your credentials are stored locally in the `config/` folder
- Google OAuth tokens are encrypted
- No paid APIs or external services used

**Keep your `config/` folder private!** Never commit it to Git.

---

## Need Help?

Check the main README.md for more detailed information and troubleshooting tips.

Happy task syncing!
