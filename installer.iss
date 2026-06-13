; Inno Setup script for EZCAD Auto Layout.
; Build the green folder first (build.ps1), then compile:
;     iscc installer.iss
; Output: release\EzcadAutoLayout-Setup-v0.1.0.exe
;
; Per-user install (no admin/UAC): installs under %LocalAppData%\Programs,
; which is writable, so the app keeps its config next to the .exe.

#define MyAppName "EZCAD Auto Layout"
#define MyAppVersion "0.1.0"
#define MyAppExeName "EzcadAutoLayout.exe"

[Setup]
AppId={{B7E9F3A1-2C4D-4E6F-8A1B-9C0D1E2F3A4B}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=EZCAD Auto Layout
DefaultDirName={autopf}\EzcadAutoLayout
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=release
OutputBaseFilename=EzcadAutoLayout-Setup-v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\EzcadAutoLayout\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Remove the runtime-created config folder so uninstall leaves nothing behind.
Type: filesandordirs; Name: "{app}\config"
