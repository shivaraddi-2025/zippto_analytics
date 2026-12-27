Set-Location $PSScriptRoot

$mysqlHost = "localhost"
$mysqlPort = "3306"
$mysqlDatabase = "zippto_analytics"
$mysqlUser = "root"

$securePassword = Read-Host "MySQL password" -AsSecureString
$passwordPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
$mysqlPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPtr)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPtr)

$env:MYSQL_HOST = $mysqlHost
$env:MYSQL_PORT = $mysqlPort
$env:MYSQL_DATABASE = $mysqlDatabase
$env:MYSQL_USER = $mysqlUser
$env:MYSQL_PASSWORD = $mysqlPassword

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Error "Virtual environment not found. Create it with: python -m venv .venv"
    exit 1
}

Write-Host "Syncing project data to MySQL..."
& .\.venv\Scripts\python.exe src\sync_mysql.py
if ($LASTEXITCODE -ne 0) {
    Write-Error "MySQL sync failed. Check the connection details and database permissions."
    exit $LASTEXITCODE
}

Write-Host "Starting FastAPI backend..."
$api = Start-Process -FilePath "$PSScriptRoot\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -PassThru

try {
    Write-Host "Starting Streamlit dashboard..."
    & .\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
}
finally {
    if ($api -and -not $api.HasExited) {
        Stop-Process -Id $api.Id -Force
    }
    Remove-Variable mysqlPassword -ErrorAction SilentlyContinue
    Remove-Item Env:MYSQL_PASSWORD -ErrorAction SilentlyContinue
}
