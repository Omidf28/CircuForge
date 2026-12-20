Unicode true
RequestExecutionLevel user
Name "CircuForge"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\CircuForge"
SetCompressor lzma
!include "LogicLib.nsh"
!include "x64.nsh"
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CircuForge"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "CircuForge"
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "CircuForge requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  IfFileExists "$INSTDIR\Uninstall-CircuForge.exe" install
  IfFileExists "$INSTDIR\*.*" 0 install
    MessageBox MB_OK "Choose an empty CircuForge installation directory." /SD IDOK
    Abort
  install:
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*"
  WriteUninstaller "$INSTDIR\Uninstall-CircuForge.exe"
  IfErrors failed
  IfSilent done
  CreateShortCut "$SMPROGRAMS\CircuForge.lnk" "$INSTDIR\CircuForge.exe"
  WriteRegStr HKCU "${REGKEY}" "DisplayName" "CircuForge"
  WriteRegStr HKCU "${REGKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REGKEY}" "DisplayIcon" "$INSTDIR\CircuForge.exe"
  WriteRegStr HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall-CircuForge.exe"'
  IfErrors failed done
  failed:
    Abort
  done:
SectionEnd

Section "Uninstall"
  ReadRegStr $0 HKCU "${REGKEY}" "DisplayIcon"
  ${If} $0 == "$INSTDIR\CircuForge.exe"
    Delete "$SMPROGRAMS\CircuForge.lnk"
    DeleteRegKey HKCU "${REGKEY}"
  ${EndIf}
  !include "${REMOVE_LIST}"
  Delete "$INSTDIR\Uninstall-CircuForge.exe"
  RMDir "$INSTDIR"
SectionEnd
