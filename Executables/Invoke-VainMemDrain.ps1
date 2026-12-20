[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$Root=Join-Path $env:ProgramData 'Vain\GamingProfile'
$LogPath=Join-Path $Root 'MemDrain.log'
$null=New-Item -Path $Root -ItemType Directory -Force
$Native=@'
using System;
using System.Runtime.InteropServices;
public static class VainMemoryCombine {
    [StructLayout(LayoutKind.Sequential)]
    public struct MEMORY_COMBINE_INFORMATION_EX {
        public IntPtr Handle;
        public UIntPtr PagesCombined;
        public UInt32 Flags;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct LUID { public UInt32 LowPart; public Int32 HighPart; }
    [StructLayout(LayoutKind.Sequential)]
    private struct LUID_AND_ATTRIBUTES { public LUID Luid; public UInt32 Attributes; }
    [StructLayout(LayoutKind.Sequential)]
    private struct TOKEN_PRIVILEGES { public UInt32 PrivilegeCount; public LUID_AND_ATTRIBUTES Privileges; }
    [DllImport("kernel32.dll")] private static extern IntPtr GetCurrentProcess();
    [DllImport("advapi32.dll", SetLastError=true)]
    private static extern bool OpenProcessToken(IntPtr ProcessHandle, UInt32 DesiredAccess, out IntPtr TokenHandle);
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern bool LookupPrivilegeValue(string SystemName, string Name, out LUID Luid);
    [DllImport("advapi32.dll", SetLastError=true)]
    private static extern bool AdjustTokenPrivileges(IntPtr TokenHandle, bool DisableAll, ref TOKEN_PRIVILEGES NewState, UInt32 BufferLength, IntPtr PreviousState, IntPtr ReturnLength);
    [DllImport("kernel32.dll", SetLastError=true)] private static extern bool CloseHandle(IntPtr Handle);
    [DllImport("ntdll.dll")]
    public static extern Int32 NtSetSystemInformation(Int32 SystemInformationClass, ref MEMORY_COMBINE_INFORMATION_EX Information, UInt32 InformationLength);
    public static void EnableProfilePrivilege() {
        IntPtr token;
        if (!OpenProcessToken(GetCurrentProcess(), 0x20 | 0x8, out token))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "OpenProcessToken failed");
        try {
            LUID luid;
            if (!LookupPrivilegeValue(null, "SeProfileSingleProcessPrivilege", out luid))
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "LookupPrivilegeValue failed");
            TOKEN_PRIVILEGES state = new TOKEN_PRIVILEGES();
            state.PrivilegeCount = 1;
            state.Privileges.Luid = luid;
            state.Privileges.Attributes = 0x2;
            if (!AdjustTokenPrivileges(token, false, ref state, 0, IntPtr.Zero, IntPtr.Zero))
                throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error(), "AdjustTokenPrivileges failed");
            int error = Marshal.GetLastWin32Error();
            if (error == 1300)
                throw new System.ComponentModel.Win32Exception(error, "SeProfileSingleProcessPrivilege is not assigned to this account");
        } finally { CloseHandle(token); }
    }
}
'@
Add-Type -TypeDefinition $Native
[ VainMemoryCombine ]::EnableProfilePrivilege()
$info=[VainMemoryCombine+MEMORY_COMBINE_INFORMATION_EX]::new()
$info.Handle=[IntPtr]::Zero
$info.PagesCombined=[UIntPtr]::Zero
$info.Flags=0
$size=[Runtime.InteropServices.Marshal]::SizeOf([type][VainMemoryCombine+MEMORY_COMBINE_INFORMATION_EX])
# MemDrain -mcl / SystemCombinePhysicalMemoryInformation only.
$status=[VainMemoryCombine]::NtSetSystemInformation(130,[ref]$info,[uint32]$size)
if($status -lt 0) {
    $message='MemDrain CombineMemoryList failed: NTSTATUS=0x{0:X8}.' -f $status
    Add-Content -LiteralPath $LogPath -Value ('{0:o} {1}' -f (Get-Date),$message)
    throw $message
}
Add-Content -LiteralPath $LogPath -Value ('{0:o} CombineMemoryList completed; PagesCombined={1}; NTSTATUS=0x{2:X8}.' -f (Get-Date),$info.PagesCombined,$status)
Write-Host ('MemDrain-equivalent -mcl completed. PagesCombined={0}; NTSTATUS=0x{1:X8}.' -f $info.PagesCombined,$status)
