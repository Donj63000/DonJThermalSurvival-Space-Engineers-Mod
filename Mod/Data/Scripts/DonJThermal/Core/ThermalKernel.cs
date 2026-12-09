using System;

namespace DonJThermal.Core
{
    public struct ThermalState
    {
        public double CoreK;
        public double ShellK;
    }

    public struct ThermalSample
    {
        public double AirK;
        public double SurfaceK;
        public double ContactK;
        public double RadiantK;

        // Flux déjà corrigé de l'ombre et de la transmission.
        public double SolarWm2;

        public double ConvectionWm2K;
        public double ContactWPerK;
        public double MetabolicW;
    }

    public struct ThermalStep
    {
        public ThermalState State;
        public double ElectricalJ;

        // Énergie ajoutée au système corps + combinaison.
        public double NetExternalJ;
    }

    public static class ThermalKernel
    {
        public const double CoreCapacity = 245000.0;
        public const double ShellCapacity = 12000.0;

        private const double Sigma = 5.670374419e-8;
        private const double Area = 1.8;
        private const double ProjectedArea = 0.45;
        private const double Absorptivity = 0.25;
        private const double Emissivity = 0.80;
        private const double Conductance = 2.0;
        private const double TargetCoreK = 310.15;
        private const double ControlGain = 100.0;

        public static ThermalStep Advance(
            ThermalState state,
            ThermalSample sample,
            double dt,
            double availableElectricalJ)
        {
            Require(state.CoreK, 1.0, 1200.0, "CoreK");
            Require(state.ShellK, 1.0, 1200.0, "ShellK");
            ValidateSample(sample);
            Require(dt, 0.000001, 0.25, "dt");
            Require(availableElectricalJ, 0.0, 1e12, "ElectricalJ");

            double bodyToShell =
                Conductance * (state.CoreK - state.ShellK);

            double demand =
                bodyToShell - sample.MetabolicW
                + ControlGain * (TargetCoreK - state.CoreK);

            double cop = 2.0;

            // Limite conservatrice lorsque la chaleur doit être
            // rejetée vers une enveloppe plus chaude que le corps.
            if (state.ShellK > state.CoreK)
            {
                double carnotCop =
                    state.CoreK / (state.ShellK - state.CoreK);

                cop = Math.Min(cop, 0.4 * carnotCop);
            }

            double heatingW =
                Math.Min(200.0, Math.Max(0.0, demand));

            double coolingW =
                Math.Min(
                    Math.Min(350.0, 200.0 * cop),
                    Math.Max(0.0, -demand));

            double requestedJ =
                (heatingW + coolingW / cop) * dt;

            if (requestedJ > availableElectricalJ)
            {
                double fraction =
                    availableElectricalJ / requestedJ;

                heatingW *= fraction;
                coolingW *= fraction;
            }

            double coolingElectricalW = coolingW / cop;
            double electricalW = heatingW + coolingElectricalW;

            double externalW = ExternalPowerUncheckedW(state.ShellK, sample);

            ThermalState next = new ThermalState
            {
                CoreK = state.CoreK + dt *
                    (sample.MetabolicW + heatingW
                    - bodyToShell - coolingW) / CoreCapacity,

                ShellK = state.ShellK + dt *
                    (bodyToShell + coolingW
                    + coolingElectricalW + externalW) / ShellCapacity
            };

            Require(next.CoreK, 1.0, 1200.0, "NextCoreK");
            Require(next.ShellK, 1.0, 1200.0, "NextShellK");

            return new ThermalStep
            {
                State = next,
                ElectricalJ = electricalW * dt,
                NetExternalJ =
                    (sample.MetabolicW + electricalW + externalW) * dt
            };
        }

        public static double Pow4(double value)
        {
            double square = value * value;
            return square * square;
        }

        private static double ExternalPowerUncheckedW(
            double shellK,
            ThermalSample sample)
        {
            double solarW =
                Absorptivity * ProjectedArea * sample.SolarWm2;

            double infraredW =
                Emissivity * Sigma * Area
                *(Pow4(sample.RadiantK) - Pow4(shellK));

            double convectionW =
                sample.ConvectionWm2K * Area
                *(sample.AirK - shellK);

            double contactW = sample.ContactWPerK > 0.0
                ? sample.ContactWPerK * (sample.ContactK - shellK)
                : 0.0;

            return solarW + infraredW + convectionW + contactW;
        }

        public static double ExternalPowerW(
            double shellK,
            ThermalSample sample)
        {
            Require(shellK, 1.0, 1300.0, "ReferenceShellK");
            ValidateSample(sample);
            return ExternalPowerUncheckedW(shellK, sample);
        }

        public static double PassiveEquilibriumK(ThermalSample sample)
        {
            ValidateSample(sample);

            double radiationUpperK = Math.Sqrt(Math.Sqrt(
                Pow4(sample.RadiantK)
                +Absorptivity * ProjectedArea * sample.SolarWm2
                /(Emissivity * Sigma * Area)));

            double upperK = radiationUpperK;

            if (sample.ConvectionWm2K > 0.0)
                upperK = Math.Max(upperK, sample.AirK);

            if (sample.ContactWPerK > 0.0)
                upperK = Math.Max(upperK, sample.ContactK);

            // Marge d'encadrement, distincte d'un plafonnement du résultat.
            upperK += 1.0;
            Require(upperK, 1.0, 1300.0, "EquilibriumUpperK");

            double lowerK = 1.0;

            if (ExternalPowerUncheckedW(lowerK, sample) < 0.0
                || ExternalPowerUncheckedW(upperK, sample) > 0.0)
            {
                throw new InvalidOperationException(
                    "Impossible d'encadrer l'équilibre thermique passif.");
            }

            for (int i = 0; i < 60; i++)
            {
                double middleK = 0.5 * (lowerK + upperK);
                double powerW = ExternalPowerUncheckedW(middleK, sample);

                if (powerW > 0.0)
                    lowerK = middleK;
                else
                    upperK = middleK;
            }

            return 0.5 * (lowerK + upperK);
        }

        private static void ValidateSample(ThermalSample sample)
        {
            Require(sample.AirK, 1.0, 1200.0, "AirK");
            Require(sample.SurfaceK, 1.0, 1200.0, "SurfaceK");
            Require(sample.RadiantK, 1.0, 1200.0, "RadiantK");
            Require(sample.SolarWm2, 0.0, 20000.0, "SolarWm2");
            Require(sample.ConvectionWm2K, 0.0, 200.0, "Convection");
            Require(sample.ContactWPerK, 0.0, 100.0, "Contact");
            Require(sample.MetabolicW, 0.0, 2000.0, "MetabolicW");

            if (sample.ContactWPerK > 0.0)
                Require(sample.ContactK, 1.0, 1200.0, "ContactK");
        }

        private static void Require(
            double value, double minimum, double maximum, string name)
        {
            if (double.IsNaN(value) || double.IsInfinity(value)
                || value < minimum || value > maximum)
            {
                throw new ArgumentException("Valeur hors des limites du modèle thermique.", name);
            }
        }
    }
}
