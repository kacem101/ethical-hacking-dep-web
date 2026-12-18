param(
    [switch]$SkipK3s,
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot

try {
    Write-Host "=== Ethical Hacking Range — Windows Local Setup ===" -ForegroundColor Green

    if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
        Copy-Item ".env.example" ".env"
        Write-Host "Created .env from .env.example"
    }

    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "Docker CLI not found. Install Docker Desktop first."
    }
    docker info | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Docker daemon is not running. Start Docker Desktop and re-run this script."
    }

    if (-not $SkipBuild) {
        Write-Host "Building local shared & challenge images..."
        docker build -t eh-flag-init:local content/_shared-services/flag-init
        docker build -t eh-mock-imds:local content/_shared-services/mock-imds
        docker build -t eh-chal-header-proxy-bypass:local content/topics/01-web-http-foundations/challenges/header-proxy-bypass
        docker build -t eh-chal-proxy-cache-deception-origin:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/origin
        docker build -t eh-chal-proxy-cache-deception-bot:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/bot
        docker build -t eh-chal-proxy-cache-deception-cache:local content/topics/01-web-http-foundations/challenges/proxy-cache-deception/cache
        docker build -t eh-chal-jwt-kid-bola:local content/topics/02-web-auth-access-control/challenges/jwt-kid-bola
        docker build -t eh-chal-mass-assignment-role-chain:local content/topics/02-web-auth-access-control/challenges/mass-assignment-role-chain
        docker build -t eh-chal-oauth-jwks-race-idp:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/idp
        docker build -t eh-chal-oauth-jwks-race-vault:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/vault
        docker build -t eh-chal-oauth-jwks-race-web:local content/topics/02-web-auth-access-control/challenges/oauth-jwks-race/web
        docker build -t eh-chal-sqli-ledger-search:local content/topics/03-web-injection-ssrf/challenges/sqli-ledger-search
        docker build -t eh-chal-ssti-jinja-sandbox:local content/topics/03-web-injection-ssrf/challenges/ssti-jinja-sandbox
        docker build -t eh-chal-xxe-ssrf-pdf-pipeline-signer:local content/topics/03-web-injection-ssrf/challenges/xxe-ssrf-pdf-pipeline/signer
        docker build -t eh-chal-xxe-ssrf-pdf-pipeline-portal:local content/topics/03-web-injection-ssrf/challenges/xxe-ssrf-pdf-pipeline/portal
        docker build -t eh-chal-ssrf-imds-loot-web:local content/topics/04-cloud-web-iam-imds-storage/challenges/ssrf-imds-loot/web
        docker build -t eh-chal-ssrf-imds-loot-storage:local content/topics/04-cloud-web-iam-imds-storage/challenges/ssrf-imds-loot/storage
        docker build -t eh-chal-dmz-proxy-pivot-proxy:local content/topics/05-net-web-dns-tls-proxies-pivoting/challenges/dmz-proxy-pivot/proxy
        docker build -t eh-chal-dmz-proxy-pivot-internal:local content/topics/05-net-web-dns-tls-proxies-pivoting/challenges/dmz-proxy-pivot/internal
        docker build -t eh-chal-hop-by-hop-desync-worker:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/worker
        docker build -t eh-chal-hop-by-hop-desync-gateway:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/gateway
        docker build -t eh-chal-hop-by-hop-desync-edge:local content/topics/07-web-reasoning-and-chaining/challenges/hop-by-hop-desync-ssti/edge
        docker build -t eh-chal-blind-sqli-crypto-oracle-kms:local content/topics/07-web-reasoning-and-chaining/challenges/blind-sqli-crypto-oracle/kms
        docker build -t eh-chal-blind-sqli-crypto-oracle-portal:local content/topics/07-web-reasoning-and-chaining/challenges/blind-sqli-crypto-oracle/portal
    }

    $composeFiles = @("-f", "docker-compose.yml")

    function Refresh-SessionPath {
        $machine = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
        $user = [System.Environment]::GetEnvironmentVariable("Path", "User")
        $env:PATH = "$machine;$user"
    }

    if (-not $SkipK3s) {
        Refresh-SessionPath
        if (-not (Get-Command k3d -ErrorAction SilentlyContinue)) {
            if (Get-Command winget -ErrorAction SilentlyContinue) {
                Write-Host "Installing k3d via winget for local K3s support..."
                winget install --id k3d.k3d -e --accept-source-agreements --accept-package-agreements
                Refresh-SessionPath
            } else {
                Write-Warning "k3d not found and winget unavailable. Install k3d manually or re-run with -SkipK3s."
            }
        }

        if (-not (Get-Command k3d -ErrorAction SilentlyContinue)) {
            $wingetK3d = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "k3d.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($wingetK3d) {
                $env:PATH = "$($wingetK3d.DirectoryName);$env:PATH"
            }
        }

        if (Get-Command k3d -ErrorAction SilentlyContinue) {
            $clusters = k3d cluster list --no-headers 2>$null
            if (-not ($clusters -match "^eh-range\s")) {
                Write-Host "Creating local k3d cluster 'eh-range'..."
                k3d cluster create eh-range --k3s-arg "--tls-san=k3d-eh-range-server-0@server:0"
                if ($LASTEXITCODE -ne 0) { throw "Failed to create k3d cluster eh-range." }
            }

            New-Item -ItemType Directory -Force -Path "deploy\k3s" | Out-Null
            $rawKube = ((k3d kubeconfig get eh-range) -join "n") + "n"
            $containerKube = $rawKube -replace 'https://(0\.0\.0\.0|127\.0\.0\.1|host\.docker\.internal):[0-9]+', 'https://k3d-eh-range-server-0:6443'
            [System.IO.File]::WriteAllText((Join-Path $RepoRoot "deploy\k3s\kubeconfig.container.yaml"), $containerKube, (New-Object System.Text.UTF8Encoding($false)))
            $composeFiles += @("-f", "docker-compose.k3s.yml")
            Write-Host "Exported container kubeconfig -> deploy/k3s/kubeconfig.container.yaml"
        }
    }

    Write-Host "Starting control plane stack via Docker Compose..."
    & docker compose @composeFiles up -d --build
    if ($LASTEXITCODE -ne 0) { throw "docker compose up failed." }
    & docker compose @composeFiles up -d --no-deps --force-recreate eh-api eh-web eh-caddy
    if ($LASTEXITCODE -ne 0) { throw "docker compose recreate failed." }

    if (Get-Command python -ErrorAction SilentlyContinue) {
        if (-not (Test-Path "tooling\.venv")) {
            python -m venv tooling\.venv
        }
        & "tooling\.venv\Scripts\pip" install -e "./tooling[test]" --quiet
        & "tooling\.venv\Scripts\ehctl" doctor
    }

    Write-Host "`nSetup complete!" -ForegroundColor Green
    Write-Host "  Web Portal : http://localhost:3000"
    Write-Host "  API Scalar : http://localhost:5000/scalar/v1"
    Write-Host "  TUI Console: .\tooling\.venv\Scripts\ehtui"
} finally {
    Pop-Location
}