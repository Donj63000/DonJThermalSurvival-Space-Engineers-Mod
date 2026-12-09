using System;

namespace DonJThermal.Core
{
    public static class SuitEnergyCapacity
    {
        public static bool IsSupported(double multiplier)
        {
            return multiplier == SuitThermalProfile.Standard.EnergyCapacityMultiplier
                || multiplier == SuitThermalProfile.VenusReinforced.EnergyCapacityMultiplier;
        }

        public static double TransferCharge(double charge, double previousMultiplier, double nextMultiplier)
        {
            ThermalLimits.Require(charge, 0.0, 1.0, "charge");
            if (!IsSupported(previousMultiplier) || !IsSupported(nextMultiplier))
                throw new ArgumentException("Capacité de combinaison inconnue.");
            return Math.Min(1.0, charge * previousMultiplier / nextMultiplier);
        }
    }
}
