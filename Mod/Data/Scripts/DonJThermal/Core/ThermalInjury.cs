using System;

namespace DonJThermal.Core
{
    public static class ThermalInjury
    {
        public static double DamagePerSecond(double coreK)
        {
            if (double.IsNaN(coreK)
                || double.IsInfinity(coreK)
                || coreK <= 0.0)
            {
                throw new ArgumentException("Température corporelle invalide.", "coreK");
            }

            double coreC = coreK - 273.15;
            double cold = Math.Max(0.0, 35.0 - coreC);
            double heat = Math.Max(0.0, coreC - 39.0);

            return Math.Min(
                2.0,
                0.25 * (cold * cold + heat * heat));
        }
    }
}
