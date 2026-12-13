using System;

namespace DonJThermal.Core
{
    // Ce modèle ne pilote que le rendu local. Il ne chauffe ni l'air ni le personnage.
    internal static class VenusConvection
    {
        internal const double Range = 34.0;
        internal const double Ceiling = 24.0;
        internal const int HalfGrid = 2;
        internal const int GridWidth = HalfGrid * 2 + 1;

        // Je retrouve les évents déjà échantillonnés dans le même plan tangent.
        // La première coordonnée est celle de la boucle extérieure de la grille.
        internal static int PreviousIndex(int dx, int dy)
        {
            if (dx < -HalfGrid || dx > HalfGrid || dy < -HalfGrid || dy > HalfGrid)
                return -1;
            return (dx + HalfGrid) * GridWidth + dy + HalfGrid;
        }

        private static double Ramp(double x)
        {
            double t = Math.Min(1.0, Math.Max(0.0, x));
            return t * t * (3.0 - 2.0 * t);
        }

        internal static double GroundFade(double clearance)
        {
            // J'utilise la distance au sol en mètres du jeu, même dans les massifs.
            if (!(clearance > -1.0 && clearance < Ceiling))
                return 0.0;
            return Ramp(clearance + 1.0) * Ramp((Ceiling - clearance) / 17.0);
        }

        internal static double Visibility(double distance, double grazing)
        {
            if (!(distance > 1.5 && distance < Range && grazing > 0.0 && grazing <= 1.0))
                return 0.0;
            return Ramp((distance - 1.5) / 5.0) * Ramp((Range - distance) / 12.0)
                * Ramp((grazing - 0.62) / 0.38);
        }

        internal static double Amplitude(double seed, double volcanicHeat, double sunDot)
        {
            // Même la nuit, les plaines restent chaudes. Le contraste varie doucement entre les dalles.
            double exposure = 0.52 + 0.48 * Ramp((sunDot + 0.45) / 1.2);
            double ambient = (0.13 + 0.12 * Math.Sin(seed * 3.71)) * exposure;
            return ambient + (1.0 - ambient) * volcanicHeat;
        }

        internal static double Age(double seconds, double frequency, double phase)
        {
            double cycle = seconds * frequency + phase;
            return cycle - Math.Floor(cycle);
        }
    }
}
