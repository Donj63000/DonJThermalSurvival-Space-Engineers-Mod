[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $GameRoot
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$projectRoot = Split-Path -Parent $PSScriptRoot
$generator = Join-Path $projectRoot 'tools/Build-HudOverride.ps1'
$sourceHud = Join-Path $GameRoot 'Content/Data/Hud/Default.sbc'
$temporaryDirectory = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$testRoot = Join-Path $temporaryDirectory ('DonJThermalHudTest-' + [guid]::NewGuid().ToString('N'))
[void] [IO.Directory]::CreateDirectory($testRoot)

try {
    $generatedHud = Join-Path $testRoot 'Mod/Data/Hud/Default.sbc'
    $reportPath = Join-Path $testRoot 'docs/HudOverride.diff.json'
    & $generator -GameRoot $GameRoot -GameVersion '1.211.019' -OutputRoot $testRoot
    $sourceHash = (Get-FileHash -LiteralPath $sourceHud -Algorithm SHA256).Hash
    $outputHash = (Get-FileHash -LiteralPath $generatedHud -Algorithm SHA256).Hash
    $report = Get-Content -Raw -LiteralPath $reportPath | ConvertFrom-Json

    if ($report.SourceSHA256 -cne $sourceHash -or $report.SortieSHA256 -cne $outputHash `
        -or $report.Diff.Count -ne 20 -or $report.StylesOxygeneConserves -ne 12) {
        throw 'Provenance ou diff semantique incorrect.'
    }

    # Je rejoue le diff dans la version source et compare chaque champ de la definition.
    $sourceXml = New-Object System.Xml.XmlDocument
    $sourceXml.Load($sourceHud)
    for ($index = $report.Diff.Count - 1; $index -ge 0; $index--) {
        $change = $report.Diff[$index]
        $element = $sourceXml.SelectSingleNode($change.XPath)
        if ($null -eq $element -or $element.StatId -cne 'environment_temperature_level') {
            throw "Le diff ne pointe pas vers un style thermique : $($change.XPath)"
        }
        [void] $element.ParentNode.RemoveChild($element)
    }

    $outputXml = New-Object System.Xml.XmlDocument
    $outputXml.Load($generatedHud)
    $definitionXPath = '/Definitions/Definition[Id/TypeId="HudDefinition" and Id/SubtypeId="Default"]'
    $expectedXml = $sourceXml.SelectSingleNode($definitionXPath).OuterXml.Replace("`r`n", "`n")
    $actualXml = $outputXml.SelectSingleNode($definitionXPath).OuterXml.Replace("`r`n", "`n")
    if ($expectedXml -cne $actualXml -or $outputXml.DocumentElement.SelectNodes('*').Count -ne 1) {
        throw 'Des champs exterieurs au diff ont change.'
    }

    # Une definition differente doit echouer avant toute ecriture du paquet precedent.
    $invalidRoot = Join-Path $testRoot 'fake/steamapps/common/SpaceEngineers'
    $invalidHud = Join-Path $invalidRoot 'Content/Data/Hud/Default.sbc'
    [void] [IO.Directory]::CreateDirectory((Split-Path -Parent $invalidHud))
    $sourceXml.Save($invalidHud)
    $rejected = $false
    try {
        & $generator -GameRoot $invalidRoot -GameVersion '1.211.019' -OutputRoot $testRoot
    } catch {
        if ($_.Exception.Message -notlike 'Structure thermique inattendue*') {
            throw
        }
        $rejected = $true
    }

    if (!$rejected -or (Get-FileHash -LiteralPath $generatedHud -Algorithm SHA256).Hash -cne $outputHash) {
        throw 'La structure modifiee a ete acceptee ou a ecrase le paquet existant.'
    }

    Write-Output 'HUD standard valide : diff rejouable, oxygene conserve, structure inconnue rejetee.'
} finally {
    $resolvedTestRoot = (Resolve-Path -LiteralPath $testRoot).ProviderPath
    if ($resolvedTestRoot.StartsWith($temporaryDirectory, [StringComparison]::OrdinalIgnoreCase) `
        -and (Split-Path -Leaf $resolvedTestRoot) -like 'DonJThermalHudTest-*') {
        Remove-Item -LiteralPath $resolvedTestRoot -Recurse -Force
    }
}
