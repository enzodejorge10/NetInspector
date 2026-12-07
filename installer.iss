#define AppName "NetInspector"
#define AppVersion "1.0.0"
[Setup]
AppId={{1EBE74C4-7F54-4D7B-A18A-32F1FB64AA90}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\NetInspector
DefaultGroupName=NetInspector
OutputDir=dist
OutputBaseFilename=NetInspector-Setup
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
[Files]
Source: "dist\NetInspector-Portable\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs
[Icons]
Name: "{group}\NetInspector"; Filename: "{app}\NetInspector-Portable.exe"
Name: "{autodesktop}\NetInspector"; Filename: "{app}\NetInspector-Portable.exe"; Tasks: desktopicon
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"
