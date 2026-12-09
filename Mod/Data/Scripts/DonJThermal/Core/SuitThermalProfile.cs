using System;

namespace DonJThermal.Core
{
    public sealed class SuitThermalProfile
    {
        public const string VenusSubtypeId = "DonJVenusReinforcedSuit";

        public static readonly SuitThermalProfile Standard = new SuitThermalProfile(
            false, 12000.0, 1.8, 0.45, 0.25, 0.80, 2.0, 200.0, 350.0, 1.0);

        public static readonly SuitThermalProfile VenusReinforced = new SuitThermalProfile(
            true, 60000.0, 2.2, 0.60, 0.12, 0.75, 0.12, 1200.0, 800.0, 8.0);

        public bool IsReinforced { get; private set; }
        public double ShellCapacityJPerK { get; private set; }
        public double SurfaceAreaM2 { get; private set; }
        public double ProjectedAreaM2 { get; private set; }
        public double Absorptivity { get; private set; }
        public double Emissivity { get; private set; }
        public double ConductanceWPerK { get; private set; }
        public double MaximumElectricalPowerW { get; private set; }
        public double MaximumCoolingPowerW { get; private set; }
        public double EnergyCapacityMultiplier { get; private set; }

        private SuitThermalProfile(bool reinforced, double shellCapacityJPerK,
            double surfaceAreaM2, double projectedAreaM2, double absorptivity,
            double emissivity, double conductanceWPerK, double maximumElectricalPowerW,
            double maximumCoolingPowerW, double energyCapacityMultiplier)
        {
            IsReinforced = reinforced;
            ShellCapacityJPerK = shellCapacityJPerK;
            SurfaceAreaM2 = surfaceAreaM2;
            ProjectedAreaM2 = projectedAreaM2;
            Absorptivity = absorptivity;
            Emissivity = emissivity;
            ConductanceWPerK = conductanceWPerK;
            MaximumElectricalPowerW = maximumElectricalPowerW;
            MaximumCoolingPowerW = maximumCoolingPowerW;
            EnergyCapacityMultiplier = energyCapacityMultiplier;
        }

        public static SuitThermalProfile ForCharacter(string subtypeId)
        {
            return string.Equals(subtypeId, VenusSubtypeId, StringComparison.Ordinal)
                ? VenusReinforced : Standard;
        }

        public double MetabolicPowerW(double ordinaryPowerW, bool moving)
        {
            return IsReinforced && moving ? Math.Max(250.0, ordinaryPowerW) : ordinaryPowerW;
        }
    }
}
