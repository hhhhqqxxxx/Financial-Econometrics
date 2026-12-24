$ErrorActionPreference='Stop'
$env:LANG='en_US.UTF-8'
$env:LC_ALL='English_United States.utf8'
Push-Location $PSScriptRoot
try {
  & Rscript --vanilla run.R @args
  if ($LASTEXITCODE -ne 0) {throw "R exit $LASTEXITCODE"}
} finally {Pop-Location}

