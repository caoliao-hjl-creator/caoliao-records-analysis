$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$rawArgs = @($args)

if ($rawArgs.Count -lt 1) {
  throw 'Usage: run_python.ps1 <script> [args...]'
}

$Script = [string]$rawArgs[0]
$ScriptArgs = @()
if ($rawArgs.Count -gt 1) {
  $ScriptArgs = [string[]]$rawArgs[1..($rawArgs.Count - 1)]
}

function Resolve-SkillScript {
  param(
    [Parameter(Mandatory = $true)]
    [string]$Value
  )

  if ([System.IO.Path]::IsPathRooted($Value)) {
    if (Test-Path $Value -PathType Leaf) {
      return (Resolve-Path $Value).Path
    }

    throw "Python script not found: $Value"
  }

  $candidates = @(
    (Join-Path $scriptDir $Value),
    (Join-Path $scriptDir "$Value.py")
  )

  foreach ($candidate in $candidates) {
    if (Test-Path $candidate -PathType Leaf) {
      return (Resolve-Path $candidate).Path
    }
  }

  throw "Python script not found: $Value. Expected an absolute path or a file under $scriptDir."
}

function New-InvocationSpec {
  param(
    [Parameter(Mandatory = $true)]
    [string]$Executable,

    [string[]]$PrefixArgs = @()
  )

  return [PSCustomObject]@{
    Executable = $Executable
    PrefixArgs = @($PrefixArgs)
  }
}

function Resolve-ConfiguredPython {
  $variableNames = @(
    'CAOLIAO_SKILLS_PYTHON',
    'CAOLIAO_RECORDS_PYTHON',
    'SKILL_PYTHON',
    'PYTHON',
    'PYTHON3'
  )

  foreach ($name in $variableNames) {
    $value = [Environment]::GetEnvironmentVariable($name)
    if ([string]::IsNullOrWhiteSpace($value)) {
      continue
    }

    if (Test-Path $value -PathType Leaf) {
      return New-InvocationSpec -Executable ((Resolve-Path $value).Path)
    }

    $command = Get-Command $value -ErrorAction SilentlyContinue
    if ($command) {
      return New-InvocationSpec -Executable $command.Source
    }
  }

  return $null
}

function Resolve-CommandPython {
  foreach ($commandName in @('python3', 'python')) {
    $command = Get-Command $commandName -ErrorAction SilentlyContinue
    if ($command) {
      return New-InvocationSpec -Executable $command.Source
    }
  }

  $pyCommand = Get-Command py -ErrorAction SilentlyContinue
  if ($pyCommand) {
    return New-InvocationSpec -Executable $pyCommand.Source -PrefixArgs @('-3')
  }

  return $null
}

function Resolve-WindowsPython {
  $candidates = New-Object System.Collections.Generic.List[object]

  if ($env:LOCALAPPDATA) {
    $launcherPath = Join-Path $env:LOCALAPPDATA 'Programs\Python\Launcher\py.exe'
    $candidates.Add((New-InvocationSpec -Executable $launcherPath -PrefixArgs @('-3')))

    $localPythonRoot = Join-Path $env:LOCALAPPDATA 'Programs\Python'
    if (Test-Path $localPythonRoot -PathType Container) {
      Get-ChildItem $localPythonRoot -Directory -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending |
        ForEach-Object {
          $candidates.Add((New-InvocationSpec -Executable (Join-Path $_.FullName 'python.exe')))
        }
    }
  }

  foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
    if ([string]::IsNullOrWhiteSpace($base)) {
      continue
    }

    Get-ChildItem $base -Directory -Filter 'Python*' -ErrorAction SilentlyContinue |
      Sort-Object Name -Descending |
      ForEach-Object {
        $candidates.Add((New-InvocationSpec -Executable (Join-Path $_.FullName 'python.exe')))
      }
  }

  foreach ($candidate in $candidates) {
    if (Test-Path $candidate.Executable -PathType Leaf) {
      $candidate.Executable = (Resolve-Path $candidate.Executable).Path
      return $candidate
    }
  }

  return $null
}

function Resolve-PythonInvocation {
  foreach ($resolver in @(
      ${function:Resolve-ConfiguredPython},
      ${function:Resolve-WindowsPython},
      ${function:Resolve-CommandPython}
    )) {
    $spec = & $resolver
    if ($spec) {
      return $spec
    }
  }

  throw @"
Python 3 runtime was not found.

Try one of these fixes:
- Set CAOLIAO_SKILLS_PYTHON to a Python executable path visible to the current client
- Ensure the current shell can resolve python3, python, or py
- If the client gates external runtimes, request reusable approval for this wrapper instead of approving one-off py.exe commands
"@
}

$resolvedScript = Resolve-SkillScript -Value $Script
$python = Resolve-PythonInvocation

& $python.Executable @($python.PrefixArgs + @($resolvedScript) + $ScriptArgs)
exit $LASTEXITCODE
