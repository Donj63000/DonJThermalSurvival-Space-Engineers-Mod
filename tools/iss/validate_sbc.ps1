<#
    Je charge les vrais serialiseurs .NET Framework du jeu, sans lancer Steam.
    Depuis la racine du depot, sous Windows PowerShell 5.1 x64 :
    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File tools/iss/validate_sbc.ps1
    Ce test ne produit aucun fichier et fonctionne aussi avec -Files chemin.sbc.
#>
[CmdletBinding()]
param(
    [string] $Bin = 'C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Bin64',
    [string[]] $Files
)
if (-not $Files) {
    $Files = @(
        "$PSScriptRoot\..\..\artifacts\iss\Venera\Data\Prefabs\DonJ_ISS_R04.sbc",
        "$PSScriptRoot\..\..\artifacts\iss\ISS R04 - DonJ\bp.sbc"
    )
}

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Desktop' -or -not [Environment]::Is64BitProcess) {
    throw 'Utiliser Windows PowerShell 5.1 x64 (powershell.exe).'
}

# L'enregistrement de la classe de base est indispensable pour les xsi:type
# des composants, des blocs et des raccourcis des sieges de pilotage.
$assemblies = foreach ($dll in 'VRage.Math','VRage','VRage.Game','Sandbox.Common','SpaceEngineers.ObjectBuilders') {
    [Reflection.Assembly]::LoadFrom((Join-Path $Bin "$dll.dll"))
}
[VRage.Utils.MyLog]::Default = [VRage.Utils.MyLog]::new($false)
[VRage.MyXmlSerializerManager]::RegisterSerializableBaseType([VRage.ObjectBuilders.MyObjectBuilder_Base])
foreach ($lib in $assemblies) {
    [VRage.ObjectBuilders.MyObjectBuilderType]::RegisterFromAssembly($lib, $true)
    [VRage.MyXmlSerializerManager]::RegisterFromAssembly($lib)
}
$serializer = [VRage.MyXmlSerializerManager]::GetOrCreateSerializer([VRage.Game.MyObjectBuilder_Definitions])
$sandbox = [Reflection.Assembly]::LoadFrom((Join-Path $Bin 'Sandbox.Game.dll'))
$remapType = $sandbox.GetType('Sandbox.Game.Entities.MyEntityIdRemapHelper', $true)
$xsi = 'http://www.w3.org/2001/XMLSchema-instance'
# PowerShell ne distingue pas X de x sur le vecteur VRage.
$xyz = foreach ($a in 'X','Y','Z') { [VRage.SerializableVector3I].GetField($a) }

