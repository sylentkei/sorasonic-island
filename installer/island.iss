; Inno-Setup-Skript für Island. Wird von build.py aufgerufen.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F3C2A4E-6B1D-4E7A-9C55-1D2E3F4A5B6C}
AppName=Island
AppVersion={#AppVersion}
AppVerName=Island {#AppVersion}
AppPublisher=Island
DefaultDirName={localappdata}\Programs\Island
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Island-Setup-{#AppVersion}
SetupIconFile=..\assets\island.ico
UninstallDisplayIcon={app}\Island.exe
UninstallDisplayName=Island
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.Autostart=Island mit Windows starten
en.Autostart=Start Island with Windows
de.Extras=Zusätzlich:
en.Extras=Additional options:
de.LaunchNow=Island jetzt starten
en.LaunchNow=Launch Island now

[Tasks]
Name: "autostart"; Description: "{cm:Autostart}"; GroupDescription: "{cm:Extras}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Island\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; alte Programmdateien bei Updates entfernen (Einstellungen in %APPDATA%\Island bleiben)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Island"; Filename: "{app}\Island.exe"
Name: "{autodesktop}\Island"; Filename: "{app}\Island.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Island"; ValueData: """{app}\Island.exe"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Island.exe"; Description: "{cm:LaunchNow}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; erst sauber beenden (gibt den reservierten Bildschirmstreifen frei) und aufräumen, dann zur Sicherheit hart beenden
Filename: "{app}\Island.exe"; Parameters: "--uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "CleanupIsland"
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im Island.exe"; Flags: runhidden; RunOnceId: "KillIsland"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { laufendes Island vor dem Update sauber beenden, notfalls hart }
  Exec(ExpandConstant('{sys}\curl.exe'), '-s -m 2 -o NUL -X POST -H "Content-Type: application/json" -d {} http://127.0.0.1:7777/ui/quit',
       '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(1500);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/f /im Island.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
