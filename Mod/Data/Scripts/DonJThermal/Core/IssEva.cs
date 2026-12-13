namespace DonJThermal.ISS
{
    internal static class IssEva
    {
        internal static bool SuitReady(bool helmet, bool exterior, float oxygen)
        {
            // Une réserve basse doit empêcher la sortie, jamais le retour.
            return helmet && (exterior || oxygen > .05f);
        }

        internal static bool OpenInside(bool outerClosed, bool working, float chamber, float station)
        {
            return outerClosed && working && chamber >= .99f && station >= .99f;
        }

        internal static bool OpenOutside(bool innerClosed, bool working, bool draining, float chamber)
        {
            return innerClosed && working && draining && chamber >= 0 && chamber <= .001f;
        }

        internal static bool MayReserve(long assigned, long player, bool inRoom,
            bool outside, bool companion, bool blocked)
        {
            return player > 0 && (assigned == 0 || assigned == player)
                && (inRoom || outside) && !companion && !blocked;
        }

        // Deux contrôles par seconde. La libération d'urgence rétablit l'air,
        // sans ouvrir automatiquement une porte sur un module dépressurisé.
        internal static bool Recover(bool online, bool companion, int ticks)
        {
            return !online || companion || ticks >= 180;
        }
    }
}
