[Setup]
AppId={#Product}
AppName={#Product}
AppVersion={#ReleaseVersion}
AppMutex=Local\{#Product}Running
DefaultDirName={localappdata}\Programs\{#Product}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#Product}.exe
Compression=lzma2
SolidCompression=yes
CloseApplications=yes

[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userdesktop}\{#Product}"; Filename: "{app}\{#Product}.exe"
Name: "{userprograms}\{#Product}"; Filename: "{app}\{#Product}.exe"

[Run]
Filename: "{app}\{#Product}.exe"; Description: "Start {#Product}"; Flags: postinstall nowait skipifsilent
