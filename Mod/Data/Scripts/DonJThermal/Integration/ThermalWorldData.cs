using System.Collections.Generic;
using DonJThermal.Core;
using DonJThermal.Networking;

namespace DonJThermal.Integration
{
    public sealed class ThermalWorldData
    {
        public const int CurrentSchema = 1;
        public int Schema;
        public long Generation;
        public List<ThermalPlayerData> Players = new List<ThermalPlayerData>();

        internal bool IsValid()
        {
            if (Schema != CurrentSchema || Generation <= 0 || Players == null)
                return false;

            var identities = new HashSet<long>();
            var bodies = new HashSet<long>();
            foreach (ThermalPlayerData player in Players)
            {
                if (player == null || player.IdentityId == 0 || player.CharacterId == 0
                    || !ThermalSnapshot.IsTemperature(player.CoreK)
                    || !ThermalSnapshot.IsTemperature(player.ShellK)
                    || !identities.Add(player.IdentityId) || !bodies.Add(player.CharacterId))
                    return false;
            }
            return true;
        }
    }

    public sealed class ThermalPlayerData
    {
        public long IdentityId;
        public long CharacterId;
        public double CoreK;
        public double ShellK;

        internal bool TryRestore(long characterId, out ThermalState state)
        {
            state = default(ThermalState);
            if (characterId == 0 || CharacterId != characterId)
                return false;

            state = new ThermalState { CoreK = CoreK, ShellK = ShellK };
            return true;
        }
    }
}
