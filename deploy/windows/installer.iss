; Built by .github/workflows/windows.yml: iscc /DVersion=1.0.0 deploy\windows\installer.iss
#ifndef Version
  #define Version "0.0.0"
#endif
[Setup]
AppId={{7C2B6D0E-5A0D-4C39-9F0B-3B7C1C6E5D11}
AppName=Compta Winbooks
AppVersion={#Version}
AppPublisher=Compta Winbooks
DefaultDirName={localappdata}\Programs\Compta Winbooks
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\..\compta\logo.ico
UninstallDisplayIcon={app}\Compta Winbooks.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir=..\..\dist
OutputBaseFilename=ComptaWinbooks-Installer

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
fr.auto=Démarrer avec Windows, pour rester à jour avec Winbooks
nl.auto=Starten met Windows, om gelijk te lopen met Winbooks
en.auto=Start with Windows, to stay in step with Winbooks

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"
Name: "auto"; Description: "{cm:auto}"; Flags: unchecked

[Files]
Source: "..\..\dist\Compta Winbooks\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Compta Winbooks"; Filename: "{app}\Compta Winbooks.exe"
Name: "{autodesktop}\Compta Winbooks"; Filename: "{app}\Compta Winbooks.exe"; Tasks: desktopicon
Name: "{userstartup}\Compta Winbooks"; Filename: "{app}\Compta Winbooks.exe"; Parameters: "--hidden"; Tasks: auto

[Run]
Filename: "{app}\Compta Winbooks.exe"; Description: "{cm:LaunchProgram,Compta Winbooks}"; Flags: nowait postinstall skipifsilent
; an update asked in the program itself (compta/update.py) opens it again
Filename: "{app}\Compta Winbooks.exe"; Flags: nowait; Check: Relaunch

[UninstallRun]
Filename: "{app}\Compta Winbooks.exe"; Parameters: "--quit"; RunOnceId: "stop"

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer; Old: String;
begin
  Old := ExpandConstant('{app}\Compta Winbooks.exe');
  if FileExists(Old) then  { an update: the old version stops by itself first }
    Exec(Old, '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
