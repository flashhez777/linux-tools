@Echo Off
SetLocal EnableDelayedExpansion

REM Disable PowerSavings For Storage Devices
For %%a In (EnableHIPM EnableDIPM EnableHDDParking) Do (
    For /f "Delims=" %%b In ('Reg.exe Query "HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services" /s /f "%%a" ^| FindStr "HKEY_LOCAL_MACHINE"') Do (
    Reg.exe Add "%%b" /v "%%a" /t REG_DWORD /d "0" /f >Nul 2>&1
    )
)

For /f "Tokens=*" %%s In ('Reg.exe Query "HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Enum" /s /f "StorPort" ^| FindStr /e "StorPort"') Do (
    Reg.exe Add "%%s" /v "EnableIdlePowerManagement" /t REG_DWORD /d "0" /f >Nul 2>&1
)

EndLocal
