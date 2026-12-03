# Run by the workflow on a clean Windows: installs, starts, reads a PDF and a scan, takes a picture, updates, removes.
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force dist/check | Out-Null
$setup = "dist\ComptaWinbooks-Installer.exe"
$exe = "$env:LOCALAPPDATA\Programs\Compta Winbooks\Compta Winbooks.exe"
$data = "$env:LOCALAPPDATA\Compta Winbooks"
$web = "http://127.0.0.1:8765"
$x = @{ "x-compta" = "1" }
function Wait-For($what, $test) { foreach ($i in 1..90) { try { if (& $test) { return } } catch {}; Start-Sleep 1 }; throw "Timeout: $what" }
function Install { $p = Start-Process $setup "/VERYSILENT /SUPPRESSMSGBOXES /TASKS=desktopicon,auto /LOG=dist\check\setup.log" -Wait -PassThru; if ($p.ExitCode) { throw "setup: $($p.ExitCode)" } }
try {
  Install
  foreach ($f in $exe, "$([Environment]::GetFolderPath('Programs'))\Compta Winbooks.lnk", "$([Environment]::GetFolderPath('Desktop'))\Compta Winbooks.lnk", "$([Environment]::GetFolderPath('Startup'))\Compta Winbooks.lnk") {
    if (-not (Test-Path $f)) { throw "missing: $f" }
  }
  New-Item -ItemType Directory -Force "$data\clients" | Out-Null
  '{"id":"essai","name":"Essai SRL","vat":"BE0123456749","data_class":"real","regime":"normal","activity":"","car_vat_pct":50,"journals":{"purchase":"ACHATS","purchase_cn":"NCACHA","sale":"VEN","sale_cn":"NCVEN"},"accounts":{"supplier":"440000"}}' | Set-Content "$data\clients\essai.json" -Encoding utf8NoBOM
  Start-Process $exe
  Wait-For "start" { (Invoke-RestMethod "$web/api/session").server -eq $false }
  python -c "import fitz,sys; d=fitz.open(sys.argv[1]); d[0].get_pixmap(dpi=200).save('dist/scan.png')" (Get-ChildItem factures_test/*.pdf)[0].FullName
  $form = @{ files = @(Get-Item dist/scan.png) + @(Get-ChildItem factures_test/*.pdf)[0] }
  Invoke-RestMethod "$web/api/upload/essai" -Method Post -Headers $x -Form $form | ConvertTo-Json
  Wait-For "reading" { (Invoke-RestMethod "$web/api/docs?client=essai&status=review").Count -eq 2 }
  $docs = Invoke-RestMethod "$web/api/docs?client=essai&status=review"
  $docs | ConvertTo-Json | Tee-Object dist/check/docs.json
  if (@($docs | Where-Object { -not $_.total }).Count) { throw "a total was not read" }
  Start-Sleep 5
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $img = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  [System.Drawing.Graphics]::FromImage($img).CopyFromScreen(0, 0, 0, 0, $img.Size)
  $img.Save("$PWD\dist\check\screen.png")
  Install  # an update while it runs
  if (Get-Process "Compta Winbooks" -ErrorAction SilentlyContinue) { throw "still running after the update" }
  Start-Process $exe "--hidden"
  Wait-For "second start" { (Invoke-RestMethod "$web/api/docs?client=essai&status=review").Count -eq 2 }
  if (-not (Invoke-RestMethod "$web/api/update").possible) { throw "the program cannot update itself" }
  $old = (Get-Process "Compta Winbooks").Id  # an update asked in the program: it closes and opens again by itself
  $p = Start-Process $setup "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /relaunch=1" -Wait:$false -PassThru
  Wait-For "start after an update" { $n = (Get-Process "Compta Winbooks" -ErrorAction Stop).Id; -not (Compare-Object $n $old -IncludeEqual -ExcludeDifferent) -and (Invoke-RestMethod "$web/api/session").server -eq $false }
  if (-not $p.WaitForExit(60000)) { throw "the installer did not end" }
  Start-Process "$env:LOCALAPPDATA\Programs\Compta Winbooks\unins000.exe" "/VERYSILENT /SUPPRESSMSGBOXES" -Wait
  Wait-For "removal" { -not (Test-Path $exe) }
  if (-not (Test-Path "$data\compta.db")) { throw "the data must stay" }
  "OK"
} finally {
  try { Invoke-RestMethod "$web/api/docs?client=essai&status=review,error,queued" | ConvertTo-Json | Set-Content dist/check/end.json } catch {}
  Copy-Item "$data\journal*.txt" dist/check -ErrorAction SilentlyContinue
}
