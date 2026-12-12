using System;

namespace DonJThermal.Core
{
    public static class VenusRelief
    {
        public const string SubtypeId = "DonJVenusRelief";
        public const double VentX = -0.25205976021433546;
        public const double VentY = 0.008726535498373935;
        public const double VentZ = -0.9676723230819859;
        public const double VentRadius = 0.0035;
        public const double VentTemperatureRiseK = 115.0;
        public const double FreeAtmosphereMeters = 42000.0;

        internal struct Region
        {
            public readonly double X, Y, Z, Radius, SinLongitude, CosLongitude, CosLatitude;

            public Region(double latitude, double longitude, double radius)
            {
                double a = latitude * (Math.PI / 180.0);
                double b = longitude * (Math.PI / 180.0);
                SinLongitude = Math.Sin(b);
                CosLongitude = Math.Cos(b);
                CosLatitude = Math.Cos(a);
                X = CosLatitude * SinLongitude;
                Y = Math.Sin(a);
                Z = CosLatitude * CosLongitude;
                Radius = radius;
            }

            public double DistanceSquared(double x, double y, double z)
            {
                double dx = x - X, dy = y - Y, dz = z - Z;
                return dx * dx + dy * dy + dz * dz;
            }

            public double East(double x, double z)
            {
                return x * CosLongitude - z * SinLongitude;
            }

            public double North(double x, double y, double z)
            {
                return y * CosLatitude - (x * SinLongitude + z * CosLongitude) * Y;
            }

            public double Weight(double r)
            {
                return Smooth((Radius - r) / (0.4 * Radius));
            }
        }

        internal static readonly Region Maxwell = new Region(65.2, 3.3, 0.113);
        internal static readonly Region Devana = new Region(0.0, 288.0, 0.165);
        internal static readonly Region Ovda = new Region(-2.8, 91.4, 0.176);
        internal static readonly Region Maat = new Region(0.5, 194.6, 0.094);

        private static double Smooth(double value)
        {
            double t = Math.Max(0.0, Math.Min(1.0, value));
            return t * t * (3.0 - 2.0 * t);
        }

        private static double Gaussian(double d)
        {
            return Math.Exp(-d * d);
        }

        public static double HeatFraction(double x, double y, double z)
        {
            return HeatFromDistanceSquared(Maat.DistanceSquared(x, y, z));
        }

        internal static double HeatFromDistanceSquared(double d2)
        {
            return d2 >= VentRadius * VentRadius ? 0.0 : Smooth(1.0 - d2 / (VentRadius * VentRadius));
        }

        private static double LocalOffset(double x, double y, double z)
        {
            double d2 = Maxwell.DistanceSquared(x, y, z);
            if (d2 < Maxwell.Radius * Maxwell.Radius)
            {
                double e = Maxwell.East(x, z), n = Maxwell.North(x, y, z);
                double p = 525 * e + 75 * n + 1.65 * Math.Sin(86 * n + 31 * e);
                return Maxwell.Weight(Math.Sqrt(d2)) * (840 * Math.Sin(p) + 385 * Math.Sin(2.07 * p + 60 * n));
            }
            d2 = Devana.DistanceSquared(x, y, z);
            if (d2 < Devana.Radius * Devana.Radius)
            {
                double e = Devana.East(x, z), n = Devana.North(x, y, z);
                double axis = e - 0.24 * n - 0.0021 * Math.Sin(98 * n);
                double width = 0.0105 + 0.002 * Math.Sin(83 * n + 0.6);
                double d = Math.Abs(axis) / width;
                double rift = -2600 * Smooth((1.22 - d) / 0.54) + 850 * Gaussian((d - 1.34) / 0.46)
                    - 620 * Gaussian((axis / width + 2.15) / 0.41);
                return Devana.Weight(Math.Sqrt(d2)) * rift * Smooth((0.049 - Math.Abs(axis)) / 0.012);
            }
            d2 = Ovda.DistanceSquared(x, y, z);
            if (d2 < Ovda.Radius * Ovda.Radius)
            {
                double e = Ovda.East(x, z), n = Ovda.North(x, y, z);
                double cross = Math.Sin(372 * n - 217 * e + 1.5 * Math.Cos(62 * e));
                double parallel = Math.Sin(451 * e + 103 * n + Math.Sin(71 * n));
                return Ovda.Weight(Math.Sqrt(d2)) * (780 * parallel + 490 * cross + 320 * parallel * cross);
            }
            d2 = Maat.DistanceSquared(x, y, z);
            if (d2 < Maat.Radius * Maat.Radius)
            {
                double r = Math.Sqrt(d2);
                double rim = Gaussian((r - 0.0058) / 0.0025);
                return Maat.Weight(r) * (1130 * rim - 2070 * Smooth((0.0056 - r) / 0.0036)
                    + 310 * Math.Sin(480 * r + 1.3 * Math.Sin(130 * Maat.East(x, z))) * Smooth(r / 0.012));
            }
            return 0.0;
        }

        public static double SurfaceElevation(double visualMeters, double x, double y, double z)
        {
            ThermalLimits.Require(visualMeters, -double.MaxValue, double.MaxValue, "visualMeters");
            ThermalLimits.Require(x * x + y * y + z * z, 0.99999, 1.00001, "direction");
            double h = visualMeters - LocalOffset(x, y, z);
            if (h > 1300.0)
                return 1300.0 + (h - 1300.0) / 2.5;
            if (h < -500.0)
                return -500.0 + (h + 500.0) / 1.5;
            return h;
        }

        public static double AtmosphereElevation(double visualMeters, double surfaceMeters, double x, double y, double z)
        {
            ThermalLimits.Require(visualMeters, -double.MaxValue, double.MaxValue, "visualMeters");
            if (visualMeters >= FreeAtmosphereMeters)
                return visualMeters;
            double reference = SurfaceElevation(surfaceMeters, x, y, z);
            double span = Math.Max(1.0, FreeAtmosphereMeters - surfaceMeters);
            double remaining = 1.0 - Smooth((visualMeters - surfaceMeters) / span);
            return visualMeters + (reference - surfaceMeters) * remaining;
        }
    }
}
