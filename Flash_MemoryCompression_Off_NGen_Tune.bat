@echo off
setlocal EnableExtensions
 title Flash Windows Memory Compression + NGen Tuning

:: Require administrator privileges.
fltmc >nul 2>&1
if errorlevel 1 (
    echo Requesting Administrator privileges...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

set "FAILED=0"
set "FOUND_NGEN=0"

echo.
echo ============================================================
echo  FLASH WINDOWS MEMORY COMPRESSION + NGEN TUNING
echo ============================================================
echo.

:: Disable only Windows Memory Compression. Other MMAgent features
:: and the pagefile/virtual-memory configuration are left unchanged.
echo [1/3] Disabling Windows Memory Compression...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "try { Import-Module MMAgent -ErrorAction Stop; Disable-MMAgent -MemoryCompression -ErrorAction Stop; $state = Get-MMAgent -ErrorAction Stop; if ($state.MemoryCompression) { throw 'Memory Compression is still enabled.' }; Write-Host 'Memory Compression: OFF' -ForegroundColor Green } catch { Write-Error $_; exit 1 }"
if errorlevel 1 (
    echo ERROR: Could not disable or verify Memory Compression.
    set "FAILED=1"
) else (
    echo Memory Compression change completed.
)

echo.
echo [2/3] Updating .NET Framework x86 native images...
set "NGEN32=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\ngen.exe"
if exist "%NGEN32%" (
    set "FOUND_NGEN=1"
    "%NGEN32%" update /queue
    if errorlevel 1 (
        echo ERROR: x86 NGen update could not be queued.
        set "FAILED=1"
    ) else (
        "%NGEN32%" executeQueuedItems
        if errorlevel 1 (
            echo ERROR: x86 NGen queue processing failed.
            set "FAILED=1"
        ) else (
            echo x86 NGen maintenance completed.
        )
    )
) else (
    echo x86 .NET Framework NGen was not found; skipping.
)

echo.
echo [3/3] Updating .NET Framework x64 native images...
set "NGEN64=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\ngen.exe"
if exist "%NGEN64%" (
    set "FOUND_NGEN=1"
    "%NGEN64%" update /queue
    if errorlevel 1 (
        echo ERROR: x64 NGen update could not be queued.
        set "FAILED=1"
    ) else (
        "%NGEN64%" executeQueuedItems
        if errorlevel 1 (
            echo ERROR: x64 NGen queue processing failed.
            set "FAILED=1"
        ) else (
            echo x64 NGen maintenance completed.
        )
    )
) else (
    echo x64 .NET Framework NGen was not found; skipping.
)

if "%FOUND_NGEN%"=="0" echo NOTE: No .NET Framework 4 NGen executable was found.

echo.
echo ============================================================
if "%FAILED%"=="0" (
    echo COMPLETED. Review any skipped NGen architecture above.
) else (
    echo COMPLETED WITH ERRORS. Review the messages above.
)
echo A Windows restart is recommended for the Memory Compression
 echo change to take full effect.
echo.
echo To re-enable Memory Compression later, run as Administrator:
echo   powershell -NoProfile -Command "Enable-MMAgent -MemoryCompression"
echo ============================================================
echo.
pause
endlocal
