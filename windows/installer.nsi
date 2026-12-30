; SPDX-License-Identifier: GPL-3.0-or-later
; oncord installer for Windows (NSIS). It never modifies Discord's files.
Unicode true
Name "oncord"
!ifndef VERSION
  !define VERSION "0.0.0"
!endif
; for Windows on ARM: makensis /DOUTFILE=oncord-setup-arm64.exe with the ARM64 programs. Both
; carry both hook pairs.
!ifndef OUTFILE
  !define OUTFILE "oncord-setup.exe"
!endif
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\oncord\app"
InstallDirRegKey HKCU "Software\oncord" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

; what Windows shows in Properties > Details, also of uninstall.exe. NUMBERS: four of them, 0.2.9.0
!ifndef NUMBERS
  !define NUMBERS "0.0.0.0"
!endif
VIProductVersion "${NUMBERS}"
VIAddVersionKey "ProductName" "oncord"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "oncord setup"
VIAddVersionKey "CompanyName" "orqz"
VIAddVersionKey "LegalCopyright" "GNU GPL, version 3 or later"
VIAddVersionKey "Comments" "https://github.com/orqz/oncord"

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
; can't be replaced. oncord.exe deletes what is left of them later (windows/oncord.py).
Var Old
Var Failed   ; 1: a file couldn't be moved, 2: a new one couldn't be written
Var Since

!macro MoveAway ITEM
  ${If} $Failed = 0
  ${AndIf} ${FileExists} "$INSTDIR\${ITEM}"
    StrCpy $R9 0
    ${Do}   ; a program that is just closing: at most 5 s
      ClearErrors
      Rename "$INSTDIR\${ITEM}" "$INSTDIR\${ITEM}.$Old.old"
      ${IfNot} ${Errors}
      ${OrIfNot} ${FileExists} "$INSTDIR\${ITEM}"   ; the antivirus has removed it meanwhile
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
  ${ElseIf} $Failed = 2   ; the version that was here had none
    Delete "$INSTDIR\${ITEM}"
  ${EndIf}
!macroend

!macro DropOld ITEM
  Delete "$INSTDIR\${ITEM}.$Old.old"
!macroend

!macro EachFile STEP
  !insertmacro ${STEP} "VERSION"
  !insertmacro ${STEP} "oncord.exe"
  !insertmacro ${STEP} "oncord-proxy.exe"
  !insertmacro ${STEP} "oncord-inject.exe"
  !insertmacro ${STEP} "oncord.dll"
  !insertmacro ${STEP} "oncord-inject-arm64.exe"
  !insertmacro ${STEP} "oncord-arm64.dll"
!macroend

; Only the proxy in the folder that is updated, wherever in it an older oncord had it.
Function StopProxy
  System::Store S
  GetFullPathName /SHORT $R1 "$INSTDIR"
  StrCpy $R1 "$R1\"
  StrLen $R2 $R1
  System::Call '*(i 556, i, i, i, i, i, i, i, i, &w260) p.R5'   ; PROCESSENTRY32W
  System::Call 'kernel32::CreateToolhelp32Snapshot(i 2, i 0) p.R6'   ; TH32CS_SNAPPROCESS
  System::Call 'kernel32::Process32FirstW(p R6, p R5) i.R7'
  ${While} $R7 <> 0
    System::Call '*$R5(i, i, i.R3, i, i, i, i, i, i, &w260.R4)'
    ${If} $R4 == "oncord-proxy.exe"
      System::Call 'kernel32::OpenProcess(i 0x1001, i 0, i R3) p.R8'   ; to ask for its path and to end it
      ${If} $R8 <> 0
        StrCpy $R4 ""
        System::Call 'kernel32::QueryFullProcessImageNameW(p R8, i 0, w .R4, *i ${NSIS_MAX_STRLEN}) i.R9'
        GetFullPathName /SHORT $R4 "$R4"
        StrCpy $R4 $R4 $R2
        ${If} $R9 <> 0
        ${AndIf} $R4 == $R1
          System::Call 'kernel32::TerminateProcess(p R8, i 1)'
        ${EndIf}
        System::Call 'kernel32::CloseHandle(p R8)'
      ${EndIf}
    ${EndIf}
    System::Call 'kernel32::Process32NextW(p R6, p R5) i.R7'
  ${EndWhile}
  System::Call 'kernel32::CloseHandle(p R6)'
  System::Free $R5
  System::Store L
FunctionEnd

