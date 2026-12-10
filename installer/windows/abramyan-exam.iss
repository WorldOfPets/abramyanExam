#define MyAppName "Abramyan Exam"
#define MyAppVersion "1.7.1"
#define MyAppPublisher "abramyanExam"
#define MyAppExeName "abramyan-exam.exe"

[Setup]
AppId={{8F4C2A10-5B7E-4F1D-9A63-2C7E1B9D4A55}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\AbramyanExam
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\release
OutputBaseFilename=abramyan-exam-windows-x86_64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupLogging=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Ярлыки:"; Flags: unchecked

[Files]
Source: "..\..\release\abramyan-exam-windows-x86_64.exe"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion
Source: "..\..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\release\README.md"; DestDir: "{app}"; DestName: "README-USER.md"; Flags: ignoreversion
Source: "..\..\installer\THIRD-PARTY.md"; DestDir: "{app}\LICENSES"; Flags: ignoreversion
Source: "..\..\app\static\vendor\codemirror\LICENSE"; DestDir: "{app}\LICENSES"; DestName: "CodeMirror.txt"; Flags: ignoreversion
Source: "..\..\installer\LICENSES\PyMiniRacer.txt"; DestDir: "{app}\LICENSES"; Flags: ignoreversion
Source: "..\..\installer\LICENSES\V8.txt"; DestDir: "{app}\LICENSES"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить экзамен"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\exam-data"
