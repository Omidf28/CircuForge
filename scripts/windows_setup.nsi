Unicode true
RequestExecutionLevel user
Name "CircuForge"
Caption "CircuForge ${VERSION} Preview Setup"
BrandingText "CircuForge  /  RC Studio"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "CircuForge"
VIAddVersionKey "FileDescription" "CircuForge Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "CircuForge contributors"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\CircuForge"
SetCompressor lzma
!include "LogicLib.nsh"
!include "x64.nsh"
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CircuForge"
!include "MUI2.nsh"
!define MUI_ICON "${ART}\CircuForge.ico"
!define MUI_UNICON "${ART}\CircuForge.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "${ART}\welcome.bmp"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "CircuForge ${VERSION} Preview"
!define MUI_WELCOMEPAGE_TEXT "Design an RC filter, simulate it with ngspice and explore the reference board in 3D.$\r$\n$\r$\nSetup includes Python and ngspice. It installs for your Windows account only.$\r$\n$\r$\nClose CircuForge before installing or updating."
!define MUI_FINISHPAGE_TITLE "CircuForge is ready"
!define MUI_FINISHPAGE_TEXT "Open CircuForge from the Start menu. Choose RC board to explore the editor, or run a simulation with the included ngspice."
!define MUI_FINISHPAGE_RUN "$INSTDIR\CircuForge.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "CircuForge"
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "CircuForge requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  IfFileExists "$INSTDIR\Uninstall-CircuForge.exe" 0 check_empty
  IfFileExists "$INSTDIR\CircuForge.exe" 0 occupied
  IfFileExists "$INSTDIR\_internal\Spice64\bin\ngspice_con.exe" install occupied
  check_empty:
  IfFileExists "$INSTDIR\*.*" occupied install
  occupied:
    MessageBox MB_OK "The destination already contains unrelated files. Check $INSTDIR before trying again." /SD IDOK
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
