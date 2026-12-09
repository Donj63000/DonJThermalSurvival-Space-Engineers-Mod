using System;
using System.Collections.Generic;
using DonJThermal.Core;
using Sandbox.Common.ObjectBuilders;
using Sandbox.Game.Entities;
using Sandbox.Game.EntityComponents;
using Sandbox.ModAPI;
using VRage;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ObjectBuilders;
using VRage.Game.ObjectBuilders.ComponentSystem;
using VRage.ModAPI;
using VRage.Utils;

namespace DonJThermal.Integration
{
    [MySessionComponentDescriptor(MyUpdateOrder.NoUpdate)]
    public sealed class VenusCharacterDefinitions : MySessionComponentBase
    {
        private MyContainerDefinition _container;
        private List<MyContainerDefinition.DefaultComponent> _originalComponents;
        private List<MyContainerDefinition.DefaultComponent> _installedComponents;
        private EntityFlags? _originalFlags;
        private EntityFlags? _installedFlags;
        private MyEntityStatComponentDefinition _stats;
        private List<MyDefinitionId> _originalStats;
        private List<string> _originalScripts;
        private List<MyDefinitionId> _installedStats;
        private List<string> _installedScripts;

        internal static string[] NativeScripts { get; private set; }

        public override void LoadData()
        {
            MyContainerDefinition source;
            MyContainerDefinition target;
            MyStringHash sourceSubtype = MyStringHash.GetOrCompute("Default_Astronaut");
            MyStringHash targetSubtype = MyStringHash.GetOrCompute(SuitThermalProfile.VenusSubtypeId);
            if (!MyComponentContainerExtension.TryGetContainerDefinition(typeof(MyObjectBuilder_Character), sourceSubtype, out source)
                || !MyComponentContainerExtension.TryGetContainerDefinition(typeof(MyObjectBuilder_Character), targetSubtype, out target)
                || ReferenceEquals(source, target) || source.DefaultComponents == null)
                throw new InvalidOperationException("Conteneurs de personnage Vénus ou astronaute introuvables.");

            var components = new List<MyContainerDefinition.DefaultComponent>();
            MyEntityStatComponentDefinition sourceStats = null;
            foreach (MyContainerDefinition.DefaultComponent component in source.DefaultComponents)
            {
                if (component == null || !component.IsValid())
                    continue;

                MyStringHash componentSubtype = component.SubtypeId ?? sourceSubtype;
                if (component.BuilderType == typeof(MyObjectBuilder_CharacterStatComponent))
                {
                    MyComponentDefinitionBase definition;
                    if (!MyComponentContainerExtension.TryGetComponentDefinition(component.BuilderType, componentSubtype, out definition))
                        throw new InvalidOperationException("Statistiques de l'astronaute natif introuvables.");
                    sourceStats = definition as MyEntityStatComponentDefinition;
                    componentSubtype = targetSubtype;
                }
                components.Add(new MyContainerDefinition.DefaultComponent
                {
                    BuilderType = component.BuilderType,
                    InstanceType = component.InstanceType,
                    ForceCreate = component.ForceCreate,
                    SubtypeId = componentSubtype
                });
            }
            MyComponentDefinitionBase targetDefinition;
            if (sourceStats == null || sourceStats.Stats == null || sourceStats.Scripts == null
                || !sourceStats.Scripts.Contains("SpaceStatEffect")
                || !MyComponentContainerExtension.TryGetComponentDefinition(typeof(MyObjectBuilder_CharacterStatComponent), targetSubtype, out targetDefinition))
                throw new InvalidOperationException("La combinaison Vénus nécessite les statistiques natives de l'astronaute.");
            var targetStats = targetDefinition as MyEntityStatComponentDefinition;
            if (targetStats == null || ReferenceEquals(targetStats, sourceStats))
                throw new InvalidOperationException("Définition isolée des statistiques Vénus introuvable.");

            var stats = new List<MyDefinitionId>(sourceStats.Stats);
            var permission = new MyDefinitionId(typeof(MyObjectBuilder_EntityStat), VenusSuitStatLogic.PermissionStatName);
            if (!stats.Contains(permission))
                stats.Add(permission);
            var scripts = new List<string> { VenusSuitStatLogic.ScriptName };
            NativeScripts = sourceStats.Scripts.ToArray();
            _stats = targetStats;
            _originalStats = targetStats.Stats;
            _originalScripts = targetStats.Scripts;
            _installedStats = stats;
            _installedScripts = scripts;
            targetStats.Stats = stats;
            targetStats.Scripts = scripts;

            _container = target;
            _originalComponents = target.DefaultComponents;
            _installedComponents = components;
            target.DefaultComponents = components;
            _originalFlags = target.Flags;
            _installedFlags = source.Flags;
            target.Flags = source.Flags;
        }

        public override void BeforeStart()
        {
            if (!MyAPIGateway.Utilities.IsDedicated)
                MyTexts.LoadTexts(ModContext.ModPathData + "\\Localization");
        }

        protected override void UnloadData()
        {
            if (_container != null && ReferenceEquals(_container.DefaultComponents, _installedComponents))
                _container.DefaultComponents = _originalComponents;
            if (_container != null && _container.Flags == _installedFlags)
                _container.Flags = _originalFlags;
            _container = null;
            _originalComponents = null;
            _installedComponents = null;
            _originalFlags = null;
            _installedFlags = null;
            if (_stats != null && ReferenceEquals(_stats.Stats, _installedStats))
                _stats.Stats = _originalStats;
            if (_stats != null && ReferenceEquals(_stats.Scripts, _installedScripts))
                _stats.Scripts = _originalScripts;
            _stats = null;
            _originalStats = null;
            _originalScripts = null;
            _installedStats = null;
            _installedScripts = null;
            NativeScripts = null;
        }
    }
}
