[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $GameRoot,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string] $GameVersion,

    [string] $OutputRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Je n'extrais que la définition vanilla dont j'ai vérifié la structure.
$resolvedGame = (Resolve-Path -LiteralPath $GameRoot).ProviderPath
$resolvedOutput = (Resolve-Path -LiteralPath $OutputRoot).ProviderPath
$sourcePath = Join-Path $resolvedGame 'Content/Data/Hud/Default.sbc'
$outputPath = Join-Path $resolvedOutput 'Mod/Data/Hud/Default.sbc'
$reportPath = Join-Path $resolvedOutput 'docs/HudOverride.diff.json'
if ($resolvedOutput -eq $resolvedGame -or $resolvedOutput.StartsWith(
        $resolvedGame.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar,
        [StringComparison]::OrdinalIgnoreCase)) {
    throw "Le dossier de sortie doit se trouver hors de l’installation Steam."
}

$namespace = 'http://www.w3.org/2001/XMLSchema-instance'
$sourceHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash
$source = New-Object System.Xml.XmlDocument
$source.Load($sourcePath)
$root = $source.DocumentElement
if ($root.Name -cne 'Definitions') {
    throw 'La racine Definitions du fichier HUD est introuvable.'
}

$definitions = @($root.SelectNodes('Definition[Id/TypeId="HudDefinition" and Id/SubtypeId="Default"]') |
    Where-Object { $_.GetAttribute('type', $namespace) -ceq 'MyObjectBuilder_HudDefinition' })
if ($definitions.Count -ne 1) {
    throw 'Le fichier doit contenir exactement une définition HudDefinition/Default.'
}

$definition = $definitions[0]
$thermalStyles = 'StatStyles/StatStyle[StatId="environment_temperature_level"]'
$controls = @($definition.SelectNodes('StatControls/StatControl'))
$affectedControls = @($controls | Where-Object { $_.SelectNodes($thermalStyles).Count -ne 0 })
$allReferences = $definition.SelectNodes('.//StatId[text()="environment_temperature_level"]')
$expectedText = @('TemperatureFreeze', 'TemperatureCold', 'TemperatureWarm', 'TemperatureHot', 'TemperatureInferno')

if ($affectedControls.Count -ne 2 -or $allReferences.Count -ne 60) {
    throw 'Structure thermique inattendue dans le HUD standard.'
}

