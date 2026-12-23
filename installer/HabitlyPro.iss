; Inno Setup 6 script: installs Habitly Pro native PySide6 desktop app onto Windows.
[Setup]
AppId={{7B2E4C91-3A8D-4F1E-9E2B-5C8F1A0D4E92}
AppName=Habitly Pro
AppVersion=1.2.1
AppPublisher=Habitly Pro
DefaultDirName={localappdata}\Programs\HabitlyPro
DefaultGroupName=Habitly Pro
OutputDir=..\releases\v1.2.1
OutputBaseFilename=Habitly-Pro-v1.2.1-Setup
SetupIconFile=..\assets\habitly.ico
UninstallDisplayIcon={app}\HabitlyPro.exe
Compression=lzma2/max
SolidCompression=yes
PrivilegesRequired=lowest
WizardStyle=modern
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=yes
CloseApplications=yes
AppMutex=Global\HabitlyPro_Native_v1_Mutex,Global\HabitlyPro_Desktop_v1_Mutex

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional shortcuts:"
Name: "startup"; Description: "Start Habitly Pro automatically when Windows starts (minimized to tray)"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\Habitly-Pro-v1.2.1.exe"; DestDir: "{app}"; DestName: "HabitlyPro.exe"; Flags: ignoreversion

[Icons]
Name: "{group}\Habitly Pro"; Filename: "{app}\HabitlyPro.exe"
Name: "{group}\Uninstall Habitly Pro"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Habitly Pro"; Filename: "{app}\HabitlyPro.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "HabitlyPro"; ValueData: """{app}\HabitlyPro.exe"" --minimized"; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\HabitlyPro.exe"; Description: "Launch Habitly Pro"; Flags: nowait postinstall skipifsilent
