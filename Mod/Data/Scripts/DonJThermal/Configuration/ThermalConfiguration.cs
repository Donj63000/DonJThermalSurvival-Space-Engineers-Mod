using System;
using DonJThermal.Core;

namespace DonJThermal.Configuration
{
    public sealed class ThermalConfiguration
    {
        public const int CurrentConfigurationVersion = 3;
        public const string ClimateModelRevision = "3";

        // L'absence du champ dans un ancien XML doit donner 0.
        public int ConfigurationVersion;

        public double SuitEnergyEquivalentWh = 100.0;
        public double ShelterTemperatureC = 20.0;
        public double ShelterConvectionWm2K = 5.0;
        public double MinimumShelterPressure = 0.7;
        public double ShelterMemorySeconds = 3.0;
        public double MaximumWeatherCorrectionK = 30.0;
        public double RaycastDistanceMeters = 2000.0;
        public double PlanetInfluenceFalloffMeters = 15000.0;
        public double UnconditionedSpaceWallK = 230.0;
        public double ClimateAxisX;
        public double ClimateAxisY = 1.0;
        public double ClimateAxisZ;
        public bool UseProfileSolarFlux = true;
        public double HudX = 0.02;
        public double HudY = 0.72;
        public double HudScale = 0.8;

        // Je conserve les valeurs historiques à la désérialisation des anciens mondes.
        public ClimateProfile[] Profiles =
        {
            CreateProfile("EarthLike", true, 5, 25, 0, 45, 5.0),
            CreateProfile("Mars", true, -83, -13, -93, 17, 0.5, 586.0),
            CreateProfile("Moon", false, 0, 0, -173, 127, 0.0),
            CreateProfile("Europa", true, -120, -70, -150, -80, 1.0),
            CreateProfile("Titan", true, -35, 5, -50, 20, 2.0),
            CreateProfile("Triton", true, -60, -20, -75, -25, 1.5),
            CreateProfile("Pertam", true, 15, 50, 5, 80, 3.0),
            CreateProfile("Alien", true, 5, 40, -5, 65, 5.0, densityReference: 1.2)
        };

        public ClimateProfile GenericProfile =
            CreateProfile("Generic", true, -30, 25, -50, 50, 2.0);

        public static ThermalConfiguration CreateDefault()
        {
            var configuration = new ThermalConfiguration();

            configuration.Profiles = new[]
            {
                CreateProfile("EarthLike", true, 5, 25, 0, 45, 5.0),
                CreateProfile("Mars", true, -83, -13, -93, 17, 0.5, 586.0),
                CreateProfile("Moon", false, 0, 0, -173, 127, 0.0),

                CreateColdProfile(
                    "Europa", -200, -160, -220, -140,
                    1.0, 50.0, 5.0, 0.2, 0.0, 10.0),

                CreateColdProfile(
                    "Titan", -183, -177, -185, -175,
                    2.0, 15.0, 2.0, 0.1, 0.1, 5.0),

                CreateColdProfile(
                    "Triton", -238, -233, -240, -230,
                    1.5, 1.5, 1.0, 0.0, 0.0, 2.0),

                CreateProfile("Pertam", true, 15, 50, 5, 80, 3.0),
                CreateProfile(
                    "Alien", true, 5, 40, -5, 65, 5.0,
                    densityReference: 1.2),
                CreateVenusProfile()
            };

            configuration.ConfigurationVersion = CurrentConfigurationVersion;
            configuration.Validate();
            return configuration;
        }

        public ClimateProfile GetProfile(string subtypeId)
        {
            ClimateProfile specific = FindProfile(subtypeId);
            if (specific != null)
                return specific;

            // J'utilise l'identifiant du générateur relevé dans le mod Workshop Europa.
            if (string.Equals(subtypeId, "RSS_Europa", StringComparison.Ordinal))
                return FindProfile("Europa") ?? GenericProfile;

            if (string.Equals(subtypeId, VenusRelief.SubtypeId, StringComparison.Ordinal)
                || string.Equals(subtypeId, VenusReliefs.SubtypeId, StringComparison.Ordinal))
                return FindProfile(VenusAtmosphere.SubtypeId) ?? GenericProfile;

            return GenericProfile;
        }

        internal ClimateProfile FindProfile(string subtypeId)
        {
            foreach (ClimateProfile profile in Profiles)
            {
                if (string.Equals(profile.SubtypeId, subtypeId, StringComparison.Ordinal))
                    return profile;
            }

            return null;
        }

