Unicode true
Name "oncord"
OutFile "oncord-setup.exe"
InstallDir "$LOCALAPPDATA\oncord\app"
InstallDirRegKey HKCU "Software\oncord" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\oncord.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Start Discord with oncord"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "oncord"
  SetOutPath "$INSTDIR"
  File "oncord.exe"
  File "oncord-proxy.exe"
  File "oncord-inject.exe"
  File "oncord.dll"
  File "app.ico"
  WriteRegStr HKCU "Software\oncord" "InstallDir" "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\oncord.lnk" "$INSTDIR\oncord.exe" "" "$INSTDIR\app.ico"
  CreateShortcut "$DESKTOP\oncord.lnk" "$INSTDIR\oncord.exe" "" "$INSTDIR\app.ico"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "DisplayName" "oncord"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "Publisher" "orqz"
SectionEnd

Section "Uninstall"
  ExecWait '"$INSTDIR\oncord.exe" stop'
  Delete "$INSTDIR\oncord.exe"
  Delete "$INSTDIR\oncord-proxy.exe"
  Delete "$INSTDIR\oncord-inject.exe"
  Delete "$INSTDIR\oncord.dll"
  Delete "$INSTDIR\app.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\oncord.lnk"
  Delete "$DESKTOP\oncord.lnk"
  DeleteRegKey HKCU "Software\oncord"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord"
SectionEnd
