using System;
using System.Collections.Generic;
using DonJThermal.Configuration;

namespace DonJThermal.Core
{
    public enum ShelterStatus
    {
        Exterior = 0,
        Maintained = 1,
        Indeterminate = 2
    }

    public struct ClimateInputs
    {
        public string AtmosphereSubtypeId;
        public string GroundSubtypeId;
        public bool HasGroundReference;
        public double GroundK;
        public double VentHeat;
        public double ContactK;
        public double IncidentSolarWm2;
        public IList<RadiativeContribution> PlanetRadiation;
        public bool HasGenericPlanetCalibration;

        // Angles et altitude de l'air au personnage. Le terrain est évalué à son altitude propre.
        public double SunRadialDot;
        public double LatitudeAxisDot;
        public double AltitudeMeters;
        public double AtmosphericDensity;
        public double WindFactor;
        public double WeatherTemperatureDeltaK;
        public double WeatherSolarTransmission;
        public double WallViewFraction;
        public double WallK;
        public double ContactWPerK;
        public double MetabolicW;
        public bool SunVisible;
        public ShelterStatus ShelterStatus;
    }

    public struct ClimateResult
    {
        public ThermalSample Sample;
        public bool HasAir;
        public bool HasSurface;
        public double DisplaySurfaceK;
        public bool IsGenericProfile;
        public bool SunVisible;
        public string ProfileSubtypeId;
        public ShelterStatus ShelterStatus;
        public bool ShelterVerified;
        public bool IsVenusAtmosphere;
        public bool VolcanicExposure;
        public double PressurePa;

        public bool IsMaintainedShelter { get { return ShelterStatus == ShelterStatus.Maintained; } }
    }

    public static class ClimateModel
    {
        public const double SpaceSolarFluxWm2 = 1361.0;
        public const double SpaceRadiantK = 3.0;
        private static readonly RadiativeContribution[] NoPlanetRadiation = new RadiativeContribution[0];

        public static double ToKelvin(double temperatureC)
        {
            return temperatureC + 273.15;
        }

        public static ClimateResult Evaluate(ThermalConfiguration configuration, ClimateInputs input)
        {
            if (configuration == null)
                throw new ArgumentNullException("configuration");

            Validate(input);
            bool maintained = input.ShelterStatus == ShelterStatus.Maintained;
            bool hasGas = !maintained && input.AtmosphericDensity > 0.0;
            double airK = SpaceRadiantK;
            double groundK = input.HasGroundReference ? input.GroundK : SpaceRadiantK;
            double skyK = SpaceRadiantK;
            double convection = 0.0;
            double pressurePa = 0.0;
            double venusInfraredOpacity = 0.0;
            bool isVenusAtmosphere = false;
            double solarWm2 = configuration.UseProfileSolarFlux ? input.IncidentSolarWm2 : SpaceSolarFluxWm2;
            bool genericProfile = input.HasGenericPlanetCalibration
                || (input.HasGroundReference && ReferenceEquals(
                    configuration.GetProfile(input.GroundSubtypeId), configuration.GenericProfile));

            if (hasGas)
            {
                ClimateProfile requestedProfile = configuration.GetProfile(input.AtmosphereSubtypeId);
                ClimateProfile profile = requestedProfile.HasAir ? requestedProfile : configuration.GenericProfile;
                genericProfile |= ReferenceEquals(profile, configuration.GenericProfile);
                airK = CalculateAirTemperatureK(profile, input, configuration.MaximumWeatherCorrectionK);
                VenusAtmosphereState venus = default(VenusAtmosphereState);
                if (profile.UseVenusAtmosphere)
                {
                    venus = VenusAtmosphere.Evaluate(input.AltitudeMeters);
                    pressurePa = venus.PressurePa;
                    hasGas = pressurePa > 0.0;
                    isVenusAtmosphere = hasGas;
                    if (!hasGas)
                        airK = SpaceRadiantK;
                }
                if (!requestedProfile.DisableAtmosphericExchange && !profile.DisableAtmosphericExchange)
                {
                    if (profile.UseVenusAtmosphere)
                    {
                        double normalizedDensity = venus.DensityKgM3 / VenusAtmosphere.StandardAirDensityKgM3
                            / profile.DensityReference;
                        venusInfraredOpacity = VenusAtmosphere.InfraredOpacity(pressurePa);
                        convection = ConvectionCoefficient(profile, normalizedDensity, input.WindFactor);
                        solarWm2 *= VenusAtmosphere.SolarTransmission(input.AltitudeMeters,
                            profile.AtmosphericSolarTransmission);
                    }
                    else
                    {
                        double normalizedDensity = input.AtmosphericDensity / profile.DensityReference;
                        double atmosphere = Math.Min(1.0, normalizedDensity);
                        skyK = Math.Sqrt(Math.Sqrt(Interpolate(ThermalKernel.Pow4(SpaceRadiantK),
                            ThermalKernel.Pow4(airK - profile.SkyCoolingK), atmosphere)));
                        convection = ConvectionCoefficient(profile, normalizedDensity, input.WindFactor);
                        solarWm2 *= Interpolate(1.0, profile.AtmosphericSolarTransmission, atmosphere)
                            * Interpolate(1.0, input.WeatherSolarTransmission, atmosphere);
                    }
                }
            }

            // Une ombre locale coupe le flux direct et garde la phase climatique de la planète.
            bool sunVisible = input.SunVisible && !maintained;
            double contact = maintained ? 0.0 : input.ContactWPerK;
            double radiantK;
            if (maintained)
            {
                airK = ToKelvin(configuration.ShelterTemperatureC);
                radiantK = airK;
                convection = configuration.ShelterConvectionWm2K;
            }
            else
            {
                radiantK = RadiativeEnvironment.ComposeTemperatureK(input.PlanetRadiation ?? NoPlanetRadiation,
                    skyK, input.WallViewFraction, input.WallK);
                if (venusInfraredOpacity > 0.0)
                    radiantK = Math.Sqrt(Math.Sqrt(Interpolate(ThermalKernel.Pow4(radiantK),
                        ThermalKernel.Pow4(airK), venusInfraredOpacity)));
            }

            return new ClimateResult
            {
                Sample = new ThermalSample
                {
                    AirK = airK,
                    SurfaceK = groundK,
                    ContactK = input.ContactK,
                    RadiantK = radiantK,
                    SolarWm2 = sunVisible ? solarWm2 : 0.0,
                    ConvectionWm2K = convection,
                    ContactWPerK = contact,
                    MetabolicW = input.MetabolicW
                },
                HasAir = maintained || hasGas,
                HasSurface = contact > 0.0 || input.HasGroundReference,
                DisplaySurfaceK = contact > 0.0 ? input.ContactK : groundK,
                IsGenericProfile = genericProfile,
                ProfileSubtypeId = input.GroundSubtypeId ?? input.AtmosphereSubtypeId,
                SunVisible = sunVisible,
                ShelterStatus = input.ShelterStatus,
                IsVenusAtmosphere = isVenusAtmosphere,
                VolcanicExposure = isVenusAtmosphere && LocalHeat(input) > 0.015,
                PressurePa = pressurePa
            };
        }