; the launcher started us for an update
Function Relaunch
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/RELAUNCH" $R1
  ; The launcher that started us is a PyInstaller program too and has exited. With its settings
  ; oncord.exe looks for its deleted temp folder (up to v0.2.9): "Failed to load Python DLL".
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
  System::Call 'kernel32::GetTickCount()i.s'
  Pop $Since
  try_again:
  ; the old proxy must let go of its files
  Call StopProxy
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
    File "oncord-proxy.exe"
    File "oncord-inject.exe"
    File "oncord.dll"
    File "oncord-inject-arm64.exe"
    File "oncord-arm64.dll"
    File "VERSION"
    ${If} ${Errors}
      StrCpy $Failed 2
    ${EndIf}
  ${EndIf}
  ${If} $Failed <> 0
    !insertmacro EachFile PutBack
    ${If} ${FileExists} "$INSTDIR\proxy.$Old.old"
      RMDir /r "$INSTDIR\proxy"
      Rename "$INSTDIR\proxy.$Old.old" "$INSTDIR\proxy"
    ${EndIf}
    ; an antivirus that has just found something holds that file for about 12 s
    System::Call 'kernel32::GetTickCount()i.s'
    Pop $R9
    IntOp $R9 $R9 - $Since
    ${If} $R9 < 20000
      Sleep 1000
      Goto try_again
    ${EndIf}
    ReadEnvStr $R9 ONCORD_NO_DIALOG
    ${If} $R9 == ""
    ${AndIfNot} ${Silent}
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION|MB_TOPMOST|MB_SETFOREGROUND "oncord couldn't be updated: Windows didn't let it replace its files.$\r$\n$\r$\nQuit Discord (right-click its tray icon, Quit Discord), then click Retry. If that doesn't help, your antivirus may be blocking a file. Cancel keeps the version you have." IDRETRY install_again
    ${EndIf}
    Call Relaunch   ; before the box: Discord opens in any case
    ${If} $R9 == ""
    ${AndIf} ${Silent}   ; maybe nobody is there to answer: the box closes by itself after a minute, and the setup ends
      StrCpy $R8 "oncord couldn't be updated: Windows didn't let it replace its files. Your antivirus may be blocking one.$\r$\n$\r$\nThe version you had is back. You can get the new one from oncord.dev."
      ; With Discord open, MB_TOPMOST alone leaves the box behind it. One that belongs to a topmost window
      ; stays in front: this window is never shown. WS_EX_TOPMOST, WS_POPUP
      System::Call 'user32::CreateWindowExW(i 8, w "STATIC", w "oncord", i 0x80000000, i 0, i 0, i 0, i 0, p 0, p 0, p 0, p 0) p.R7'
      ; MB_ICONEXCLAMATION, MB_SETFOREGROUND, MB_TOPMOST
      System::Call 'user32::MessageBoxTimeoutW(p R7, t R8, t "oncord", i 0x50030, i 0, i 60000)'
    ${EndIf}
    Abort
  ${EndIf}
  !insertmacro EachFile DropOld
  RMDir /r "$INSTDIR\proxy.$Old.old"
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

; unticked on a reinstall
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

; under %VARIABLE% if that is set, else in the user's folder (core/paths.py)
!macro UserFolder OUT VARIABLE DEFAULT
  ReadEnvStr ${OUT} ${VARIABLE}
  ${If} ${OUT} == ""
    StrCpy ${OUT} "$PROFILE\${DEFAULT}"
  ${EndIf}
  StrCpy ${OUT} "${OUT}\oncord"
!macroend

; What people made always stays: petpet's GIFs, the plugins they wrote, and launcher-backup, the
; shortcuts that uninject couldn't put back.
Section "Uninstall"
  ; Discord has oncord.dll loaded and needs the proxy: oncord.exe asks, then closes it.
  StrCpy $R8 ""
  ${If} ${Silent}
    StrCpy $R8 "quiet"
  ${EndIf}
  StrCpy $R9 0
  ExecWait '"$INSTDIR\oncord.exe" uninstall $R8' $R9
  ${If} $R9 = 2
    Abort "oncord is still installed."
  ${EndIf}
  ; while oncord.exe is still here
  nsExec::ExecToLog '"$INSTDIR\oncord.exe" uninject'
  Delete "$INSTDIR\VERSION"
  Delete "$INSTDIR\oncord.exe"
  StrCpy $R9 0
  ${Do}   ; a Discord or a proxy that is just closing: at most 5 s
    Delete "$INSTDIR\oncord-proxy.exe"
    RMDir /r "$INSTDIR\proxy"
    Delete "$INSTDIR\oncord-inject.exe"
    Delete "$INSTDIR\oncord.dll"
    Delete "$INSTDIR\oncord-inject-arm64.exe"
    Delete "$INSTDIR\oncord-arm64.dll"
    Delete "$INSTDIR\oncord*.old"
    ${IfNot} ${FileExists} "$INSTDIR\oncord*.dll"
    ${AndIfNot} ${FileExists} "$INSTDIR\oncord*.old"
    ${AndIfNot} ${FileExists} "$INSTDIR\proxy\*.*"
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
  ; The private key of the proxy's certificate, and the logs. The stopped proxy can hold its files a
  ; moment longer.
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
  ; what an installer that was ended left there. One that is open, maybe the one that runs us, can't be renamed.
  RMDir /r "$LOCALAPPDATA\oncord-installer.old"
  Rename "$LOCALAPPDATA\oncord-installer" "$LOCALAPPDATA\oncord-installer.old"
  RMDir /r "$LOCALAPPDATA\oncord-installer.old"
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
