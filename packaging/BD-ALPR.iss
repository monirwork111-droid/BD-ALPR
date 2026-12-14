; BD-ALPR Windows setup EXE. The payload is the same PyInstaller build used by the MSI.

#ifndef AppVersion
  #error AppVersion must be supplied by the release workflow.
#endif

#define AppName "BD-ALPR"
#define AppPublisher "BD-ALPR Project"
#define AppExeName "BD-ALPR.exe"

[Setup]
AppId={{8B9F2E51-4D70-4A67-9C3B-8E4D9C3B4A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\BD-ALPR
DefaultGroupName=BD-ALPR
UninstallDisplayIcon={app}\{#AppExeName}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
OutputDir=..\dist\installer
OutputBaseFilename=BD-ALPR-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Files]
Source: "..\dist\app\BD-ALPR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\BD-ALPR"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\BD-ALPR"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch BD-ALPR"; Flags: postinstall nowait skipifsilent
