# Island-Meldung aus PowerShell – zum Kopieren in eigene Skripte.
#   .\melden.ps1 -Id backup -Titel "Backup läuft" -Wert "40%" -Fortschritt 40
#   .\melden.ps1 -Id backup -Titel "Backup fertig" -Icon check -Farbe "#39ff88" -Ttl 20 -Aufklappen
#   .\melden.ps1 -Id backup -Weg
param(
    [Parameter(Mandatory)] [string]$Id,
    [string]$Titel = "",
    [string]$Untertitel = "",
    [string]$Wert = "",
    [int]$Fortschritt = -1,
    [string]$Icon = "dot",
    [string]$Farbe = "#05d9e8",
    [int]$Ttl = 0,
    [switch]$Aufklappen,
    [switch]$Weg
)
$api = "http://127.0.0.1:7777/activity"
try {
    if ($Weg) { Invoke-RestMethod "$api/$Id" -Method Delete | Out-Null; return }
    $body = @{ id = $Id; title = $Titel; subtitle = $Untertitel; compact = $Wert; icon = $Icon; color = $Farbe;
               busy = ($Fortschritt -ge 0 -and $Fortschritt -lt 100); alert = [bool]$Aufklappen }
    if ($Fortschritt -ge 0) { $body.progress = $Fortschritt }
    if ($Ttl -gt 0) { $body.ttl = $Ttl }
    Invoke-RestMethod $api -Method Post -ContentType "application/json; charset=utf-8" `
        -Body ([Text.Encoding]::UTF8.GetBytes(($body | ConvertTo-Json -Compress))) | Out-Null
} catch { }   # Island läuft nicht? Egal – das eigene Skript soll deswegen nicht abbrechen.