        public static double SurfaceTemperatureK(
            ClimateProfile profile,
            double sunRadialDot,
            double latitudeAxisDot,
            double surfaceElevationMeters,
            double weatherDeltaK,
            double maximumWeatherCorrectionK)
        {
            if (profile == null)
                throw new ArgumentNullException("profile");

            ThermalLimits.Require(sunRadialDot, -1.0, 1.0, "sunRadialDot");
            ThermalLimits.Require(latitudeAxisDot, -1.0, 1.0, "latitudeAxisDot");
            ThermalLimits.Require(
                surfaceElevationMeters,
                -double.MaxValue, double.MaxValue,
                "surfaceElevationMeters");
            ThermalLimits.Require(
                weatherDeltaK,
                -double.MaxValue, double.MaxValue,
                "weatherDeltaK");
            ThermalLimits.Require(
                maximumWeatherCorrectionK, 0.0, 50.0,
                "maximumWeatherCorrectionK");

            if (profile.UseVenusAtmosphere)
                return VenusAtmosphere.Evaluate(surfaceElevationMeters).TemperatureK;

            double latitude =
                Math.Abs(Math.Asin(latitudeAxisDot)) / (Math.PI * 0.5);

            double elevationKm =
                Math.Max(0.0, surfaceElevationMeters) / 1000.0;

            double weatherK = Math.Max(
                -maximumWeatherCorrectionK,
                Math.Min(maximumWeatherCorrectionK, weatherDeltaK));

            double correctionK =
                -latitude * profile.SurfaceLatitudeCoolingK
                -Math.Min(
                    profile.MaxSurfaceAltitudeCoolingK,
                    elevationKm * profile.SurfaceLapseKPerKm)
                +weatherK * profile.SurfaceWeatherWeight;

            double nightK = ToKelvin(profile.SurfaceNightC) + correctionK;
            double dayK = ToKelvin(profile.SurfaceDayC) + correctionK;

            ThermalLimits.Require(nightK, 1.0, 1200.0, "SurfaceNightK");
            ThermalLimits.Require(dayK, nightK, 1200.0, "SurfaceDayK");

            double incidence = Math.Max(0.0, sunRadialDot);
            double fourthPower =
                ThermalKernel.Pow4(nightK)
                +incidence * (
                    ThermalKernel.Pow4(dayK)
                    -ThermalKernel.Pow4(nightK));

            return Math.Sqrt(Math.Sqrt(fourthPower));
        }

        public static ClimateProfile AtmosphereProfile(ThermalConfiguration configuration, string subtypeId)
        {
            ClimateProfile profile = configuration.GetProfile(subtypeId);
            return profile.HasAir ? profile : configuration.GenericProfile;
        }

        public static double AirTemperatureK(ThermalConfiguration configuration, ClimateInputs input)
        {
            return CalculateAirTemperatureK(AtmosphereProfile(configuration, input.AtmosphereSubtypeId),
                input, configuration.MaximumWeatherCorrectionK);
        }

