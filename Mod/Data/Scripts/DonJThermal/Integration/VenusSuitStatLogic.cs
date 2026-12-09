using System;
using System.Collections.Generic;
using Sandbox.Game;
using Sandbox.Game.Entities;
using Sandbox.Game.EntityComponents;
using VRage.Game.ModAPI;
using VRage.Utils;

namespace DonJThermal.Integration
{
    [MyStatLogicDescriptor(ScriptName)]
    public sealed class VenusSuitStatLogic : MySpaceStatEffect
    {
        public const string ScriptName = "DonJVenusReinforcedStats";
        public const string PermissionStatName = "DonJVenusMovementPermission";
        private readonly List<MyStatLogic> _native = new List<MyStatLogic>();

        public override void Init(IMyCharacter character, Dictionary<MyStringHash, MyEntityStat> stats, string scriptName)
        {
            MyEntityStat permission;
            if (!stats.TryGetValue(MyStringHash.GetOrCompute(PermissionStatName), out permission)
                || permission.MinValue != 0f || permission.MaxValue != 1f)
                throw new InvalidOperationException("Statistique de mobilité Vénus invalide.");
            string[] nativeScripts = VenusCharacterDefinitions.NativeScripts;
            if (nativeScripts == null)
                throw new InvalidOperationException("Les statistiques Vénus n'ont pas été préparées.");

            base.Init(character, stats, scriptName);
            var loaded = new HashSet<string>(StringComparer.Ordinal);
            foreach (string name in nativeScripts)
            {
                if (string.Equals(name, "SpaceStatEffect", StringComparison.Ordinal) || !loaded.Add(name))
                    continue;
                if (string.Equals(name, ScriptName, StringComparison.Ordinal))
                    throw new InvalidOperationException("Référence cyclique des statistiques Vénus.");
                MyStatLogic native = MyStatLogicFactory.Instance.CreateStatLogicInstance(name);
                if (native == null)
                    throw new InvalidOperationException("Statistique native introuvable : " + name);
                _native.Add(native);
                native.Init(character, stats, name);
                Copy(native.StatActions, StatActions);
                Copy(native.StatRegenModifiers, StatRegenModifiers);
                Copy(native.StatEfficiencyModifiers, StatEfficiencyModifiers);
            }
            RestrictMovement(StatActions);
        }

        internal static void RestrictMovement(Dictionary<string, MyStatAction> actions)
        {
            var blocked = new MyStatAction
            {
                StatId = MyStringHash.GetOrCompute(PermissionStatName),
                Cost = 2f,
                AmountToActivate = 2f,
                CanPerformWithout = false
            };
            actions["Jump"] = blocked;
            actions["Run"] = blocked;
            actions["Sprint"] = blocked;
        }

        private static void Copy<T>(Dictionary<string, T> source, Dictionary<string, T> target)
        {
            foreach (KeyValuePair<string, T> entry in source)
            {
                if (entry.Key == "Jump" || entry.Key == "Run" || entry.Key == "Sprint")
                    continue;
                if (target.ContainsKey(entry.Key))
                    throw new InvalidOperationException("Actions de statistiques incompatibles : " + entry.Key);
                target.Add(entry.Key, entry.Value);
            }
        }

        protected override void OnCharacterChanged(IMyCharacter oldCharacter)
        {
            base.OnCharacterChanged(oldCharacter);
            foreach (MyStatLogic native in _native)
                native.Character = Character;
        }

        public override void Update()
        {
            base.Update();
            foreach (MyStatLogic native in _native)
                native.Update();
        }

        public override void Update10()
        {
            base.Update10();
            foreach (MyStatLogic native in _native)
                native.Update10();
        }

        public override void Update100()
        {
            base.Update100();
            foreach (MyStatLogic native in _native)
                native.Update100();
        }

        public override void Close()
        {
            try
            {
                foreach (MyStatLogic native in _native)
                    native.Close();
            }
            finally
            {
                _native.Clear();
                base.Close();
            }
        }
    }
}
