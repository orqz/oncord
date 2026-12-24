; SPDX-License-Identifier: GPL-3.0-or-later
; oncord installer for Windows (NSIS). It never modifies Discord's files; "Open oncord when I start
; Discord" repoints Discord's shortcuts at oncord.exe, and `oncord.exe uninject` or uninstalling
; puts them back (core/launcher.py).
Unicode true
Name "oncord"
!ifndef VERSION
  !define VERSION "0.0.0"
!endif
; One setup per proxy build: oncord-setup.exe (x64), and for Windows on ARM makensis
; /DOUTFILE=oncord-setup-arm64.exe with the ARM64 proxy in proxy\. Both carry both hook pairs.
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

; Discord keeps oncord.dll loaded, maybe with its window closed. Such a file can't be overwritten or
; deleted, but it can be renamed: the old files move to NAME.$Old.old, and move back if anything
; can't be replaced, so there is never a new version with old files. oncord.exe deletes what is
; left of them later (windows/oncord.py).
Var Old
Var Failed

!macro MoveAway ITEM
  ${If} $Failed = 0
  ${AndIf} ${FileExists} "$INSTDIR\${ITEM}"
    StrCpy $R9 0
    ${Do}   ; a program that is just closing: at most 5 s
      ClearErrors
      Rename "$INSTDIR\${ITEM}" "$INSTDIR\${ITEM}.$Old.old"
      ${IfNot} ${Errors}
        ${ExitDo}
      ${EndIf}
      IntOp $R9 $R9 + 1
      ${If} $R9 >= 50
        StrCpy $Failed 1
        ${ExitDo}
      ${EndIf}
      Sleep 100
    ${Loop}
  ${EndIf}
!macroend

!macro PutBack ITEM
  ${If} ${FileExists} "$INSTDIR\${ITEM}.$Old.old"
    Delete "$INSTDIR\${ITEM}"
    Rename "$INSTDIR\${ITEM}.$Old.old" "$INSTDIR\${ITEM}"
  ${EndIf}
!macroend

!macro DropOld ITEM
  Delete "$INSTDIR\${ITEM}.$Old.old"
!macroend

!macro EachFile STEP
  !insertmacro ${STEP} "VERSION"
  !insertmacro ${STEP} "oncord.exe"
  !insertmacro ${STEP} "oncord-inject.exe"
  !insertmacro ${STEP} "oncord.dll"
  !insertmacro ${STEP} "oncord-inject-arm64.exe"
  !insertmacro ${STEP} "oncord-arm64.dll"
!macroend

; started by the launcher for an update: open Discord with oncord again
Function Relaunch
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RELAUNCH" $R1
  ; The launcher that started us is a PyInstaller program too and has exited. Without this,
  ; oncord.exe inherits its settings and looks for its deleted temp folder: "Failed to load Python
  ; DLL".
  ${IfNot} ${Errors}
    System::Call 'kernel32::SetEnvironmentVariable(t "PYINSTALLER_RESET_ENVIRONMENT", t "1")'
    Exec '"$INSTDIR\oncord.exe"'
  ${EndIf}
FunctionEnd

Section "oncord" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite try   ; a file that can't be written sets the error flag
  install_again:
  ; an update (core/updater.py): the old proxy must let go of its files
  nsExec::Exec 'taskkill /F /IM oncord-proxy.exe'
  Pop $R9
  StrCpy $Failed 0
  StrCpy $Old 0
  ${Do}   ; a number that no leftover has
    IntOp $Old $Old + 1
  ${LoopWhile} ${FileExists} "$INSTDIR\*.$Old.old"
  !insertmacro EachFile MoveAway
  !insertmacro MoveAway "proxy"
  ${If} $Failed = 0
    ClearErrors
    File /r "proxy"
    File "oncord.exe"
    File "oncord-inject.exe"
    File "oncord.dll"
    File "oncord-inject-arm64.exe"
    File "oncord-arm64.dll"
    File "VERSION"
    ${If} ${Errors}
      StrCpy $Failed 1
    ${EndIf}
  ${EndIf}
  ${If} $Failed = 1
    !insertmacro EachFile PutBack
    ${If} ${FileExists} "$INSTDIR\proxy.$Old.old"
      RMDir /r "$INSTDIR\proxy"
      Rename "$INSTDIR\proxy.$Old.old" "$INSTDIR\proxy"
    ${EndIf}
    ReadEnvStr $R9 ONCORD_NO_DIALOG
    ${If} $R9 == ""   ; also in a silent update
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION|MB_TOPMOST "oncord couldn't be updated: Windows didn't let it replace its files.$\r$\n$\r$\nQuit Discord (right-click its tray icon, Quit Discord), then click Retry. Cancel keeps the version you have." IDRETRY install_again
    ${EndIf}
    Call Relaunch
    Abort
  ${EndIf}
  !insertmacro EachFile DropOld
  RMDir /r "$INSTDIR\proxy.$Old.old"
  Delete "$INSTDIR\oncord-proxy.exe"   ; the one-file proxy, up to v0.1.5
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
  Call Relaunch
