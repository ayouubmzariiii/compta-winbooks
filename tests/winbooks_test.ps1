# Winbooks' own import Test on an export folder (ACT.TXT, CSF.TXT). With -importIntoCopy it also imports, only ever into the temporary copy, whose path it prints.
# Works on a temporary copy of the company, with settings private to this process: the real company and the Windows settings are not touched.
# Free version: PARFILUX only. Close Winbooks first. The component is 32-bit, hence SysWOW64:
#   C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe -ExecutionPolicy Bypass -File tests\winbooks_test.ps1 demo_import
param([Parameter(Mandatory)]$export, $company = "C:\winbooks\Data\Parfilux", $year = "Ex. 2022", [switch]$importIntoCopy)
$root = Join-Path $env:TEMP ("wbtest_" + [guid]::NewGuid().ToString("N"))
$dir = "$root\import"
New-Item -ItemType Directory "$root\Data", $dir | Out-Null
Copy-Item $company "$root\Data\" -Recurse
Copy-Item "$export\*.TXT" $dir
if (-not (Test-Path "$dir\ACT.TXT")) { "ACT.TXT introuvable dans $export"; exit 1 }  # an empty folder would pass the Test
function Say($t) { [Console]::Out.WriteLine($t); [Console]::Out.Flush() }
Add-Type @"
using System; using System.Runtime.InteropServices;
public class R {
[DllImport("advapi32.dll", CharSet=CharSet.Unicode)] public static extern int RegLoadAppKey(string f, out IntPtr k, int sam, int opt, int res);
[DllImport("advapi32.dll")] public static extern int RegOverridePredefKey(IntPtr k, IntPtr n);
[DllImport("advapi32.dll", CharSet=CharSet.Unicode)] public static extern int RegCreateKeyEx(IntPtr k, string s, int r, string c, int o, int sam, IntPtr sec, out IntPtr n, out int d);
[DllImport("advapi32.dll", CharSet=CharSet.Unicode)] public static extern int RegSetValueEx(IntPtr k, string n, int r, int t, string v, int cb);
public static readonly IntPtr HKCU = new IntPtr(unchecked((int)0x80000001));
public static IntPtr Hive(string file) { IntPtr k; int e = RegLoadAppKey(file, out k, 0xF003F, 0, 0); if (e != 0) throw new Exception("hive " + e); return k; }
public static void Put(IntPtr h, string key, string name, string v) { IntPtr n; int d; int e = RegCreateKeyEx(h, key, 0, null, 0, 0xF003F, IntPtr.Zero, out n, out d); if (e != 0) throw new Exception("key " + e); RegSetValueEx(n, name, 0, 1, v, (v.Length + 1) * 2); }
}
"@
$w = New-Object -ComObject WinbooksOfficeApi.WinbooksObject
$h = [R]::Hive("$root\private_settings.dat")
[R]::Put($h, "Software\VB and VBA Program Settings\Winbooks\Installation", "MainPath", $root)
[R]::Put($h, "Software\VB and VBA Program Settings\Winbooks\Accounting", "LastLanguage", "F")
[R]::Put($h, "Control Panel\International", "sLanguage", "FRB")
Say "private settings: $([R]::RegOverridePredefKey([R]::HKCU, $h))"
$w.SetPath = $root; $r = $w.Init(); Say "Init $r : $($w.LastErrorMessage)"

$r = $w.Login("SYSTEM", "", "F"); Say "Login $r : $($w.LastErrorMessage)"
if ($r -ne 0) { exit 1 }
$r = $w.OpenDossier((Split-Path $company -Leaf).ToUpper()); Say "OpenDossier $r : $($w.LastErrorMessage)"
if ($r -ne 0) { exit 1 }
$r = $w.OpenBookYear($year); Say "OpenBookYear $r : $($w.LastErrorMessage)"
if ($r -ne 0) { $w.CloseDossier(); exit 1 }
$i = $w.Import
Say "format $($i.FileFormat('TXT')) $($w.LastErrorMessage)"
Say "directory $($i.Directory($dir)) $($w.LastErrorMessage)"
Say "TEST $($i.test()) $($w.LastErrorMessage)"
$sent = @(Get-Content "$dir\ACT.TXT").Count; $read = [BitConverter]::ToInt32([IO.File]::ReadAllBytes("$dir\ACT.DBF"), 4)
Say "lines read by Winbooks: $read of $sent"
if ($read -ne $sent) { Say "NOT READ: Winbooks says nothing about lines it cannot read"; $w.CloseDossier(); exit 1 }
Say "fatal errors: $($i.FatalErrors.Count())   warnings: $($i.Warnings.Count())"
foreach ($kind in "FatalErrors", "Warnings") {
  $c = $i.$kind
  for ($n = 1; $n -le $c.Count(); $n++) { $x = $c.Item($n); Say "$kind $n : $($x.Code) | $($x.Param)" }
}
if ($importIntoCopy) {
  if ($i.FatalErrors.Count() + $i.Warnings.Count()) { Say "not imported: solve the messages first" }
  else { $r = $i.Execute(); Say "IMPORT $r : $($w.LastErrorMessage)"; Say "copy: $root" }
}
$w.CloseDossier()
