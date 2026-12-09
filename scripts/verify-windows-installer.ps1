param(
    [Parameter(Mandatory = $true)]
    [string] $Installer,
    [string] $Caption = '拾物'
)

$ErrorActionPreference = 'Stop'
$installerPath = (Resolve-Path -LiteralPath $Installer).Path
$desktopLink = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) "$caption.lnk"
$menuLink = Join-Path ([Environment]::GetFolderPath('Programs')) "$caption.lnk"
$uninstallRoots = 'HKCU:/Software/Microsoft/Windows/CurrentVersion/Uninstall',
    'HKLM:/Software/Microsoft/Windows/CurrentVersion/Uninstall',
    'HKLM:/Software/WOW6432Node/Microsoft/Windows/CurrentVersion/Uninstall'
foreach ($root in $uninstallRoots) {
    if (Get-ItemProperty -Path "$root\*" -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -like "$caption*" -or $_.DisplayName -in ('拾回校园失物招领', 'Campus Lost And Found') }) {
        throw 'Run this test with a Windows user that has no existing installation.'
    }
}
if ((Test-Path -LiteralPath $desktopLink) -or (Test-Path -LiteralPath $menuLink)) {
    throw 'Run this test with a Windows user that has no existing application shortcuts.'
}

$fixture = Join-Path ([System.IO.Path]::GetTempPath()) ("campus-setup-" + [Guid]::NewGuid().ToString('N'))
$installDir = Join-Path $fixture 'program'
$profile = Join-Path $fixture 'profile'
$executable = Join-Path $installDir 'CampusLostAndFound.exe'
$priorPath = $env:PATH
$priorData = $env:CAMPUS_DATA_DIR
$client = $null

try {
    $env:PATH = "$env:SystemRoot/System32;$env:SystemRoot"
    $env:CAMPUS_DATA_DIR = $profile
    $setup = Start-Process -FilePath $installerPath -ArgumentList "/S /D=$installDir" -PassThru -Wait -WindowStyle Hidden
    if ($setup.ExitCode -ne 0 -or !(Test-Path -LiteralPath $executable) -or !(Test-Path -LiteralPath $menuLink)) {
        throw 'The installer did not create a runnable application and Start menu shortcut.'
    }
    $client = Start-Process -FilePath $executable -PassThru -WindowStyle Hidden
    $serviceLog = Join-Path $profile 'service.log'
    $ready = $false
    for ($attempt = 0; $attempt -lt 50; $attempt++) {
        $client.Refresh()
        if ($client.HasExited) { break }
        if ((Test-Path -LiteralPath $serviceLog) -and
                (Select-String -LiteralPath $serviceLog -SimpleMatch 'Application startup complete' -Quiet) -and
                (Test-Path -LiteralPath (Join-Path $profile 'campus.sqlite3'))) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 400
    }
    if (!$ready) { throw 'The installed client did not start its bundled service.' }
    'Installed application and shortcut verified with system-only PATH.'
} finally {
    if ($client -and !$client.HasExited) {
        [void] $client.CloseMainWindow()
        if (!$client.WaitForExit(8000)) { $client.Kill() }
    }
    $uninstaller = Get-ChildItem -LiteralPath $installDir -Filter 'Uninstall*.exe' -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($uninstaller) {
        $removal = Start-Process -FilePath $uninstaller.FullName -ArgumentList '/S' -WindowStyle Hidden -Wait -PassThru
        if ($removal.ExitCode -ne 0 -or (Test-Path -LiteralPath $executable) -or (Test-Path -LiteralPath $menuLink)) {
            throw 'The uninstaller did not remove the checked application and shortcut.'
        }
        'Uninstallation verified.'
    }
    $env:PATH = $priorPath
    $env:CAMPUS_DATA_DIR = $priorData
}
