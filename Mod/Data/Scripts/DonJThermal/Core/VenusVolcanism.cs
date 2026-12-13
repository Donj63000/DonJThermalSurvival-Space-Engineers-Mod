using System;

namespace DonJThermal.Core
{
    internal struct VenusVent
    {
        internal readonly double X, Y, Z, Phase;
        internal readonly int Tier;

        internal VenusVent(double x, double y, double z, int tier, double phase)
        {
            double length = Math.Sqrt(x * x + y * y + z * z);
            X = x / length;
            Y = y / length;
            Z = z / length;
            Tier = tier;
            Phase = phase;
        }

        internal double Height
        {
            get { return (Tier == 3 ? 74 : Tier == 2 ? 28 : Tier == 1 ? 9 : 3.2) * (1 + 0.15 * Math.Sin(Phase)); }
        }

        internal double Range
        {
            get { return Tier == 3 ? 950 : Tier == 2 ? 540 : Tier == 1 ? 230 : 105; }
        }

        internal double HeatRadius
        {
            get { return Tier == 3 ? 12 : Tier == 2 ? 9 : Tier == 1 ? 6 : 4; }
        }

        internal double DistanceSquared(double x, double y, double z)
        {
            double dx = X - x, dy = Y - y, dz = Z - z;
            return dx * dx + dy * dy + dz * dz;
        }

        internal double Heat(double distance)
        {
            // Le danger décroît sans seuil brutal et reste proche de l'évent, même sous un grand panache.
            return (0.72 + Tier * 0.09) * VenusVolcanism.Fade(1 - distance / HeatRadius);
        }

        internal double Visibility(double distance)
        {
            return VenusVolcanism.Fade((Range - distance) / (0.27 * Range));
        }
    }

    internal static class VenusVolcanism
    {
        internal const double AirRiseK = 75;
        internal const double SurfaceRiseK = 155;
        internal const int Stride = 5;
        internal static readonly VenusVent[] Vents = Build();

        internal static double Fade(double fraction)
        {
            if (!(fraction > 0)) return 0;
            if (fraction >= 1) return 1;
            return fraction * fraction * (3 - 2 * fraction);
        }

        private static VenusVent[] Build()
        {
            double[] table = VenusVentSites.Data;
            var vents = new VenusVent[table.Length / 3 * Stride];
            for (int i = 0; i < table.Length / 3; i++)
            {
                double latitude = table[3 * i] * Math.PI / 180;
                double longitude = table[3 * i + 1] * Math.PI / 180;
                double sy = Math.Sin(latitude), cy = Math.Cos(latitude);
                double sx = Math.Sin(longitude), cx = Math.Cos(longitude);
                double phase = (i + 1) * 2.39996323;
                // Quatre petites bouches sur deux fractures autour du centre. Leurs
                // directions restent identiques côté serveur, côté joueur et dans le GPS.
                for (int j = 0; j < Stride; j++)
                {
                    double angle = phase + (j % 2) * Math.PI + 0.43 * j + 0.18 * Math.Cos(phase * j);
                    double radius = j == 0 ? 0 : (9 + 12 * j + 4 * Math.Sin(phase + j)) / 60000;
                    double east = Math.Cos(angle) * radius, north = Math.Sin(angle) * radius;
                    double equator = cy - sy * north;
                    vents[i * Stride + j] = new VenusVent(equator * sx + cx * east,
                        sy + cy * north, equator * cx - sx * east,
                        j == 0 ? (int)table[3 * i + 2] : 0, phase + 1.81 * j);
                }
            }
            return vents;
        }

        internal static int Nearest(double x, double y, double z, int minTier, int skipA, int skipB)
        {
            int best = -1;
            double distance = double.MaxValue;
            for (int i = 0; i < Vents.Length; i += Stride)
            {
                if (i == skipA || i == skipB || Vents[i].Tier < minTier)
                    continue;
                double d = Vents[i].DistanceSquared(x, y, z);
                if (d < distance)
                {
                    distance = d;
                    best = i;
                }
            }
            return best;
        }
    }
}
