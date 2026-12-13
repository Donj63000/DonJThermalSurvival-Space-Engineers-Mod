using System;
using System.Globalization;
using DonJThermal.Core;
using DonJThermal.Networking;

namespace DonJThermal.Presentation
{
    internal struct ThermalHudData
    {
        public double CoreK;
        public double ShellK;
        public double AirK;
        public double SurfaceK;
        public double ExposureK;
        public double SolarWm2;
        public double PressurePa;
        public double CoreTrendKPerMinute;
        public bool HasAir;
        public bool HasSurface;
        public bool InSun;
        public bool GenericProfile;
        public bool IsVenusAtmosphere;
        public bool VolcanicExposure;
        public ShelterStatus Shelter;
        public ThermalRegulation Regulation;
    }

    internal enum ThermalHudSeverity
    {
        Normal,
        Warning,
        Danger,
        Unavailable
    }

    internal sealed class ThermalHudView
    {
        public readonly string Core;
        public readonly string Trend;
        public readonly string Suit;
        public readonly string Medium;
        public readonly string Surface;
        public readonly string Exposure;
        public readonly string Environment;
        public readonly string ProfileNote;
        public readonly string ShelterNote;
        public readonly string Regulation;
        public readonly string Warning;
        public readonly string Status;
        public readonly ThermalHudSeverity Severity;
        public readonly float GaugePosition;

        public bool HasMeasurements { get { return Status == null; } }

        public ThermalHudView(string core, string trend, string suit, string medium, string surface,
            string exposure, string environment, string profileNote, string shelterNote,
            string regulation, string warning,
            ThermalHudSeverity severity, float gaugePosition)
        {
            Core = core;
            Trend = trend;
            Suit = suit;
            Medium = medium;
            Surface = surface;
            Exposure = exposure;
            Environment = environment;
            ProfileNote = profileNote;
            ShelterNote = shelterNote;
            Regulation = regulation;
            Warning = warning;
            Severity = severity;
            GaugePosition = gaugePosition;
        }

        public ThermalHudView(string status, ThermalHudSeverity severity)
        {
            Status = status;
            Severity = severity;
        }
    }

    internal static class ThermalHudFormatter
    {
        private const double CelsiusZeroK = 273.15;
        private const double TrendThreshold = 0.02;
        private const double StaleAfterSeconds = 3.0;
        private const double GaugeLowC = 34.0;
        private const double GaugeHighC = 40.0;
        private static readonly ThermalHudView Pending = new ThermalHudView(
            "Mesures thermiques en attente", ThermalHudSeverity.Unavailable);
        private static readonly ThermalHudView Stale = new ThermalHudView(
            "Données thermiques périmées", ThermalHudSeverity.Warning);
        private static readonly ThermalHudView Suspended = new ThermalHudView(
            "Suivi thermique suspendu", ThermalHudSeverity.Warning);

