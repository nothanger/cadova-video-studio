[Setup]
AppId=CadovaVideoStudio
AppName=Cadova Video Studio
AppVersion=0.2.0
DefaultDirName={localappdata}\Programs\CadovaVideoStudio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=artifacts
OutputBaseFilename=Cadova-Video-Studio-0.2
Compression=lzma2
WizardStyle=modern
UninstallDisplayName=Cadova Video Studio

[Files]
Source: "dist\*"; DestDir: "{app}\dist"; Flags: recursesubdirs ignoreversion
Source: "*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "Start.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "Verify.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "*.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "docs\REMOTION-LICENSE.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Cadova Video Studio"; Filename: "{app}\Cadova.cmd"; WorkingDir: "{app}"
Name: "{autodesktop}\Cadova Video Studio"; Filename: "{app}\Cadova.cmd"; WorkingDir: "{app}"

[Run]
Filename: "{app}\Cadova.cmd"; WorkingDir: "{app}"; Description: "Lancer Cadova Video Studio"; Flags: postinstall nowait skipifsilent shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\__pycache__"
