using System;

namespace DonJThermal.Core
{
    public struct ThermalInterval
    {
        public ThermalState State;
        public double ElectricalJ;
        public double NetExternalJ;
        public double Damage;
        public bool HeatingActive;
        public bool CoolingActive;
    }

    public static class ThermalSimulation
    {
        public const double SamplingIntervalSeconds = 0.5;
        public const double MaxSubstepSeconds = 0.25;

        public static ThermalState Initialize()
        {
            // Un respawn fournit un nouveau corps et une combinaison à température tempérée.
            return new ThermalState { CoreK = 310.15, ShellK = 293.15 };
        }

        public static ThermalInterval Advance(ThermalState state, ThermalSample sample, double seconds,
            double availableElectricalJ)
        {
            return Advance(state, sample, seconds, availableElectricalJ, SuitThermalProfile.Standard);
        }

        public static ThermalInterval Advance(ThermalState state, ThermalSample sample, double seconds,
            double availableElectricalJ, SuitThermalProfile suit)
        {
            if (suit == null)
                throw new ArgumentNullException("suit");
            ThermalLimits.Require(seconds, 0.000001, SamplingIntervalSeconds, "seconds");
            ThermalLimits.Require(availableElectricalJ, 0.0, 1e12, "availableElectricalJ");

            int count = (int)Math.Ceiling(seconds / MaxSubstepSeconds);
            double dt = seconds / count;
            var result = new ThermalInterval { State = state };

            for (int i = 0; i < count; i++)
            {
                ThermalState before = result.State;
                double remainingJ = availableElectricalJ - result.ElectricalJ;
                ThermalStep step = ThermalKernel.Advance(before, sample, dt, remainingJ, suit);

                // L'arrondi du noyau peut dépasser d'un ulp le budget presque épuisé.
                if (step.ElectricalJ > remainingJ || result.ElectricalJ + step.ElectricalJ > availableElectricalJ)
                    step = ThermalKernel.Advance(before, sample, dt, remainingJ * (1.0 - 1e-14), suit);

                if (step.ElectricalJ > 0.0)
                {
                    ThermalStep passive = ThermalKernel.Advance(before, sample, dt, 0.0, suit);
                    result.HeatingActive |= step.State.CoreK > passive.State.CoreK;
                    result.CoolingActive |= step.State.CoreK < passive.State.CoreK;
                }

                result.State = step.State;
                result.ElectricalJ += step.ElectricalJ;
                result.NetExternalJ += step.NetExternalJ;
                double startDamage = ThermalInjury.DamagePerSecond(before.CoreK);
                double endDamage = ThermalInjury.DamagePerSecond(step.State.CoreK);
                result.Damage += (startDamage + endDamage) * 0.5 * dt;
            }

            if (result.ElectricalJ > availableElectricalJ)
                throw new InvalidOperationException("Le budget électrique de l'intervalle est dépassé.");

            return result;
        }
    }
}
