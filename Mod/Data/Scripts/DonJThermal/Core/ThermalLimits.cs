using System;

namespace DonJThermal.Core
{
    internal static class ThermalLimits
    {
        public static void Require(double value, double minimum, double maximum, string name)
        {
            if (double.IsNaN(value) || double.IsInfinity(value) || value < minimum || value > maximum)
                throw new ArgumentException("Valeur hors des limites du modèle thermique.", name);
        }
    }
}
