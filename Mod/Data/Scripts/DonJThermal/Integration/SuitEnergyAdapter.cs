using System;
using Sandbox.Game;
using VRage.Game.ModAPI;
using DonJThermal.Core;

namespace DonJThermal.Integration
{
    internal static class SuitEnergyAdapter
    {
        public static float Read(IMyCharacter character)
        {
            float charge = character.SuitEnergyLevel;
            if (!(charge >= 0f && charge <= 1f))
                throw new InvalidOperationException("Charge de combinaison hors de la plage normalisée.");
            return charge;
        }

        public static bool TryDebit(IMyPlayer player, IMyCharacter character, float before,
            double joules, double fullChargeJ)
        {
            if (joules == 0.0)
                return true;

            if (player.Character != character || Read(character) != before)
                throw new InvalidOperationException("Batterie ou personnage modifié pendant le calcul.");

            double remaining = before - joules / fullChargeJ;
            if (remaining < -1e-12)
                throw new InvalidOperationException("Dépense thermique supérieure au budget de la batterie.");
            float target = (float)Math.Max(0.0, remaining);
            if (target == before)
                return false;

            MyVisualScriptLogicProvider.SetPlayersEnergyLevel(player.IdentityId, target);
            float after = Read(character);
            if (after == before && Math.Abs(after - target) <= 2e-7)
                return false;
            // Le moteur convertit la fraction deux fois en simple précision.
            if (after > before || Math.Abs(after - target) > 2e-7)
                throw new InvalidOperationException("Le débit de la batterie n'a pas été confirmé.");
            return true;
        }

        public static float TransferCapacity(IMyPlayer player, IMyCharacter character, float before,
            double previousMultiplier, double nextMultiplier)
        {
            if (player.Character != character || Read(character) != before)
                throw new InvalidOperationException("Batterie ou personnage modifié pendant le changement de tenue.");
            float target = (float)SuitEnergyCapacity.TransferCharge(before, previousMultiplier, nextMultiplier);
            if (target == before)
                return before;
            MyVisualScriptLogicProvider.SetPlayersEnergyLevel(player.IdentityId, target);
            float after = Read(character);
            if (after == before || Math.Abs(after - target) > 2e-7)
                throw new InvalidOperationException("Le changement de capacité de la batterie n'a pas été confirmé.");
            return after;
        }
    }
}
