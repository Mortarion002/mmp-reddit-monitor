$pythonPath = "C:\Users\resoa\Videos\MMP_Reddit\.venv\Scripts\python.exe"
$workingDirectory = "C:\Users\resoa\Videos\MMP_Reddit"

$morningAction = New-ScheduledTaskAction `
    -Execute $pythonPath `
    -Argument "$workingDirectory\main.py" `
    -WorkingDirectory $workingDirectory
$morningTrigger = New-ScheduledTaskTrigger -Daily -At "09:00"
$morningSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask `
    -TaskName "MeetMyPaws_RedditDigest_AM" `
    -Action $morningAction `
    -Trigger $morningTrigger `
    -Settings $morningSettings `
    -Force

$eveningAction = New-ScheduledTaskAction `
    -Execute $pythonPath `
    -Argument "$workingDirectory\main.py" `
    -WorkingDirectory $workingDirectory
$eveningTrigger = New-ScheduledTaskTrigger -Daily -At "18:00"
$eveningSettings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask `
    -TaskName "MeetMyPaws_RedditDigest_PM" `
    -Action $eveningAction `
    -Trigger $eveningTrigger `
    -Settings $eveningSettings `
    -Force
