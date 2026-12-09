using System;
using System.Collections.Generic;

namespace DonJThermal.Core
{
    public struct RadiativeContribution
    {
        public double ViewFraction;
        public double TemperatureK;
    }

    public static class RadiativeEnvironment
    {
        public static double ComposeTemperatureK(
            IList<RadiativeContribution> planets,
            double skyK,
            double wallView,
            double wallK)
        {
            if (planets == null)
                throw new ArgumentNullException("planets");

            ThermalLimits.Require(skyK, 1.0, 1200.0, "skyK");
            ThermalLimits.Require(wallView, 0.0, 1.0, "wallView");

            if (wallView > 0.0)
                ThermalLimits.Require(wallK, 1.0, 1200.0, "wallK");

            double sumView = 0.0;
            double sumPlanetK4 = 0.0;

            for (int i = 0; i < planets.Count; i++)
            {
                RadiativeContribution contribution = planets[i];

                ThermalLimits.Require(
                    contribution.ViewFraction,
                    0.0, 0.5, "PlanetViewFraction");
                ThermalLimits.Require(
                    contribution.TemperatureK,
                    1.0, 1200.0, "PlanetTemperatureK");

                sumView += contribution.ViewFraction;
                sumPlanetK4 += contribution.ViewFraction
                    * ThermalKernel.Pow4(contribution.TemperatureK);
            }

            double scale = Math.Max(1.0, sumView);
            double visiblePlanetFraction = sumView / scale;

            double backgroundK4 =
                sumPlanetK4 / scale
                +(1.0 - visiblePlanetFraction)
                *ThermalKernel.Pow4(skyK);

            double resultK4 = (1.0 - wallView) * backgroundK4;

            if (wallView > 0.0)
                resultK4 += wallView * ThermalKernel.Pow4(wallK);

            return Math.Sqrt(Math.Sqrt(resultK4));
        }
    }
}
