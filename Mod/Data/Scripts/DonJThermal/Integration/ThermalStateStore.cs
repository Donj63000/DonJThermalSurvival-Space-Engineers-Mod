using System;
using System.Collections.Generic;
using Sandbox.ModAPI;
using DonJThermal.Configuration;
using DonJThermal.Core;

namespace DonJThermal.Integration
{
    internal sealed class ThermalStateStore
    {
        private const string ConfigurationFile = "ThermalConfiguration.xml";
        private readonly Dictionary<long, ThermalPlayerData> _players =
            new Dictionary<long, ThermalPlayerData>();
        private long _generation;
        private bool _ready;

        public ThermalConfiguration Load()
        {
            Type scope = typeof(ThermalSession);
            var utilities = MyAPIGateway.Utilities;
            ThermalConfiguration configuration;
            string originalXml = null;
            string verifiedXml = null;
            int loadedVersion = 0;
            bool migrated = false;
            if (utilities.FileExistsInWorldStorage(ConfigurationFile, scope))
            {
                originalXml = ReadConfigurationFile(ConfigurationFile, scope);
                configuration = utilities.SerializeFromXML<ThermalConfiguration>(originalXml);
                if (configuration == null)
                    throw new InvalidOperationException("Configuration thermique vide.");
                loadedVersion = configuration.ConfigurationVersion;
                migrated = ThermalConfigurationMigration.Upgrade(configuration);
            }
            else
            {
                configuration = ThermalConfiguration.CreateDefault();
            }
            configuration.Validate();
            if (originalXml == null || migrated)
            {
                verifiedXml = EncodeForWorldStorage(configuration);
                var roundTrip = utilities.SerializeFromXML<ThermalConfiguration>(verifiedXml);
                if (roundTrip == null || roundTrip.ConfigurationVersion != configuration.ConfigurationVersion)
                    throw new InvalidOperationException("La configuration thermique ne passe pas le contrôle de sérialisation.");
                roundTrip.Validate();
                if (!string.Equals(verifiedXml, EncodeForWorldStorage(roundTrip), StringComparison.Ordinal))
                    throw new InvalidOperationException("Les réglages thermiques changent après relecture du XML.");
            }

            ThermalWorldData newest = null;
            bool foundSave = false;
            for (int slot = 0; slot < 2; slot++)
            {
                string path = StateFile(slot);
                if (!utilities.FileExistsInWorldStorage(path, scope))
                    continue;

                foundSave = true;
                ThermalWorldData data;
                try
                {
                    using (var file = utilities.ReadFileInWorldStorage(path, scope))
                        data = utilities.SerializeFromXML<ThermalWorldData>(file.ReadToEnd());
                }
                catch (Exception exception)
                {
                    ThermalSession.Log(path + " illisible. " + exception.Message);
                    continue;
                }

                if (data != null && data.Schema > ThermalWorldData.CurrentSchema)
                    throw new InvalidOperationException(path + " provient d'une version plus récente du mod.");
                if (data == null || !data.TryMigrateToCurrent() || !data.IsValid())
                {
                    ThermalSession.Log(path + " contient un état thermique invalide.");
                    continue;
                }
                if (newest == null || data.Generation > newest.Generation)
                    newest = data;
            }

            if (foundSave && newest == null)
                throw new InvalidOperationException("Aucune sauvegarde thermique lisible. Fichiers conservés.");
            if (newest != null)
            {
                _generation = newest.Generation;
                foreach (ThermalPlayerData player in newest.Players)
                    _players.Add(player.IdentityId, player);
            }

            string source;
            if (migrated)
            {
                string backup = WriteMigratedConfiguration(originalXml, verifiedXml, scope);
                source = "chargée, migrée de " + loadedVersion + " vers " + configuration.ConfigurationVersion
                    + ", original conservé dans " + backup;
            }
            else if (originalXml == null)
            {
                WriteConfigurationFile(ConfigurationFile, verifiedXml, scope);
                source = "neuve";
            }
            else
            {
                source = "chargée";
            }

            ThermalSession.Log("Climat r" + ThermalConfiguration.ClimateModelRevision
                + ", configuration v" + configuration.ConfigurationVersion + " " + source + ".");
            foreach (ClimateProfile profile in configuration.Profiles)
                LogOverrides(profile);
            LogOverrides(configuration.GenericProfile);

            _ready = true;
            return configuration;
        }

