@Echo Off
SetLocal EnableDelayedExpansion

REM Disabling Font Cache
SC Stop FontCache >Nul 2>&1
SC Stop FontCache3.0.0.0 >Nul 2>&1
SC Config FontCache Start= Disabled >Nul 2>&1
SC Config FontCache3.0.0.0 Start= Disabled >Nul 2>&1
TaskKill /F /IM PresentationFontCache.exe >Nul 2>&1
TakeOwn /f "%systemroot%\System32\FntCache.dll" /a >Nul 2>&1
TakeOwn /f "%systemroot%\Microsoft.Net\Framework64\v3.0\WPF" /a >Nul 2>&1
Icacls "%systemroot%\System32\FntCache.dll" /grant %username%:F >Nul 2>&1
Icacls "%systemroot%\Microsoft.Net\Framework64\v3.0\WPF" /grant %username%:F >Nul 2>&1
Rd /S /Q "%systemroot%\Microsoft.Net\Framework64\v3.0\WPF" >Nul 2>&1
Del /F /Q "%systemroot%\System32\FntCache.dll" >Nul 2>&1
Del /F /Q "%systemroot%\System32\FntCache.DAT" >Nul 2>&1
