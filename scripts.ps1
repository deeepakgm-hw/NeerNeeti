param(
    [Parameter(Position = 0)]
    [ValidateSet("backend", "frontend", "test")]
    [string]$Task = "test"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "backend" {
        Push-Location "$PSScriptRoot\backend"
        & .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
        Pop-Location
    }
    "frontend" {
        Push-Location "$PSScriptRoot\frontend"
        npm run dev
        Pop-Location
    }
    "test" {
        Push-Location "$PSScriptRoot\backend"
        & .\.venv\Scripts\python.exe -m pytest -v
        Pop-Location
    }
}
