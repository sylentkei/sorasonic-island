@echo off
rem Island-Meldung aus einer .bat-Datei:   melden.bat backup "Backup fertig"
rem Ohne Island passiert einfach nichts.
set ID=%~1
set TITEL=%~2
"C:\Windows\System32\curl.exe" -s -m 2 -o NUL -X POST -H "Content-Type: application/json" ^
  --data "{\"id\":\"%ID%\",\"title\":\"%TITEL%\",\"icon\":\"check\",\"color\":\"#39ff88\",\"ttl\":20,\"alert\":true}" ^
  http://127.0.0.1:7777/activity
exit /b 0
