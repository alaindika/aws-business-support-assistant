# Run from ordinary PowerShell, outside the coding-agent sandbox.
# This prepares local tools and builds the package. It makes no application AWS calls.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9]{12}$')]
    [string]$ExpectedAccount,
    [string]$AwsProfile = 'alain-aws-project',
    [switch]$StartCodex
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function Invoke-Checked {
    param([string]$Executable, [string[]]$CommandArguments)
    & $Executable @CommandArguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Executable"
    }
}

foreach ($tool in @('git', 'uv', 'aws')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Required command is unavailable in ordinary PowerShell: $tool"
    }
}
if ($StartCodex -and -not (Get-Command codex -ErrorAction SilentlyContinue)) {
    throw 'Codex is unavailable in this PowerShell session.'
}

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoRoot
if (-not (Test-Path -LiteralPath (Join-Path $repoRoot '.git'))) {
    throw 'Clone this repository in ordinary PowerShell before running setup. No files were deleted.'
}

Write-Host 'Preparing local Python and build tools. No AWS deployment starts in this setup stage.'
Invoke-Checked 'uv' @('python', 'install', '3.12')

$projectPython = Join-Path $repoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    Invoke-Checked 'uv' @('venv', '--seed', '--python', '3.12', '.venv')
}
Invoke-Checked $projectPython @('-c', "import sys; assert sys.version_info[:2] == (3,12), 'Expected Python 3.12; existing environment was preserved'")
Invoke-Checked $projectPython @('-c', "import hashlib,pathlib; root=pathlib.Path.cwd(); entries=[line.split('  ',1) for line in (root/'FILES.sha256').read_text().splitlines()]; assert all(hashlib.sha256((root/name).read_bytes()).hexdigest()==sha for sha,name in entries), 'Source manifest mismatch'; print('Source manifest verified')")
Invoke-Checked 'uv' @('pip', 'install', '--python', $projectPython, '-r', 'requirements-dev.txt', 'boto3[crt]==1.44.23')
Invoke-Checked 'uv' @('pip', 'install', '--python', $projectPython, '--no-deps', '-e', '.')

# Keep SAM's own dependency constraints separate from the application test environment.
$samEnvironment = Join-Path $repoRoot 'build-tools\sam'
$samPython = Join-Path $samEnvironment 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $samPython)) {
    Invoke-Checked 'uv' @('venv', '--seed', '--python', '3.12', $samEnvironment)
}
Invoke-Checked $samPython @('-c', "import sys; assert sys.version_info[:2] == (3,12), 'Expected Python 3.12 for SAM; existing environment was preserved'")
Invoke-Checked 'uv' @('pip', 'install', '--python', $samPython, 'aws-sam-cli==1.175.0')
$samCommand = Join-Path $samEnvironment 'Scripts\sam.exe'
if (-not (Test-Path -LiteralPath $samCommand)) {
    throw 'SAM installation did not produce the expected command.'
}

# These settings apply only to this process and its children, not the global environment.
$env:PATH = "$(Join-Path $repoRoot '.venv\Scripts');$(Join-Path $samEnvironment 'Scripts');$env:PATH"
$env:AWS_PROFILE = $AwsProfile
$env:AWS_DEFAULT_REGION = 'us-east-2'
$env:AWS_EC2_METADATA_DISABLED = 'true'
$env:SAM_CLI_TELEMETRY = '0'

Invoke-Checked $projectPython @('--version')
Invoke-Checked $samCommand @('--version')
Invoke-Checked $projectPython @('-m', 'ruff', 'check', '.')
Invoke-Checked $projectPython @('-m', 'pytest', '-q')
Invoke-Checked (Join-Path $repoRoot '.venv\Scripts\cfn-lint.exe') @('template.yaml')
Invoke-Checked $samCommand @('build', '--template-file', 'template.yaml')
Write-Host 'WINDOWS_SETUP_OK: local validation and SAM build completed.'

if ($StartCodex) {
    Write-Host 'Starting MXC with workspace-write, session network access and on-request approvals.'
    Write-Host 'Existing user configuration, hooks and MCP servers are preserved.'
    $task = @"
Continue the authorized AWS demo deployment from this existing checkout.
Ordinary PowerShell has prepared Python 3.12, the pinned application environment,
an isolated SAM CLI 1.175.0, offline tests and the SAM build.
Use $projectPython for project commands and $samCommand for SAM commands.
Read docs/DEPLOYMENT.md and docs/DEPLOYMENT_STATUS.md. Do not re-clone this repository.

AWS profile: $AwsProfile
Expected account: $ExpectedAccount
Application region: us-east-2
ConcurrencyMode: account-pool
RetrievalMode: bm25
Keep the Free Plan, with US`$0 out of pocket. No advanced features or paid support.
Verify identity, current credits and service eligibility once before real usage.
Do not repeat toolkit setup, sign-in or quota requests when those checks pass.

The owner reported zero Titan embedding RPM. Do not retry that unavailable dependency.
Check the selected Nova Lite model's applied on-demand quotas before generation.
Build the real BM25 corpus snapshot with build-index --retrieval-mode bm25 and record
its exact SHA256. This is real source text, not a vector index or a Titan experiment.
Prepare and inspect the support-assistant-demo change set with RetrievalMode=bm25,
ModelCallsEnabled=false and ConcurrencyMode=account-pool,
then execute the documented demo deployment. Retain IAM API authentication, private
storage and scoped permissions. Upload the exact index using actual stack outputs.
After stack checks pass, test unsigned rejection, enable one signed live smoke test,
save the actual result and disable model calls. Report real stack status and evidence.

This session uses MXC with workspace-write and network access enabled. Git metadata
may remain protected by design; a Git commit is not needed to deploy this checkout.
Do not weaken filesystem protections or modify unrelated user files. If a specific
command still needs extra access, request only that command's required permission.
Keep credentials and private deployment evidence out of GitHub. Never invent results.
"@
    Invoke-Checked 'codex' @(
        '--sandbox', 'workspace-write',
        '--ask-for-approval', 'on-request',
        '-c', 'windows.sandbox=mxc',
        '-c', 'sandbox_workspace_write.network_access=true',
        $task
    )
}