        public void Validate()
        {
            ThermalLimits.Require(SuitEnergyEquivalentWh, 1.0, 1000000.0, "SuitEnergyEquivalentWh");
            ThermalLimits.Require(ShelterTemperatureC, -150.0, 200.0, "ShelterTemperatureC");
            ThermalLimits.Require(ShelterConvectionWm2K, 0.0, 200.0, "ShelterConvectionWm2K");
            ThermalLimits.Require(MinimumShelterPressure, 0.01, 1.0, "MinimumShelterPressure");
            ThermalLimits.Require(ShelterMemorySeconds, 0.0, 10.0, "ShelterMemorySeconds");
            ThermalLimits.Require(MaximumWeatherCorrectionK, 0.0, 50.0, "MaximumWeatherCorrectionK");
            ThermalLimits.Require(RaycastDistanceMeters, 10.0, 100000.0, "RaycastDistanceMeters");
            ThermalLimits.Require(PlanetInfluenceFalloffMeters, 1.0, 1000000.0, "PlanetInfluenceFalloffMeters");
            ThermalLimits.Require(UnconditionedSpaceWallK, 1.0, 1200.0, "UnconditionedSpaceWallK");
            ThermalLimits.Require(ClimateAxisX, -1.0, 1.0, "ClimateAxisX");
            ThermalLimits.Require(ClimateAxisY, -1.0, 1.0, "ClimateAxisY");
            ThermalLimits.Require(ClimateAxisZ, -1.0, 1.0, "ClimateAxisZ");
            double axisLengthSquared = ClimateAxisX * ClimateAxisX
                + ClimateAxisY * ClimateAxisY + ClimateAxisZ * ClimateAxisZ;
            ThermalLimits.Require(axisLengthSquared, 0.000001, 3.0, "ClimateAxis");
            ThermalLimits.Require(HudX, 0.0, 0.95, "HudX");
            ThermalLimits.Require(HudY, 0.0, 0.95, "HudY");
            ThermalLimits.Require(HudScale, 0.35, 1.5, "HudScale");

            if (GenericProfile == null)
                throw new ArgumentException("Le profil générique est absent.", "GenericProfile");
            if (ConfigurationVersion == CurrentConfigurationVersion && !GenericProfile.HasAir)
                throw new ArgumentException("Le profil générique doit fournir une calibration gazeuse.", "GenericProfile");
            GenericProfile.Validate(MaximumWeatherCorrectionK);

            if (Profiles == null)
                throw new ArgumentException("La liste des profils est absente.", "Profiles");

            for (int i = 0; i < Profiles.Length; i++)
            {
                ClimateProfile profile = Profiles[i];
                if (profile == null)
                    throw new ArgumentException("Un profil planétaire est absent.", "Profiles");
                profile.Validate(MaximumWeatherCorrectionK);

                for (int j = 0; j < i; j++)
                {
                    if (string.Equals(profile.SubtypeId, Profiles[j].SubtypeId, StringComparison.Ordinal))
                        throw new ArgumentException("SubtypeId en double : " + profile.SubtypeId, "Profiles");
                }
            }
        }

        private static ClimateProfile CreateVenusProfile()
        {
            double referenceC = VenusAtmosphere.Evaluate(0.0).TemperatureK - 273.15;
            ClimateProfile profile = CreateProfile(VenusAtmosphere.SubtypeId, true,
                referenceC, referenceC, referenceC, referenceC, 40.0, 2601.3,
                VenusAtmosphere.ReferenceDensityKgM3 / VenusAtmosphere.StandardAirDensityKgM3);
            profile.UseVenusAtmosphere = true;
            profile.AirLatitudeCoolingK = 0.0;
            profile.SurfaceLatitudeCoolingK = 0.0;
            profile.AirLapseKPerKm = 0.0;
            profile.SurfaceLapseKPerKm = 0.0;
            profile.MaxAirAltitudeCoolingK = 0.0;
            profile.MaxSurfaceAltitudeCoolingK = 0.0;
            profile.AirWeatherWeight = 0.0;
            profile.SurfaceWeatherWeight = 0.0;
            profile.WeatherAdjustmentScaleK = 0.0;
            profile.AtmosphericSolarTransmission = 0.025;
            profile.SkyCoolingK = 0.0;
            return profile;
        }

        private static ClimateProfile CreateColdProfile(
            string subtypeId,
            double airNightC,
            double airDayC,
            double surfaceNightC,
            double surfaceDayC,
            double convectionReferenceWm2K,
            double solarFluxWm2,
            double latitudeCoolingK,
            double airWeatherWeight,
            double surfaceWeatherWeight,
            double skyCoolingK)
        {
            ClimateProfile profile = CreateProfile(
                subtypeId, true,
                airNightC, airDayC,
                surfaceNightC, surfaceDayC,
                convectionReferenceWm2K, solarFluxWm2);

            profile.AirLatitudeCoolingK = latitudeCoolingK;
            profile.SurfaceLatitudeCoolingK = latitudeCoolingK;

            profile.AirLapseKPerKm = 0.0;
            profile.SurfaceLapseKPerKm = 0.0;
            profile.MaxAirAltitudeCoolingK = 0.0;
            profile.MaxSurfaceAltitudeCoolingK = 0.0;

            profile.AirWeatherWeight = airWeatherWeight;
            profile.SurfaceWeatherWeight = surfaceWeatherWeight;
            profile.SkyCoolingK = skyCoolingK;

            return profile;
        }

