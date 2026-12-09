using System;

namespace DonJThermal.Core
{
    public struct VenusAtmosphereState
    {
        public double TemperatureK;
        public double PressurePa;
        public double DensityKgM3;
    }

    public static class VenusAtmosphere
    {
        public const string SubtypeId = "DonJVenus";
        public const string ObservationSource = "https://atmos.nmsu.edu/planetary_datasets/venustemppres.txt";
        public const double MapReferenceRadiusMeters = 6051000.0;
        public const double ObservationReferenceRadiusMeters = 6052000.0;
        public const double ReferenceDensityKgM3 = 65.28;
        public const double StandardAirDensityKgM3 = 1.225;
        public const double AtmosphereTopMeters = 200000.0;
        public const double DiskRadiationTemperatureK = 226.6;
        public const double MaximumPressurePa = 20000000.0;

        private struct Layer
        {
            public readonly double AltitudeKm;
            public readonly double TemperatureK;
            public readonly double PressurePa;
            public readonly double DensityKgM3;

            public Layer(double altitudeKm, double temperatureK, double pressureBar, double densityKgM3)
            {
                AltitudeKm = altitudeKm;
                TemperatureK = temperatureK;
                PressurePa = pressureBar * 100000.0;
                DensityKgM3 = densityKgM3;
            }
        }