        public static double BlendSolarFluxWm2(double weightedFluxWm2, double sumWeights)
        {
            ThermalLimits.Require(sumWeights, 0.0, int.MaxValue, "SolarInfluenceWeight");
            ThermalLimits.Require(weightedFluxWm2, 0.0, double.MaxValue, "WeightedSolarWm2");
            double spaceWeight = Math.Max(0.0, 1.0 - sumWeights);
            double flux = (spaceWeight * SpaceSolarFluxWm2 + weightedFluxWm2) / (spaceWeight + sumWeights);
            // Je tolère l'arrondi du mélange lorsque chaque profil vaut le maximum autorisé.
            ThermalLimits.Require(flux, 0.0, 20000.0 + 1e-8, "IncidentSolarWm2");
            return Math.Min(20000.0, flux);
        }

        private static double LocalHeat(ClimateInputs input)
        {
            return input.AtmosphereSubtypeId == VenusReliefs.SubtypeId && input.ShelterStatus == ShelterStatus.Exterior
                ? input.VentHeat : 0;
        }

        private static double CalculateAirTemperatureK(
            ClimateProfile profile, ClimateInputs input, double maximumWeatherCorrectionK)
        {
            if (profile.UseVenusAtmosphere)
                return VenusAtmosphere.Evaluate(input.AltitudeMeters).TemperatureK + VenusVolcanism.AirRiseK * LocalHeat(input);

            double day = (1.0 + input.SunRadialDot) * 0.5;
            double latitude = Math.Abs(Math.Asin(input.LatitudeAxisDot)) / (Math.PI * 0.5);
            double altitudeKm = Math.Max(0.0, input.AltitudeMeters) / 1000.0;
            double weatherK = Clamp(input.WeatherTemperatureDeltaK,
                -maximumWeatherCorrectionK, maximumWeatherCorrectionK);

            return ToKelvin(Interpolate(profile.AirNightC, profile.AirDayC, day))
                - latitude * profile.AirLatitudeCoolingK
                - Math.Min(profile.MaxAirAltitudeCoolingK, altitudeKm * profile.AirLapseKPerKm)
                + weatherK * profile.AirWeatherWeight;
        }

        private static double ConvectionCoefficient(
            ClimateProfile profile,
            double normalizedDensity,
            double windFactor)
        {
            ThermalLimits.Require(normalizedDensity, 0.0, 100000.0, "density");
            ThermalLimits.Require(windFactor, 0.0, 4.0, "windFactor");

            const double WindResponse = 0.5; // Calibration de jeu.

            double windBoost =
                1.0 + WindResponse * Math.Max(0.0, windFactor - 1.0);

            return Math.Min(
                200.0,
                profile.ConvectionReferenceWm2K
                *Math.Sqrt(normalizedDensity)
                *windBoost);
        }

        private static double Interpolate(double from, double to, double factor)
        {
            return from + (to - from) * factor;
        }

        private static double Clamp(double value, double minimum, double maximum)
        {
            return Math.Max(minimum, Math.Min(maximum, value));
        }

        private static void Validate(ClimateInputs input)
        {
            ThermalLimits.Require(input.SunRadialDot, -1.0, 1.0, "SunRadialDot");
            ThermalLimits.Require(input.LatitudeAxisDot, -1.0, 1.0, "LatitudeAxisDot");
            ThermalLimits.Require(input.AltitudeMeters, -double.MaxValue, double.MaxValue, "AltitudeMeters");
            ThermalLimits.Require(input.AtmosphericDensity, 0.0, 100.0, "AtmosphericDensity");
            ThermalLimits.Require(input.VentHeat, 0.0, 1.0, "VentHeat");
            ThermalLimits.Require(input.WindFactor, 0.0, 4.0, "WindFactor");
            ThermalLimits.Require(input.WeatherTemperatureDeltaK, -double.MaxValue, double.MaxValue, "WeatherTemperatureDeltaK");
            ThermalLimits.Require(input.WeatherSolarTransmission, 0.0, 1.0, "WeatherSolarTransmission");
            ThermalLimits.Require(input.IncidentSolarWm2, 0.0, 20000.0, "IncidentSolarWm2");
            ThermalLimits.Require(input.WallViewFraction, 0.0, 1.0, "WallViewFraction");
            ThermalLimits.Require(input.ContactWPerK, 0.0, 100.0, "ContactWPerK");
            ThermalLimits.Require(input.MetabolicW, 0.0, 2000.0, "MetabolicW");
            if (input.WallViewFraction > 0.0)
                ThermalLimits.Require(input.WallK, 1.0, 1200.0, "WallK");
            if (input.HasGroundReference)
                ThermalLimits.Require(input.GroundK, 1.0, 1200.0, "GroundK");
            if (input.ShelterStatus != ShelterStatus.Maintained && input.ContactWPerK > 0.0)
                ThermalLimits.Require(input.ContactK, 1.0, 1200.0, "ContactK");

            if (input.ShelterStatus != ShelterStatus.Exterior && input.ShelterStatus != ShelterStatus.Maintained
                && input.ShelterStatus != ShelterStatus.Indeterminate)
                throw new ArgumentException("État d'abri invalide.", "ShelterStatus");
        }
    }
}