$removed = foreach ($control in $affectedControls) {
    $styles = @($control.SelectNodes($thermalStyles))
    $oxygenCount = $control.SelectNodes('StatStyles/StatStyle[StatId="environment_oxygen_level"]').Count
    if ($styles.Count -ne 10 -or $oxygenCount -ne 6) {
        throw "Les styles de température ou d’oxygène ne correspondent plus à la structure vérifiée."
    }

    $icons = @($styles | Where-Object { $_.GetAttribute('type', $namespace) -ceq 'MyObjectBuilder_ImageStatVisualStyle' `
                -and $_.SelectSingleNode('Texture[text()="TemperatureIcon"]') })
    if ($icons.Count -ne 5) {
        throw 'Le groupe de cinq icônes de température attendu est introuvable.'
    }

    foreach ($label in $expectedText) {
        $textNode = 'Text[text()="{LOC:' + $label + '}"]'
        $labels = @($styles | Where-Object { $_.GetAttribute('type', $namespace) -ceq 'MyObjectBuilder_TextStatVisualStyle' `
                    -and $_.SelectSingleNode($textNode) })
        if ($labels.Count -ne 1) {
            throw "Libellé thermique introuvable ou en double : $label"
        }
    }

    foreach ($style in $styles) {
        if ($style.SelectSingleNode('.//StatId[text()="environment_oxygen_level"]')) {
            throw "Un style de température référence aussi l’oxygène."
        }

        $visual = $style.SelectSingleNode('Text|Texture').InnerText
        [ordered] @{
            Operation = 'Suppression'
            XPath = '/Definitions/Definition/StatControls/StatControl[' + ([array]::IndexOf($controls, $control) + 1) `
                + ']/StatStyles/StatStyle[' + ($style.SelectNodes('preceding-sibling::StatStyle').Count + 1) + ']'
            StatId = 'environment_temperature_level'
            Visual = $visual
            ConditionsThermiques = $style.SelectNodes('.//StatId[text()="environment_temperature_level" and not(parent::StatStyle)]').Count
        }
    }
}

# Je conserve les attributs de la racine et tout le contenu indépendant de la température.
$override = [System.Xml.XmlDocument] $source.CloneNode($true)
$outputDefinition = @($override.DocumentElement.SelectNodes('Definition[Id/TypeId="HudDefinition" and Id/SubtypeId="Default"]') |
    Where-Object { $_.GetAttribute('type', $namespace) -ceq 'MyObjectBuilder_HudDefinition' })[0]
foreach ($other in @($override.DocumentElement.SelectNodes('*'))) {
    if ($other -ne $outputDefinition) {
        [void] $override.DocumentElement.RemoveChild($other)
    }
}

foreach ($style in @($outputDefinition.SelectNodes('StatControls/StatControl/' + $thermalStyles))) {
    [void] $style.ParentNode.RemoveChild($style)
}

$references = $outputDefinition.SelectNodes('.//StatId[text()="environment_temperature_level"]')
$visuals = $outputDefinition.SelectNodes('.//Texture[text()="TemperatureIcon"] | .//Text[starts-with(text(), "{LOC:Temperature")]')
if ($references.Count -ne 0 -or $visuals.Count -ne 0) {
    throw 'Il reste un contrôle thermique hors des styles vérifiés.'
}

$oxygenXPath = './/StatStyle[StatId="environment_oxygen_level"]'
$oxygenBefore = @($definition.SelectNodes($oxygenXPath) | ForEach-Object { $_.OuterXml })
$oxygenAfter = @($outputDefinition.SelectNodes($oxygenXPath) | ForEach-Object { $_.OuterXml })
if ($oxygenBefore.Count -ne 12 -or ($oxygenBefore -join "`n") -cne ($oxygenAfter -join "`n")) {
    throw "Les contrôles d’oxygène ont changé."
}

$steamBuildId = $null
$manifest = Join-Path (Split-Path -Parent (Split-Path -Parent $resolvedGame)) 'appmanifest_244850.acf'
if (Test-Path -LiteralPath $manifest -PathType Leaf) {
    $match = [regex]::Match((Get-Content -Raw -LiteralPath $manifest), '"buildid"\s*"(\d+)"')
    if ($match.Success) {
        $steamBuildId = $match.Groups[1].Value
    }
}

[void] [IO.Directory]::CreateDirectory((Split-Path -Parent $outputPath))
[void] [IO.Directory]::CreateDirectory((Split-Path -Parent $reportPath))
$settings = New-Object System.Xml.XmlWriterSettings
$settings.Indent = $true
$settings.Encoding = New-Object System.Text.UTF8Encoding($false)
$settings.NewLineChars = "`n"
$writer = [System.Xml.XmlWriter]::Create($outputPath, $settings)
try {
    $override.Save($writer)
} finally {
    $writer.Dispose()
}

$report = [ordered] @{
    VersionJeu = $GameVersion
    BuildSteam = $steamBuildId
    Source = 'Content/Data/Hud/Default.sbc'
    SourceSHA256 = $sourceHash
    Definition = 'HudDefinition/Default'
    Sortie = 'Mod/Data/Hud/Default.sbc'
    SortieSHA256 = (Get-FileHash -LiteralPath $outputPath -Algorithm SHA256).Hash
    StylesOxygeneConserves = $oxygenAfter.Count
    Diff = @($removed)
}
[IO.File]::WriteAllText($reportPath, ($report | ConvertTo-Json -Depth 4) + "`n", $settings.Encoding)
Write-Output "$outputPath ($($removed.Count) styles thermiques retirés, $($oxygenAfter.Count) styles d’oxygène conservés)"
Write-Output $reportPath
