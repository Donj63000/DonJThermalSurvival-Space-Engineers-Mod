using System;

namespace DonJThermal.ISS
{
    // Règles partagées entre le composant de session et les essais hors jeu.
    internal static class IssDeployment
    {
        internal const string PreparedWorld = "Monde vide - Venus Venera - ISS";
        internal const string Pending = "pending";
        internal const int GridCount = 4;
        internal const int RequestBytes = 96;

        internal static long PreparedOwner(string world, string trigger)
        {
            long owner;
            return world == PreparedWorld && long.TryParse(trigger, out owner) && owner > 0
                ? owner : 0;
        }

        internal static bool IsCommand(string message)
        {
            return !string.IsNullOrEmpty(message)
                && (message.Equals("/iss", StringComparison.OrdinalIgnoreCase)
                    || message.StartsWith("/iss ", StringComparison.OrdinalIgnoreCase));
        }

        internal static bool CanDeploy(bool host, bool administrator, bool ready, bool claimed, long preparedOwner)
        {
            return (host || administrator) && ready && !claimed && preparedOwner == 0;
        }

        // Une signature incomplète doit bloquer toute nouvelle création, même
        // si la grille restante a été renommée ou si un vaisseau est parti.
        internal static bool ReadIds(string record, out long[] ids)
        {
            ids = null;
            if (string.IsNullOrEmpty(record))
                return false;
            string[] parts = record.Split(',');
            if (parts.Length != GridCount)
                return false;
            var parsed = new long[GridCount];
            for (int i = 0; i < parsed.Length; i++)
            {
                if (!long.TryParse(parts[i], out parsed[i]) || parsed[i] == 0)
                    return false;
                for (int j = 0; j < i; j++)
                    if (parsed[j] == parsed[i])
                        return false;
            }
            ids = parsed;
            return true;
        }

        internal static bool Fits(int maxGridSize, int largestGrid, int playerLimit,
            int currentBlocks, int blocks, int pcuLimit, long currentPcu, int pcu)
        {
            return (maxGridSize == 0 || largestGrid <= maxGridSize)
                && (playerLimit == 0 || (long)currentBlocks + blocks <= playerLimit)
                && currentPcu <= (long)pcuLimit - pcu;
        }

        internal static bool CanBoard(bool airtight, bool clear, bool characterAvailable,
            bool ventWorking, float ventLevel, float roomLevel)
        {
            return airtight && clear && characterAvailable && ventWorking
                && ventLevel >= 0.99f && roomLevel >= 0.99f;
        }
    }
}