        public static ThermalHudView Format(ThermalHudData data)
        {
            if (data.Regulation == ThermalRegulation.Suspended)
                return Suspended;

            if (data.Regulation == ThermalRegulation.Pending)
                return Pending;

            string medium = data.HasAir
                ? (data.Shelter == ShelterStatus.Maintained ? "Intérieur : "
                    : data.IsVenusAtmosphere ? "CO₂ : " : "Air : ")
                    + FormatCelsius(data.AirK, "+0;−0;0")
                : "Air : absent · Vide";
            string surface = data.HasSurface
                ? "Surface : " + FormatCelsius(data.SurfaceK, "+0;−0;0")
                : null;
            string exposure = "Équilibre passif : "
                + FormatCelsius(data.ExposureK, "+0;−0;0");
            string environment = data.InSun ? "Soleil" : "Ombre";
            string profileNote = data.GenericProfile ? "Profil générique" : null;
            if (data.IsVenusAtmosphere)
                profileNote = "Vénus · " + FormatPressure(data.PressurePa) + " · Non respirable";
            string shelterNote = data.Shelter == ShelterStatus.Indeterminate ? "Abri indéterminé"
                : data.VolcanicExposure && data.IsVenusAtmosphere && data.Shelter == ShelterStatus.Exterior
                    ? "Évent actif · Chaleur intense" : null;

            ThermalHudSeverity severity;
            string warning = GetWarning(data.CoreK, out severity);
            if (severity == ThermalHudSeverity.Normal && data.Regulation == ThermalRegulation.BatteryEmpty)
                severity = ThermalHudSeverity.Warning;

            // Je borne la jauge pour que le repère reste visible au-delà de sa plage.
            double gaugePosition = (data.CoreK - ToKelvin(GaugeLowC)) / (GaugeHighC - GaugeLowC);
            return new ThermalHudView(
                FormatCelsius(data.CoreK, "0.0;−0.0;0.0"), GetTrend(data),
                "Combinaison : " + FormatCelsius(data.ShellK, "+0;−0;0"),
                medium, surface, exposure, environment, profileNote, shelterNote,
                GetRegulationText(data.Regulation), warning,
                severity, (float)Math.Min(1.0, Math.Max(0.0, gaugePosition)));
        }

        public static ThermalHudView GetVisibleView(ThermalHudView snapshot, double snapshotAge,
            long snapshotCharacterId, long localCharacterId)
        {
            if (snapshot == null || snapshotCharacterId != localCharacterId)
                return Pending;

            return snapshotAge >= StaleAfterSeconds ? Stale : snapshot;
        }

        private static string GetTrend(ThermalHudData data)
        {
            if (data.CoreTrendKPerMinute >= TrendThreshold)
            {
                return data.Shelter == ShelterStatus.Maintained && data.CoreK < ToKelvin(36)
                    ? "Récupération"
                    : "En hausse";
            }

            if (data.CoreTrendKPerMinute <= -TrendThreshold)
            {
                return data.Shelter == ShelterStatus.Maintained && data.CoreK > ToKelvin(38)
                    ? "Récupération"
                    : "En baisse";
            }

            return "Stable";
        }

        private static string GetRegulationText(ThermalRegulation regulation)
        {
            switch (regulation)
            {
                case ThermalRegulation.Heating:
                    return "Chauffage actif";
                case ThermalRegulation.Cooling:
                    return "Refroidissement actif";
                case ThermalRegulation.BatteryEmpty:
                    return "Batterie vide";
                default:
                    return "Régulation en veille";
            }
        }

        private static string GetWarning(double coreK, out ThermalHudSeverity severity)
        {
            if (coreK < ToKelvin(36))
            {
                bool danger = coreK < ToKelvin(35);
                severity = danger ? ThermalHudSeverity.Danger : ThermalHudSeverity.Warning;
                return danger ? "Danger de froid" : "Alerte de refroidissement";
            }

            if (coreK > ToKelvin(38))
            {
                bool danger = coreK > ToKelvin(39);
                severity = danger ? ThermalHudSeverity.Danger : ThermalHudSeverity.Warning;
                return danger ? "Danger de surchauffe" : "Alerte de surchauffe";
            }

            severity = ThermalHudSeverity.Normal;
            return null;
        }

        private static string FormatCelsius(double kelvin, string pattern)
        {
            return (kelvin - CelsiusZeroK).ToString(pattern, CultureInfo.InvariantCulture)
                .Replace('.', ',') + " °C";
        }

        private static string FormatPressure(double pressurePa)
        {
            double pressureBar = pressurePa / 100000.0;
            return pressureBar >= 0.01
                ? pressureBar.ToString("0.00", CultureInfo.InvariantCulture).Replace('.', ',') + " bar"
                : pressurePa.ToString("0.###", CultureInfo.InvariantCulture).Replace('.', ',') + " Pa";
        }

        private static double ToKelvin(double celsius)
        {
            return celsius + CelsiusZeroK;
        }
    }
}