        private static string WriteMigratedConfiguration(string originalXml, string verifiedXml, Type scope)
        {
            var utilities = MyAPIGateway.Utilities;
            string stem = "ThermalConfiguration.pre-v" + ThermalConfiguration.CurrentConfigurationVersion;
            string backup = stem + ".xml";
            for (int copy = 1; utilities.FileExistsInWorldStorage(backup, scope); copy++)
                backup = stem + "." + copy + ".xml";

            // Je relis la copie avant toute modification du fichier de configuration principal.
            WriteConfigurationFile(backup, originalXml, scope);
            if (!string.Equals(originalXml, ReadConfigurationFile(backup, scope), StringComparison.Ordinal))
                throw new InvalidOperationException("La sauvegarde de la configuration d'origine est incomplète : " + backup + ".");

            try
            {
                WriteConfigurationFile(ConfigurationFile, verifiedXml, scope);
                if (!string.Equals(verifiedXml, ReadConfigurationFile(ConfigurationFile, scope), StringComparison.Ordinal))
                    throw new InvalidOperationException("Le XML migré est incomplet après écriture.");
            }
            catch (Exception exception)
            {
                try
                {
                    WriteConfigurationFile(ConfigurationFile, originalXml, scope);
                }
                catch (Exception restorationError)
                {
                    ThermalSession.Log("Restauration du fichier principal impossible : " + restorationError.Message);
                }
                throw new InvalidOperationException("Écriture de la configuration migrée impossible. Sauvegarde : "
                    + backup + ".", exception);
            }
            return backup;
        }

        private static string ReadConfigurationFile(string path, Type scope)
        {
            using (var file = MyAPIGateway.Utilities.ReadFileInWorldStorage(path, scope))
                return file.ReadToEnd();
        }

        private static void WriteConfigurationFile(string path, string xml, Type scope)
        {
            using (var file = MyAPIGateway.Utilities.WriteFileInWorldStorage(path, scope))
                file.Write(xml);
        }

        private static void LogOverrides(ClimateProfile profile)
        {
            string overrides = ThermalConfigurationMigration.DescribeOverrides(profile);
            if (overrides != "aucune")
                ThermalSession.Log("Profil " + profile.SubtypeId + ", personnalisation conservée : " + overrides + ".");
        }

        public bool TryRestore(long identity, long body, out ThermalState state)
        {
            double ignoredMultiplier;
            return TryRestore(identity, body, out state, out ignoredMultiplier);
        }

        public bool TryRestore(long identity, long body, out ThermalState state, out double energyCapacityMultiplier)
        {
            ThermalPlayerData player;
            if (_players.TryGetValue(identity, out player))
                return player.TryRestore(body, out state, out energyCapacityMultiplier);
            state = default(ThermalState);
            energyCapacityMultiplier = 0.0;
            return false;
        }

        public void Record(long identity, long body, ThermalState state)
        {
            Record(identity, body, state, SuitThermalProfile.Standard.EnergyCapacityMultiplier);
        }

        public void Record(long identity, long body, ThermalState state, double energyCapacityMultiplier)
        {
            if (!SuitEnergyCapacity.IsSupported(energyCapacityMultiplier))
                throw new ArgumentException("Capacité de combinaison inconnue.", "energyCapacityMultiplier");
            ThermalPlayerData player;
            if (!_players.TryGetValue(identity, out player))
            {
                player = new ThermalPlayerData { IdentityId = identity };
                _players.Add(identity, player);
            }
            player.CharacterId = body;
            player.CoreK = state.CoreK;
            player.ShellK = state.ShellK;
            player.SuitEnergyCapacityMultiplier = energyCapacityMultiplier;
        }

        public void Save()
        {
            if (!_ready)
                return;

            var data = new ThermalWorldData
            {
                Schema = ThermalWorldData.CurrentSchema,
                Generation = _generation + 1,
                Players = new List<ThermalPlayerData>(_players.Values)
            };
            if (!data.IsValid())
                throw new InvalidOperationException("État thermique invalide avant l'écriture.");

            // Je garde l'autre génération intacte jusqu'à la fin de l'écriture.
            string xml = EncodeForWorldStorage(data);
            using (var file = MyAPIGateway.Utilities.WriteFileInWorldStorage(
                StateFile((int)(data.Generation % 2)), typeof(ThermalSession)))
                file.Write(xml);
            _generation = data.Generation;
        }

        private static string StateFile(int slot)
        {
            return "ThermalState" + slot + ".xml";
        }

        private static string EncodeForWorldStorage<T>(T value)
        {
            // Le sérialiseur produit une chaîne UTF-16, mais le stockage du monde l'écrit en UTF-8.
            return MyAPIGateway.Utilities.SerializeToXML(value)
                .Replace("encoding=\"utf-16\"", "encoding=\"utf-8\"");
        }
    }
}