        private static ClimateProfile CreateProfile(string subtypeId, bool hasAir,
            double airNightC, double airDayC, double surfaceNightC, double surfaceDayC,
            double convectionReferenceWm2K, double solarFluxWm2 = ClimateModel.SpaceSolarFluxWm2,
            double densityReference = 1.0)
        {
            return new ClimateProfile
            {
                SubtypeId = subtypeId,
                HasAir = hasAir,
                AirNightC = airNightC,
                AirDayC = airDayC,
                SurfaceNightC = surfaceNightC,
                SurfaceDayC = surfaceDayC,
                ConvectionReferenceWm2K = convectionReferenceWm2K,
                SolarFluxWm2 = solarFluxWm2,
                DensityReference = densityReference
            };
        }
    }

    public sealed class ClimateProfile
    {
        public string SubtypeId;
        // Ce champ désigne la calibration du profil. La densité du moteur détermine la présence de gaz.
        public bool HasAir = true;
        public bool DisableAtmosphericExchange;
        public bool UseVenusAtmosphere;
        public double AirNightC;
        public double AirDayC;
        public double SurfaceNightC;
        public double SurfaceDayC;
        public double AirLatitudeCoolingK = 12.0;
        public double SurfaceLatitudeCoolingK = 5.0;
        public double AirLapseKPerKm = 6.5;
        public double SurfaceLapseKPerKm = 2.0;
        public double MaxAirAltitudeCoolingK = 45.0;
        public double MaxSurfaceAltitudeCoolingK = 20.0;
        public double AirWeatherWeight = 1.0;
        public double SurfaceWeatherWeight = 0.5;
        public double WeatherAdjustmentScaleK = 25.0;
        public double DensityReference = 1.0;
        public double ConvectionReferenceWm2K = 5.0;
        public double AtmosphericSolarTransmission = 0.8;
        public double SkyCoolingK = 20.0;
        public double SolarFluxWm2 = ClimateModel.SpaceSolarFluxWm2;

        internal void Validate(double maximumWeatherCorrectionK)
        {
            if (string.IsNullOrWhiteSpace(SubtypeId))
                throw new ArgumentException("Il manque le SubtypeId du profil planétaire.", "SubtypeId");
            if (UseVenusAtmosphere && !HasAir)
                throw new ArgumentException("Le modèle de Vénus exige une atmosphère.", "UseVenusAtmosphere");

            ValidateBand(AirNightC, AirDayC, AirLatitudeCoolingK, AirLapseKPerKm,
                MaxAirAltitudeCoolingK, AirWeatherWeight, maximumWeatherCorrectionK, "Air");
            ValidateBand(SurfaceNightC, SurfaceDayC, SurfaceLatitudeCoolingK, SurfaceLapseKPerKm,
                MaxSurfaceAltitudeCoolingK, SurfaceWeatherWeight, maximumWeatherCorrectionK, "Surface");
            ThermalLimits.Require(DensityReference, 0.001, 100.0, "DensityReference");
            ThermalLimits.Require(WeatherAdjustmentScaleK, 0.0, 100.0, "WeatherAdjustmentScaleK");
            ThermalLimits.Require(ConvectionReferenceWm2K, 0.0, 200.0, "ConvectionReferenceWm2K");
            ThermalLimits.Require(AtmosphericSolarTransmission, 0.0, 1.0, "AtmosphericSolarTransmission");
            ThermalLimits.Require(SolarFluxWm2, 0.0, 20000.0, "SolarFluxWm2");
            ThermalLimits.Require(SkyCoolingK, 0.0, 200.0, "SkyCoolingK");
            double minimumAirK = ClimateModel.ToKelvin(AirNightC) - AirLatitudeCoolingK
                - MaxAirAltitudeCoolingK - AirWeatherWeight * maximumWeatherCorrectionK;
            if (HasAir && !DisableAtmosphericExchange)
                ThermalLimits.Require(SkyCoolingK, 0.0, minimumAirK - 1.0, "SkyCoolingK");
        }

        private static void ValidateBand(double nightC, double dayC, double latitudeCoolingK,
            double lapseKPerKm, double maxAltitudeCoolingK, double weatherWeight,
            double maximumWeatherCorrectionK, string name)
        {
            ThermalLimits.Require(nightC, -272.15, 926.85, name + "NightC");
            ThermalLimits.Require(dayC, nightC, 926.85, name + "DayC");
            ThermalLimits.Require(latitudeCoolingK, 0.0, 100.0, name + "LatitudeCoolingK");
            ThermalLimits.Require(lapseKPerKm, 0.0, 50.0, name + "LapseKPerKm");
            ThermalLimits.Require(maxAltitudeCoolingK, 0.0, 150.0, "Max" + name + "AltitudeCoolingK");
            ThermalLimits.Require(weatherWeight, 0.0, 1.0, name + "WeatherWeight");
            double weatherK = weatherWeight * maximumWeatherCorrectionK;
            ThermalLimits.Require(ClimateModel.ToKelvin(nightC) - latitudeCoolingK
                - maxAltitudeCoolingK - weatherK, 1.0, 1200.0, name + "MinimumK");
            ThermalLimits.Require(ClimateModel.ToKelvin(dayC) + weatherK, 1.0, 1200.0, name + "MaximumK");
        }
    }
}
