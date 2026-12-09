using System;
using System.Collections.Generic;
using DonJThermal.Core;

namespace DonJThermal.Configuration
{
    public static class ThermalConfigurationMigration
    {
        private static readonly ThermalConfiguration Standard = ThermalConfiguration.CreateDefault();

        public static bool Upgrade(ThermalConfiguration configuration)
        {
            if (configuration == null)
                throw new ArgumentNullException("configuration");

            int version = configuration.ConfigurationVersion;
            if (version == ThermalConfiguration.CurrentConfigurationVersion)
                return false;
            if (version < 0 || version > ThermalConfiguration.CurrentConfigurationVersion)
                throw new InvalidOperationException("Version de configuration thermique non prise en charge : " + version + ".");
            if (configuration.Profiles == null || configuration.GenericProfile == null)
                throw new InvalidOperationException("La configuration thermique doit contenir sa liste de profils et son profil générique.");

            var historical = new ThermalConfiguration();
            var target = ThermalConfiguration.CreateDefault();
            var profiles = new List<ClimateProfile>(configuration.Profiles);
            foreach (ClimateProfile profile in profiles)
            {
                if (profile == null)
                    throw new InvalidOperationException("Un profil planétaire est absent.");
                if (version < 2)
                    UpgradeProfile(profile, historical.FindProfile(profile.SubtypeId), target.FindProfile(profile.SubtypeId));
            }

            foreach (ClimateProfile profile in target.Profiles)
            {
                if ((version < 2 || profile.SubtypeId == VenusAtmosphere.SubtypeId)
                    && configuration.FindProfile(profile.SubtypeId) == null)
                    profiles.Add(profile);
            }

            if (version < 2)
                UpgradeProfile(configuration.GenericProfile, historical.GenericProfile, target.GenericProfile);
            configuration.Profiles = profiles.ToArray();
            configuration.ConfigurationVersion = ThermalConfiguration.CurrentConfigurationVersion;
            return true;
        }

        internal static string DescribeOverrides(ClimateProfile profile)
        {
            ClimateProfile standard = Standard.FindProfile(profile.SubtypeId);
            if (standard == null && profile.SubtypeId == Standard.GenericProfile.SubtypeId)
                standard = Standard.GenericProfile;
            if (standard == null)
                return profile.DisableAtmosphericExchange
                    ? "profil personnalisé, échanges atmosphériques désactivés"
                    : "profil personnalisé";

            var overrides = new List<string>();
            if (!AirMatches(profile, standard) || profile.HasAir != standard.HasAir)
                overrides.Add("air");
            if (!SurfaceMatches(profile, standard))
                overrides.Add("surface");
            if (profile.SolarFluxWm2 != standard.SolarFluxWm2)
                overrides.Add("flux solaire");
            if (profile.DisableAtmosphericExchange)
                overrides.Add("échanges atmosphériques désactivés");
            if (!ExchangeMatches(profile, standard))
                overrides.Add("paramètres d'échange");
            if (profile.UseVenusAtmosphere != standard.UseVenusAtmosphere)
                overrides.Add("modèle atmosphérique");
            return overrides.Count == 0 ? "aucune" : string.Join(", ", overrides.ToArray());
        }

        private static void UpgradeProfile(ClimateProfile profile, ClimateProfile historical, ClimateProfile target)
        {
            // Je sépare le choix de désactiver les échanges de la calibration du gaz.
            if (!profile.HasAir && (historical == null || historical.HasAir))
            {
                profile.DisableAtmosphericExchange = true;
                profile.HasAir = target != null && target.HasAir;
            }
            if (historical == null || target == null)
                return;

            if (AirMatches(profile, historical))
            {
                profile.AirNightC = target.AirNightC;
                profile.AirDayC = target.AirDayC;
                profile.AirLatitudeCoolingK = target.AirLatitudeCoolingK;
                profile.AirLapseKPerKm = target.AirLapseKPerKm;
                profile.MaxAirAltitudeCoolingK = target.MaxAirAltitudeCoolingK;
                profile.AirWeatherWeight = target.AirWeatherWeight;
                profile.SkyCoolingK = target.SkyCoolingK;
            }

            if (SurfaceMatches(profile, historical))
            {
                profile.SurfaceNightC = target.SurfaceNightC;
                profile.SurfaceDayC = target.SurfaceDayC;
                profile.SurfaceLatitudeCoolingK = target.SurfaceLatitudeCoolingK;
                profile.SurfaceLapseKPerKm = target.SurfaceLapseKPerKm;
                profile.MaxSurfaceAltitudeCoolingK = target.MaxSurfaceAltitudeCoolingK;
                profile.SurfaceWeatherWeight = target.SurfaceWeatherWeight;
            }

            if (profile.SolarFluxWm2 == historical.SolarFluxWm2)
                profile.SolarFluxWm2 = target.SolarFluxWm2;

            if (ExchangeMatches(profile, historical))
            {
                profile.DensityReference = target.DensityReference;
                profile.ConvectionReferenceWm2K = target.ConvectionReferenceWm2K;
                profile.AtmosphericSolarTransmission = target.AtmosphericSolarTransmission;
            }
        }

        private static bool AirMatches(ClimateProfile current, ClimateProfile baseline)
        {
            return current.AirNightC == baseline.AirNightC
                && current.AirDayC == baseline.AirDayC
                && current.AirLatitudeCoolingK == baseline.AirLatitudeCoolingK
                && current.AirLapseKPerKm == baseline.AirLapseKPerKm
                && current.MaxAirAltitudeCoolingK == baseline.MaxAirAltitudeCoolingK
                && current.AirWeatherWeight == baseline.AirWeatherWeight
                && current.WeatherAdjustmentScaleK == baseline.WeatherAdjustmentScaleK
                && current.SkyCoolingK == baseline.SkyCoolingK;
        }

        private static bool SurfaceMatches(ClimateProfile current, ClimateProfile baseline)
        {
            return current.SurfaceNightC == baseline.SurfaceNightC
                && current.SurfaceDayC == baseline.SurfaceDayC
                && current.SurfaceLatitudeCoolingK == baseline.SurfaceLatitudeCoolingK
                && current.SurfaceLapseKPerKm == baseline.SurfaceLapseKPerKm
                && current.MaxSurfaceAltitudeCoolingK == baseline.MaxSurfaceAltitudeCoolingK
                && current.SurfaceWeatherWeight == baseline.SurfaceWeatherWeight
                && current.WeatherAdjustmentScaleK == baseline.WeatherAdjustmentScaleK;
        }

        private static bool ExchangeMatches(ClimateProfile current, ClimateProfile baseline)
        {
            return current.DensityReference == baseline.DensityReference
                && current.ConvectionReferenceWm2K == baseline.ConvectionReferenceWm2K
                && current.AtmosphericSolarTransmission == baseline.AtmosphericSolarTransmission;
        }
    }
}
