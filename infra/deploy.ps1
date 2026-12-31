# Builds the image, pushes it to ECR and deploys it to Lambda with Terraform.
# Needs Docker running and an AWS sign-in (aws login).
#   .\infra\deploy.ps1               shows each plan and asks before changing anything
#   .\infra\deploy.ps1 -AutoApprove  doesn't ask
param([switch]$AutoApprove)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$region = 'us-east-2'

function Assert-Ok($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" } }

# Terraform's downloads are large, so keep them out of the project folder (and OneDrive).
$env:TF_DATA_DIR = Join-Path $env:LOCALAPPDATA 'forkcast-terraform'

$line = Get-Content (Join-Path $root '.env') | Where-Object { $_ -match '^\s*GEMINI_API_KEY\s*=' } | Select-Object -Last 1
$key = ($line -replace '^[^=]*=', '').Trim().Trim('"', "'")
if (-not $key) { throw 'GEMINI_API_KEY is missing from .env' }
$env:TF_VAR_gemini_api_key = $key

# A new tag every time, because tags in ECR can't be overwritten.
$env:TF_VAR_image_tag = "$(git -C $root rev-parse --short HEAD)-$(Get-Date -Format yyyyMMddHHmmss)"
[string[]]$approve = @(if ($AutoApprove) { '-auto-approve' })

try {
    terraform "-chdir=$PSScriptRoot" init -input=false
    Assert-Ok 'terraform init'

    # The repository has to exist before the image can be pushed, and the image before Lambda can use it.
    terraform "-chdir=$PSScriptRoot" apply '-target=aws_ecr_repository.app' @approve
    Assert-Ok 'Creating the image repository'
    $repo = terraform "-chdir=$PSScriptRoot" output -raw repository_url
    Assert-Ok 'Reading the repository address'

    # Through cmd, because PowerShell 5.1 adds a line ending that breaks the password.
    cmd /c "aws ecr get-login-password --region $region | docker login --username AWS --password-stdin $($repo.Split('/')[0])"
    Assert-Ok 'Signing Docker in to ECR'
    # Lambda doesn't accept the extra provenance metadata that Docker adds by default.
    docker build --platform linux/amd64 --provenance=false -t "${repo}:$env:TF_VAR_image_tag" $root
    Assert-Ok 'docker build'
    docker push "${repo}:$env:TF_VAR_image_tag"
    Assert-Ok 'docker push'

    terraform "-chdir=$PSScriptRoot" apply @approve
    Assert-Ok 'terraform apply'
}
finally {
    Remove-Item Env:TF_VAR_gemini_api_key -ErrorAction SilentlyContinue
}
