param(
    [Parameter(Mandatory = $true)]
    [string] $Destination,
    [string] $MySqlOptions,
    [string] $MySqlDump = 'mysqldump'
)

$backend = Join-Path (Split-Path -Parent $PSScriptRoot) 'backend'
$python = Join-Path $backend '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Backend Python is missing. Set up backend/.venv before running the backup."
}
$arguments = @((Join-Path $backend 'backup.py'), $Destination, '--mysqldump', $MySqlDump)
if ($MySqlOptions) {
    $arguments += @('--mysql-options', $MySqlOptions)
}
& $python @arguments
exit $LASTEXITCODE
