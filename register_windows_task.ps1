# Optional: Register FresherRadar IN 12-hour scraper in Windows Task Scheduler
# Runs daily at 11:00 AM and 11:00 PM local time (IST) even if the app window is closed.
$python = "C:\Users\venka\Desktop\fresher-radar\backend\.venv\Scripts\python.exe"
$script = "import asyncio; from app.services.scheduler import execute_scheduled_scrape; asyncio.run(execute_scheduled_scrape())"
$action = New-ScheduledTaskAction -Execute $python -Argument "-c `"$script`"" -WorkingDirectory "C:\Users\venka\Desktop\fresher-radar\backend"
$triggerAM = New-ScheduledTaskTrigger -Daily -At 11:00AM
$triggerPM = New-ScheduledTaskTrigger -Daily -At 11:00PM
Register-ScheduledTask -TaskName "FresherRadarIN_12HrScrape" -Action $action -Trigger @($triggerAM, $triggerPM) -Description "Runs FresherRadar IN IT & Non-IT job scraper daily at 11 AM & 11 PM IST" -Force
Write-Host "Registered Windows Task 'FresherRadarIN_12HrScrape' for 11:00 AM & 11:00 PM daily!"
