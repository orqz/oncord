; SPDX-License-Identifier: GPL-3.0-or-later
Unicode true
Name "oncord"
!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef OUTFILE
  !define OUTFILE "oncord-setup.exe"
!endif
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\oncord\app"
InstallDirRegKey HKCU "Software\oncord" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\oncord.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Start Discord with oncord"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "oncord" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  ; an update (core/updater.py): the old proxy and launcher must let go of their files
  nsExec::Exec 'taskkill /F /IM oncord-proxy.exe'
  StrCpy $R9 0
  proxy_clear:
    Delete "$INSTDIR\oncord-proxy.exe"   ; the one-file proxy, up to v0.1.5
    RMDir /r "$INSTDIR\proxy"
    IfFileExists "$INSTDIR\oncord-proxy.exe" proxy_wait
    IfFileExists "$INSTDIR\proxy\*.*" proxy_wait proxy_done
  proxy_wait:
    IntOp $R9 $R9 + 1
    IntCmp $R9 50 proxy_done
    Sleep 100
    Goto proxy_clear
  proxy_done:
  File "VERSION"
  File "oncord.exe"
  File /r "proxy"
  File "oncord-inject.exe"
  File "oncord.dll"
  File "oncord-inject-arm64.exe"
  File "oncord-arm64.dll"
  File "app.ico"
  WriteRegStr HKCU "Software\oncord" "InstallDir" "$INSTDIR"
  CreateShortcut "$SMPROGRAMS\oncord.lnk" "$INSTDIR\oncord.exe" "" "$INSTDIR\app.ico"
  CreateShortcut "$DESKTOP\oncord.lnk" "$INSTDIR\oncord.exe" "" "$INSTDIR\app.ico"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "DisplayName" "oncord"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "DisplayIcon" "$INSTDIR\app.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "Publisher" "orqz"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord" "DisplayVersion" "${VERSION}"
  ; started by the launcher for an update: open Discord with oncord again
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RELAUNCH" $R1
  IfErrors +3 0
    System::Call 'kernel32::SetEnvironmentVariable(t "PYINSTALLER_RESET_ENVIRONMENT", t "1")'
    Exec '"$INSTDIR\oncord.exe"'
SectionEnd

Section "Open oncord when I start Discord" SecLauncher
  ${IfNot} ${Silent}
    nsExec::ExecToLog '"$INSTDIR\oncord.exe" inject'
  ${EndIf}
SectionEnd

; unticked on a reinstall: put Discord's shortcuts back
Section "-launcher off"
  ${IfNot} ${Silent}
  ${AndIfNot} ${SectionIsSelected} ${SecLauncher}
    nsExec::ExecToLog '"$INSTDIR\oncord.exe" uninject'
  ${EndIf}
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "oncord itself, with its own Start menu and desktop shortcut."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecLauncher} "Discord's own shortcuts and $\"Open Discord on startup$\" open Discord with oncord. Undo any time in oncord's settings, with 'oncord.exe uninject', or by uninstalling."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  ; put Discord's own shortcuts back first, while oncord.exe is still here
  nsExec::ExecToLog '"$INSTDIR\oncord.exe" uninject'
  ExecWait '"$INSTDIR\oncord.exe" stop'
  Delete "$INSTDIR\VERSION"
  Delete "$INSTDIR\oncord.exe"
  Delete "$INSTDIR\oncord-proxy.exe"
  RMDir /r "$INSTDIR\proxy"
  Delete "$INSTDIR\oncord-inject.exe"
  Delete "$INSTDIR\oncord.dll"
  Delete "$INSTDIR\oncord-inject-arm64.exe"
  Delete "$INSTDIR\oncord-arm64.dll"
  Delete "$INSTDIR\app.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\oncord.lnk"
  Delete "$DESKTOP\oncord.lnk"
  DeleteRegKey HKCU "Software\oncord"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord"
SectionEnd
