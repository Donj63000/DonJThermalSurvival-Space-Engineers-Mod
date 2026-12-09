using System;
using System.Collections.Generic;
using Sandbox.Definitions;
using VRage.Game;
using VRage.Game.ModAPI;
using VRage.Game.ModAPI.Interfaces;
using VRage.Utils;

namespace DonJThermal.Integration
{
    internal sealed class NativeThermalDamageFilter
    {
        private readonly HashSet<long> _managedCharacters =
            new HashSet<long>();

        public bool Active { get; set; }

        public void Add(long characterEntityId)
        {
            _managedCharacters.Add(characterEntityId);
        }

        public void Remove(long characterEntityId)
        {
            _managedCharacters.Remove(characterEntityId);
        }

        public void BeforeDamage(
            object target,
            ref MyDamageInformation information)
        {
            if (!Active)
                return;

            var character = target as IMyCharacter;

            if (character == null
                || !_managedCharacters.Contains(character.EntityId))
                return;

            if (information.Type == MyDamageType.Temperature)
                information.Amount = 0f;
        }

        public void Stop()
        {
            Active = false;
            _managedCharacters.Clear();
        }
    }

    internal sealed class NativeThermalBridge
    {
        private sealed class DefinitionChange
        {
            public float Original;
            public int Users;
        }

        private static readonly MyStringHash ThermalDamage = MyStringHash.GetOrCompute("DonJ_Thermal");
        private readonly NativeThermalDamageFilter _filter = new NativeThermalDamageFilter();
        private readonly Dictionary<long, MyCharacterDefinition> _characters =
            new Dictionary<long, MyCharacterDefinition>();
        private readonly Dictionary<MyCharacterDefinition, DefinitionChange> _definitions =
            new Dictionary<MyCharacterDefinition, DefinitionChange>();
        private readonly HashSet<MyCharacterDefinition> _conflicts = new HashSet<MyCharacterDefinition>();

        public void Start(IMyDamageSystem damageSystem)
        {
            damageSystem.RegisterBeforeDamageHandler(0, _filter.BeforeDamage);
            _filter.Active = true;
        }

        public void Manage(IMyCharacter character)
        {
            var definition = character.Definition as MyCharacterDefinition;
            if (definition == null || !(character is IMyDestroyableObject))
                throw new InvalidOperationException("Définition ou interface de dégâts incompatible.");
            if (_conflicts.Contains(definition))
                throw Conflict(definition);

            MyCharacterDefinition previous;
            if (_characters.TryGetValue(character.EntityId, out previous))
            {
                if (previous == definition)
                {
                    if (definition.SuitConsumptionInTemperatureExtreme == 0f)
                        return;
                    _conflicts.Add(definition);
                    throw Conflict(definition);
                }
                Release(character.EntityId);
            }

            DefinitionChange change;
            float current = definition.SuitConsumptionInTemperatureExtreme;
            if (_definitions.TryGetValue(definition, out change))
            {
                if (current != 0f)
                {
                    _conflicts.Add(definition);
                    throw Conflict(definition);
                }
            }
            else
            {
                if (!(current > 0f) || float.IsInfinity(current)
                    || (IsStandardCharacter(definition.Id.SubtypeName) && current != 2.5f))
                    throw Conflict(definition);
                change = new DefinitionChange { Original = current };
                _definitions.Add(definition, change);
                definition.SuitConsumptionInTemperatureExtreme = 0f;
            }

            change.Users++;
            _characters.Add(character.EntityId, definition);
            _filter.Add(character.EntityId);
        }

        private static bool IsStandardCharacter(string subtype)
        {
            return subtype == "Default_Astronaut" || subtype == "Default_Astronaut_Female";
        }

        private static InvalidOperationException Conflict(MyCharacterDefinition definition)
        {
            return new InvalidOperationException(
                "Conflit thermique possible dans la définition " + definition.Id.SubtypeName
                + " (facteur natif " + definition.SuitConsumptionInTemperatureExtreme + ").");
        }

        public void Release(long characterId)
        {
            _filter.Remove(characterId);
            MyCharacterDefinition definition;
            if (!_characters.TryGetValue(characterId, out definition))
                return;

            _characters.Remove(characterId);
            DefinitionChange change = _definitions[definition];
            if (--change.Users > 0)
                return;
            if (_conflicts.Contains(definition))
            {
                _definitions.Remove(definition);
                return;
            }
            Restore(definition, change);
            _definitions.Remove(definition);
        }

        public static void ApplyDamage(IMyCharacter character, double amount)
        {
            ((IMyDestroyableObject)character).DoDamage((float)amount, ThermalDamage, true);
        }

        public void Stop()
        {
            _filter.Stop();
            foreach (var pair in _definitions)
            {
                if (!_conflicts.Contains(pair.Key))
                    Restore(pair.Key, pair.Value);
            }
            _definitions.Clear();
            _characters.Clear();
            _conflicts.Clear();
        }

        private static void Restore(MyCharacterDefinition definition, DefinitionChange change)
        {
            if (definition.SuitConsumptionInTemperatureExtreme == 0f)
                definition.SuitConsumptionInTemperatureExtreme = change.Original;
        }
    }
}