        private static readonly Layer[] Layers =
        {
            new Layer(0.0, 730.9, 92.16, 65.28),
            new Layer(1.0, 722.7, 86.52, 62.08),
            new Layer(2.0, 715.1, 81.15, 58.93),
            new Layer(3.0, 706.3, 76.06, 56.02),
            new Layer(4.0, 698.4, 71.23, 53.14),
            new Layer(5.0, 690.1, 66.65, 50.37),
            new Layer(6.0, 681.9, 62.31, 47.7),
            new Layer(7.0, 673.9, 58.2, 45.14),
            new Layer(8.0, 666.6, 54.32, 42.62),
            new Layer(9.0, 658.5, 50.66, 40.28),
            new Layer(10.0, 651.3, 47.2, 37.98),
            new Layer(11.0, 642.6, 43.94, 35.86),
            new Layer(12.0, 636.0, 40.86, 33.71),
            new Layer(13.0, 627.8, 37.97, 31.75),
            new Layer(14.0, 620.9, 35.26, 29.82),
            new Layer(15.0, 613.9, 32.71, 27.99),
            new Layer(16.0, 606.1, 30.31, 26.29),
            new Layer(17.0, 598.7, 28.06, 24.66),
            new Layer(18.0, 590.6, 25.96, 23.12),
            new Layer(19.0, 583.7, 23.99, 21.62),
            new Layer(20.0, 575.5, 22.14, 20.25),
            new Layer(21.0, 567.0, 20.42, 18.95),
            new Layer(22.0, 558.7, 18.8, 17.71),
            new Layer(23.0, 550.5, 17.3, 16.54),
            new Layer(24.0, 542.2, 15.89, 15.43),
            new Layer(25.0, 533.7, 14.58, 14.38),
            new Layer(26.0, 524.9, 13.36, 13.4),
            new Layer(27.0, 517.1, 12.22, 12.44),
            new Layer(28.0, 508.8, 11.17, 11.55),
            new Layer(29.0, 500.5, 10.19, 10.72),
            new Layer(30.0, 491.8, 9.283, 9.935),
            new Layer(31.0, 482.9, 8.443, 9.2),
            new Layer(32.0, 474.6, 7.666, 8.5),
            new Layer(33.0, 466.3, 6.95, 7.841),
            new Layer(34.0, 458.4, 6.289, 7.217),
            new Layer(35.0, 450.3, 5.682, 6.636),
            new Layer(36.0, 443.0, 5.125, 6.082),
            new Layer(37.0, 435.1, 4.615, 5.575),
            new Layer(38.0, 428.1, 4.147, 5.092),
            new Layer(39.0, 421.6, 3.722, 4.638),
            new Layer(40.0, 414.7, 3.334, 4.223),
            new Layer(41.0, 407.9, 2.981, 3.839),
            new Layer(42.0, 401.4, 2.661, 3.482),
            new Layer(43.0, 394.8, 2.371, 3.153),
            new Layer(44.0, 389.4, 2.109, 2.843),
            new Layer(45.0, 384.4, 1.874, 2.558),
            new Layer(46.0, 379.4, 1.662, 2.298),
            new Layer(47.0, 371.8, 1.471, 2.075),
            new Layer(48.0, 364.9, 1.299, 1.867),
            new Layer(49.0, 355.3, 1.144, 1.688),
            new Layer(50.0, 347.3, 1.004, 1.515),
            new Layer(51.0, 338.7, 0.8788, 1.36),
            new Layer(52.0, 329.5, 0.7665, 1.219),
            new Layer(53.0, 319.8, 0.6659, 1.091),
            new Layer(54.0, 309.5, 0.576, 0.9745),
            new Layer(55.0, 299.4, 0.4959, 0.8671),
            new Layer(56.0, 288.9, 0.4247, 0.7694),
            new Layer(57.0, 281.3, 0.3618, 0.6732),
            new Layer(58.0, 276.0, 0.3073, 0.5825),
            new Layer(59.0, 272.0, 0.2602, 0.5004),
            new Layer(60.0, 268.1, 0.2199, 0.4291),
            new Layer(61.0, 259.7, 0.1851, 0.3728),
            new Layer(62.0, 254.8, 0.1551, 0.3183),
            new Layer(63.0, 249.3, 0.1294, 0.2716),
            new Layer(64.0, 247.0, 0.1078, 0.2282),
            new Layer(64.83, 246.3, 0.0925, 0.1964),
            new Layer(69.0, 230.5, 0.04166, 0.09444),
            new Layer(70.0, 243.5, 0.0344, 0.07381),
            new Layer(71.0, 234.9, 0.0285, 0.06339),
            new Layer(72.0, 233.5, 0.02349, 0.05256),
            new Layer(73.0, 227.8, 0.01934, 0.04435),
            new Layer(74.0, 227.3, 0.01587, 0.03647),
            new Layer(75.0, 221.1, 0.01296, 0.03064),
            new Layer(76.0, 216.9, 0.01054, 0.0254),
            new Layer(77.0, 215.1, 0.008553, 0.02077),
            new Layer(78.0, 212.4, 0.006926, 0.01704),
            new Layer(79.0, 204.1, 0.005577, 0.01428),
            new Layer(80.0, 195.8, 0.004449, 0.01188),
            new Layer(82.0, 181.1, 0.002757, 0.007951),
            new Layer(84.0, 164.7, 0.001634, 0.005184),
            new Layer(86.0, 163.8, 0.0009402, 0.002997),
            new Layer(88.0, 165.2, 0.0005469, 0.001728),
            new Layer(90.0, 165.4, 0.0003168, 0.0009999),
            new Layer(92.0, 167.1, 0.0001848, 0.0005768),
            new Layer(94.0, 168.9, 0.0001078, 0.0003326),
            new Layer(96.0, 168.9, 6.35e-05, 0.0001957),
            new Layer(98.0, 173.3, 3.773e-05, 0.0001132),
            new Layer(100.0, 174.1, 2.252e-05, 6.718e-05),
            new Layer(102.0, 180.7, 1.362e-05, 3.911e-05),
            new Layer(104.0, 183.0, 8.338e-06, 2.363e-05),
            new Layer(106.0, 190.1, 5.171e-06, 1.409e-05),
            new Layer(108.0, 196.3, 3.273e-06, 8.63e-06),
            new Layer(110.0, 194.4, 2.075e-06, 5.52e-06),
            new Layer(112.0, 190.2, 1.318e-06, 3.577e-06),
            new Layer(114.0, 190.2, 8.255e-07, 2.236e-06),
            new Layer(116.0, 190.2, 5.199e-07, 1.405e-06),
        };