SectionEnd

; Updates run silently and skip this: oncord.exe keeps whatever the user chose.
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

; one of core/paths.py's folders: under %VARIABLE% if that is set, else in the user's folder
!macro UserFolder OUT VARIABLE DEFAULT
  ReadEnvStr ${OUT} ${VARIABLE}
  ${If} ${OUT} == ""
    StrCpy ${OUT} "$PROFILE\${DEFAULT}"
  ${EndIf}
  StrCpy ${OUT} "${OUT}\oncord"
!macroend

; Settings go only if the user says so. What people made always stays: petpet's GIFs, the plugins they
; wrote, and launcher-backup, the shortcuts that uninject couldn't put back.
Section "Uninstall"
  ; Discord has oncord.dll loaded and needs the proxy. oncord.exe asks, then closes it.
  StrCpy $R8 ""
  ${If} ${Silent}
    StrCpy $R8 "quiet"
  ${EndIf}
  StrCpy $R9 0
  ExecWait '"$INSTDIR\oncord.exe" uninstall $R8' $R9
  ${If} $R9 = 2
    Abort "oncord is still installed."
  ${EndIf}
  ; put Discord's own shortcuts back first, while oncord.exe is still here
  nsExec::ExecToLog '"$INSTDIR\oncord.exe" uninject'
  Delete "$INSTDIR\VERSION"
  Delete "$INSTDIR\oncord.exe"
  Delete "$INSTDIR\oncord-proxy.exe"
  RMDir /r "$INSTDIR\proxy"
  StrCpy $R9 0
  ${Do}   ; a Discord that is just closing: at most 5 s
    Delete "$INSTDIR\oncord-inject.exe"
    Delete "$INSTDIR\oncord.dll"
    Delete "$INSTDIR\oncord-inject-arm64.exe"
    Delete "$INSTDIR\oncord-arm64.dll"
    Delete "$INSTDIR\oncord*.old"
    ${IfNot} ${FileExists} "$INSTDIR\oncord*.dll"
    ${AndIfNot} ${FileExists} "$INSTDIR\oncord*.old"
      ${ExitDo}
    ${EndIf}
    IntOp $R9 $R9 + 1
    Sleep 100
  ${LoopUntil} $R9 >= 50
  Delete "$INSTDIR\VERSION.*.old"
  Delete "$INSTDIR\app.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  !insertmacro UserFolder $R1 XDG_CONFIG_HOME ".config"
  !insertmacro UserFolder $R2 XDG_DATA_HOME ".local\share"
  !insertmacro UserFolder $R3 XDG_CACHE_HOME ".cache"
  ; the private key of the proxy's certificate, and the logs. The stopped proxy can hold its files a
  ; moment longer (at most 5 s).
  StrCpy $R9 0
  data_clear:
    RMDir /r "$LOCALAPPDATA\oncord\mitmproxy"
    Delete "$LOCALAPPDATA\oncord\*.log"
    Delete "$LOCALAPPDATA\oncord\*.log.1"
    Delete "$PROFILE\.local\share\oncord\*.log"   ; oncord.log, wherever XDG_DATA_HOME is
    Delete "$PROFILE\.local\share\oncord\*.log.1"
    IfFileExists "$LOCALAPPDATA\oncord\mitmproxy\*.*" data_wait
    IfFileExists "$LOCALAPPDATA\oncord\*.log" data_wait
    IfFileExists "$PROFILE\.local\share\oncord\*.log" data_wait data_done
  data_wait:
    IntOp $R9 $R9 + 1
    IntCmp $R9 50 data_done
    Sleep 100
    Goto data_clear
  data_done:
  RMDir /r "$LOCALAPPDATA\oncord\update"
  Delete "$LOCALAPPDATA\oncord\launcher-chosen"
  RMDir /r "$R3"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete your oncord settings, themes and Quick CSS?$\r$\n$\r$\nChoose No if you may install oncord again." /SD IDNO IDNO settings_kept
    ; their own plugins step aside meanwhile. If they can't (one is open somewhere), all of it stays.
    Rename "$R1\plugins" "$R1-plugins"
    ${IfNot} ${FileExists} "$R1\plugins\*.*"
      RMDir /r "$R1"
    ${EndIf}
    ${If} ${FileExists} "$R1-plugins\*.*"
      CreateDirectory "$R1"
      Rename "$R1-plugins" "$R1\plugins"
    ${EndIf}
    RMDir /r "$R2\badges"
    Delete "$R2\*.json"
  settings_kept:
  RMDir "$LOCALAPPDATA\oncord"   ; these only go when empty
  RMDir "$R2"
  Delete "$SMPROGRAMS\oncord.lnk"
  Delete "$DESKTOP\oncord.lnk"
  DeleteRegKey HKCU "Software\oncord"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\oncord"
SectionEnd
