param(
    [string] $GameRoot = "${env:ProgramFiles(x86)}\Steam\steamapps\common\SpaceEngineers",
    [string] $ModAssembly = (Join-Path $PSScriptRoot '..\bin\Release\net48\DonJThermalSurvival.dll')
)

#Requires -Version 7.0
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$binPath = Join-Path (Resolve-Path -LiteralPath $GameRoot).Path 'Bin64'
$modPath = (Resolve-Path -LiteralPath $ModAssembly).Path

# Je charge les contrats de la véritable ModAPI sans démarrer le moteur.
foreach ($name in @('VRage.Library', 'VRage.Math', 'VRage', 'VRage.Game')) {
    [void][Reflection.Assembly]::LoadFrom((Join-Path $binPath "$name.dll"))
}

if (-not ('DonJDamageTestProxy' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Reflection;

public class DonJDamageTestProxy : DispatchProxy
{
    public long TestEntityId { get; set; }

    protected override object Invoke(MethodInfo method, object[] arguments)
    {
        if (method.Name == "get_EntityId")
            return TestEntityId;
        throw new NotSupportedException(method.Name);
    }
}
'@
}

$assembly = [Reflection.Assembly]::LoadFrom($modPath)
$filterType = $assembly.GetType('DonJThermal.Integration.NativeThermalDamageFilter', $true)
$filter = [Activator]::CreateInstance($filterType, $true)
$method = $filterType.GetMethod('BeforeDamage')
$managed = [Reflection.DispatchProxy]::Create([VRage.Game.ModAPI.IMyCharacter], [DonJDamageTestProxy])
$managed.TestEntityId = 42
$other = [Reflection.DispatchProxy]::Create([VRage.Game.ModAPI.IMyCharacter], [DonJDamageTestProxy])
$other.TestEntityId = 50
$filterType.GetProperty('Active').SetValue($filter, $true)
[void]$filterType.GetMethod('Add').Invoke($filter, @([long]42))

function Assert-DamageAmount {
    param([object] $Target, [VRage.Utils.MyStringHash] $DamageType, [float] $Expected, [string] $Scenario)

    $information = [Activator]::CreateInstance([VRage.Game.ModAPI.MyDamageInformation])
    $information.Amount = 1.0
    $information.Type = $DamageType
    $arguments = [object[]]@($Target, $information)
    [void]$method.Invoke($filter, $arguments)
    if ($arguments[1].Amount -ne $Expected) {
        throw "$Scenario — attendu $Expected, obtenu $($arguments[1].Amount)."
    }
}

$temperature = [VRage.Game.MyDamageType]::Temperature
Assert-DamageAmount $managed $temperature 0 'Température native sur corps suivi'
Assert-DamageAmount $other $temperature 1 'Température native sur corps hors suivi'
Assert-DamageAmount ([object]::new()) $temperature 1 'Température native sur une autre entité'
foreach ($name in @('Fall', 'Asphyxia', 'Bullet', 'Hunger', 'Radiation', 'DonJ_Thermal')) {
    Assert-DamageAmount $managed ([VRage.Utils.MyStringHash]::GetOrCompute($name)) 1 $name
}
[void]$filterType.GetMethod('Remove').Invoke($filter, @([long]42))
Assert-DamageAmount $managed $temperature 1 'Après retrait du suivi'
[void]$filterType.GetMethod('Add').Invoke($filter, @([long]42))
[void]$filterType.GetMethod('Stop').Invoke($filter, @())
Assert-DamageAmount $managed $temperature 1 'Après déchargement'

Write-Output 'Filtre natif vérifié contre la ModAPI installée (11 cas).'