foreach ($file in $Files) {
    $path = (Resolve-Path -LiteralPath $file).ProviderPath
    $stream = [IO.File]::OpenRead($path)
    try {
        $game = $serializer.Deserialize($stream)
        $stream.Position = 0
        $xml = [Xml.XmlDocument]::new()
        $xml.XmlResolver = $null
        $xml.Load($stream)
    } finally {
        $stream.Dispose()
    }

    $expected = $xml.SelectNodes('/Definitions/*/*/CubeGrids/CubeGrid')
    if ($xml.Definitions.Prefabs) {
        $grids = $game.Prefabs[0].CubeGrids
    } else {
        $grids = $game.ShipBlueprints[0].CubeGrids
    }
    if ($grids.Count -ne 4 -or $expected.Count -ne 4) {
        throw "$path - quatre grilles attendues."
    }

    $roles = $stacks = $slots = $pilots = $docks = $chutes = 0
    $types = @{}
    for ($i = 0; $i -lt 4; $i++) {
        $grid = $grids[$i]
        $src = $expected[$i]
        $raw = $src.CubeBlocks.ChildNodes
        if ($grid.CubeBlocks.Count -ne $raw.Count -or $raw.Count -eq 0 -or
            $grid.IsStatic -ne ($i -eq 0) -or $grid.DisplayName -cne $src.DisplayName -or
            $grid.BlockGroups.Count -ne $src.BlockGroups.ChildNodes.Count) {
            throw "$path - grille $i incomplete ou incorrecte."
        }
        # Je parcours les enfants en ordre de lecture, sans recherche par position
        # dans la liste XML chainee des milliers de blocs.
        $index = 0
        foreach ($node in $raw) {
            $b = $grid.CubeBlocks[$index++]
            $at = "$($grid.DisplayName), bloc $index"
            $kind = $node.GetAttribute('type', $xsi)
            $types[$kind] = $true
            if ($b.GetType().Name -cne $kind -or [string]$b.SubtypeName -cne [string]$node.SubtypeName -or
                $b.EntityId -ne [long]$node.EntityId -or $xyz[0].GetValue($b.Min) -ne $node.Min.x -or
                $xyz[1].GetValue($b.Min) -ne $node.Min.y -or $xyz[2].GetValue($b.Min) -ne $node.Min.z -or
                [string]$b.BlockOrientation.Forward -cne $node.BlockOrientation.Forward -or
                [string]$b.BlockOrientation.Up -cne $node.BlockOrientation.Up) {
                throw "$at - type, variante, identifiant ou pose non restitues ($kind)."
            }
            if ($node.CustomName -and $node.CustomName -cne $b.CustomName) {
                throw "$at - nom absent ou incorrect."
            }
            if ($node.ComponentContainer) {
                $j = 0
                foreach ($entry in $node.ComponentContainer.Components.ChildNodes) {
                    $part = $b.ComponentContainer.Components[$j++].Component
                    if ($part.GetType().Name -cne $entry.Component.GetAttribute('type', $xsi)) {
                        throw "$at - composant de type incorrect."
                    }
                    if ($entry.TypeId -eq 'MyModStorageComponent') {
                        $tag = $entry.Component.Storage.dictionary.item
                        if ($part.Storage.Dictionary[[guid]$tag.Key] -cne $tag.Value) {
                            throw "$at - role absent ou incorrect."
                        }
                        $roles++
                    } elseif ($entry.TypeId -eq 'MyInventoryBase') {
                        $n = 0
                        foreach ($stack in $entry.Component.Items.ChildNodes) {
                            $actual = $part.Items[$n++]
                            if ($actual.PhysicalContent.SubtypeName -cne $stack.PhysicalContent.SubtypeName -or
                                $actual.Amount.ToString() -ne $stack.Amount) {
                                throw "$at - contenu de l'inventaire incorrect."
                            }
                            $stacks++
                        }
                    }
                }
            }
            if ($node.Toolbar.Slots.ChildNodes.Count -gt 0) {
                if ($b.GetType().Name -eq 'MyObjectBuilder_Cockpit') { $pilots++ }
                $n = 0
                foreach ($key in $node.Toolbar.Slots.ChildNodes) {
                    $slot = $b.Toolbar.Slots[$n++]
                    if ($slot.Index -ne [int]$key.Index -or $slot.Data._Action -cne $key.Data.Action -or
                        $slot.Data.BlockEntityId -ne [long]$key.Data.BlockEntityId -or
                        $slot.Data.GroupName -cne $key.Data.GroupName) {
                        throw "$at - raccourci $n incorrect."
                    }
                    $slots++
                }
            }
            if ($node.ConnectedEntityId) {
                if (-not $b.Connected -or $b.ConnectedEntityId -ne [long]$node.ConnectedEntityId) {
                    throw "$at - lien des connecteurs perdu."
                }
                $docks++
            }
            if ($node.AutoDeploy) {
                if (-not $b.AutoDeploy -or $b.DeployHeight -ne [float]$node.DeployHeight) {
                    throw "$at - reglage de parachute perdu."
                }
                $chutes++
            }
            foreach ($value in 'FilledRatio','CurrentStoredPower') {
                if ($node.$value -and [Math]::Abs($b.$value - [double]$node.$value) -gt 0.00001) {
                    throw "$at - valeur $value incorrecte."
                }
            }
        }
    }
    if ($pilots -ne 5 -or $slots -lt 108 -or $roles -eq 0 -or $stacks -eq 0 -or
        $docks -ne 6 -or $chutes -ne 30) {
        throw "$path - equipements ISS incomplets."
    }
    # La lecture XML seule accepte des barres manquantes que le jeu refuse
    # lorsqu'il remappe les controleurs. Je reproduis cette etape en memoire.
    $helper = [Activator]::CreateInstance($remapType, $true)
    foreach ($grid in $grids) { $grid.Remap($helper) }
    $mapped = $helper.GetRemapInfo()
    $i = 0
    foreach ($grid in $grids) {
        $old = [long]$expected[$i++].EntityId
        if ($grid.EntityId -eq $old -or $mapped[$old] -ne $grid.EntityId) {
            throw "$path - identifiant de grille non remappe."
        }
    }
    $counts = ($grids | ForEach-Object { $_.CubeBlocks.Count }) -join ' + '
    Write-Output "$path - OK, $counts blocs, $($types.Count) types, $roles roles, $stacks lots, $slots raccourcis, $docks prises, $chutes parachutes, $($mapped.Count) identifiants remappes."
}