        public static double ScaleAltitudeMeters(double gameAltitudeMeters, double gameReferenceRadiusMeters)
        {
            ThermalLimits.Require(gameAltitudeMeters, -double.MaxValue, double.MaxValue, "gameAltitudeMeters");
            ThermalLimits.Require(gameReferenceRadiusMeters, 1.0, double.MaxValue, "gameReferenceRadiusMeters");
            double result = gameAltitudeMeters / gameReferenceRadiusMeters * MapReferenceRadiusMeters;
            ThermalLimits.Require(result, -double.MaxValue, double.MaxValue, "physicalAltitudeMeters");
            return result;
        }

        public static VenusAtmosphereState Evaluate(double mapElevationMeters)
        {
            ThermalLimits.Require(mapElevationMeters, -double.MaxValue, double.MaxValue, "mapElevationMeters");
            double altitudeKm = Math.Max(-10.0,
                (mapElevationMeters + MapReferenceRadiusMeters - ObservationReferenceRadiusMeters) / 1000.0);
            Layer last = Layers[Layers.Length - 1];
            if (mapElevationMeters >= AtmosphereTopMeters)
                return new VenusAtmosphereState { TemperatureK = last.TemperatureK };

            if (altitudeKm >= last.AltitudeKm)
            {
                const double MolarGasConstant = 8.314462618;
                const double MolarMassKg = 0.04344;
                const double GravityAtUpperReference = 8.54;
                double scaleHeightMeters = MolarGasConstant * last.TemperatureK
                    / (MolarMassKg * GravityAtUpperReference);
                double falloff = Math.Exp(-(altitudeKm - last.AltitudeKm) * 1000.0 / scaleHeightMeters);
                double fade = 1.0 - SmoothStep((mapElevationMeters - 150000.0) / 50000.0);
                return new VenusAtmosphereState
                {
                    TemperatureK = last.TemperatureK,
                    PressurePa = last.PressurePa * falloff * fade,
                    DensityKgM3 = last.DensityKgM3 * falloff * fade
                };
            }

            int low = 0;
            int high = Layers.Length - 1;
            while (high - low > 1)
            {
                int middle = low + (high - low) / 2;
                if (Layers[middle].AltitudeKm <= altitudeKm)
                    low = middle;
                else
                    high = middle;
            }

            Layer from = Layers[low];
            Layer to = Layers[high];
            double fraction = (altitudeKm - from.AltitudeKm) / (to.AltitudeKm - from.AltitudeKm);
            return new VenusAtmosphereState
            {
                TemperatureK = from.TemperatureK + fraction * (to.TemperatureK - from.TemperatureK),
                PressurePa = LogInterpolate(from.PressurePa, to.PressurePa, fraction),
                DensityKgM3 = LogInterpolate(from.DensityKgM3, to.DensityKgM3, fraction)
            };
        }

        public static double InfraredOpacity(double pressurePa)
        {
            ThermalLimits.Require(pressurePa, 0.0, MaximumPressurePa, "pressurePa");
            return 1.0 - Math.Exp(-pressurePa / 2000.0);
        }

        public static double SolarTransmission(double mapElevationMeters, double surfaceTransmission)
        {
            ThermalLimits.Require(mapElevationMeters, -double.MaxValue, double.MaxValue, "mapElevationMeters");
            ThermalLimits.Require(surfaceTransmission, 0.0, 1.0, "surfaceTransmission");
            double aboveCloud = SmoothStep((mapElevationMeters - 45000.0) / 25000.0);
            return surfaceTransmission + (1.0 - surfaceTransmission) * aboveCloud;
        }

        private static double LogInterpolate(double from, double to, double fraction)
        {
            return from * Math.Exp(Math.Log(to / from) * fraction);
        }

        private static double SmoothStep(double fraction)
        {
            double value = Math.Max(0.0, Math.Min(1.0, fraction));
            return value * value * (3.0 - 2.0 * value);
        }
    }
}
