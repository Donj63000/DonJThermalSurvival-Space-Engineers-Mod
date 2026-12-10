using System;
using DonJThermal.Configuration;
using DonJThermal.Core;
using Xunit;

public sealed class VenusReliefTests
{
    [Fact]
    public void ReliefUsesOriginalProfileUnlessTheWorldProvidesAnExplicitOverride()
    {
        var config = ThermalConfiguration.CreateDefault();
        var original = config.GetProfile(VenusAtmosphere.SubtypeId);
        Assert.Same(original, config.GetProfile(VenusRelief.SubtypeId));
        Assert.Same(config.GenericProfile, config.GetProfile(VenusRelief.SubtypeId + "Other"));
        Assert.True(original.UseVenusAtmosphere);
        var custom = ThermalConfiguration.CreateDefault().GetProfile("Mars");
        custom.SubtypeId = VenusRelief.SubtypeId;
        Array.Resize(ref config.Profiles, config.Profiles.Length + 1);
        config.Profiles[config.Profiles.Length - 1] = custom;
        config.Validate();
        Assert.Same(custom, config.GetProfile(VenusRelief.SubtypeId));
        Assert.Same(original, config.GetProfile(VenusAtmosphere.SubtypeId));
    }

    [Theory]
    [InlineData(20782.8183413443, 0.039193090083481, 0.901441071920064, 0.431123990918291, 9459.83062485695)]
    [InlineData(27103.6850537881, 0.00574217774263146, 0.904172141474357, 0.427129682855742, 11525.9784847791)]
    [InlineData(459.90691996643, -0.0229483351505333, -0.999473235173227, 0.0229483351505333, 460.059510185397)]
    [InlineData(19167.3762111849, -0.251969072123991, 0.00898201195188715, -0.967693603448049, 9271.45799954223)]
    [InlineData(21161.4557106889, -0.251075897728227, 0.011820899139747, -0.967895221562486, 9658.50308995193)]
    [InlineData(18640.2990768292, -0.24842423640304, 0.00804421336924127, -0.968617927460997, 8374.91416800183)]
    [InlineData(1545.9525444419, -0.52471199077799, -0.405509127367799, 0.748491599388533, 1398.48935683223)]
    [InlineData(11474.0215152209, 0.998499639780721, -0.0492664697693468, -0.0239015546405741, 5304.18860151064)]
    [InlineData(7612.26825360495, 0.999443690428041, -0.0102532083531944, -0.0317361210932206, 3197.07026779583)]
    [InlineData(-840.100709544517, -0.951071517153601, 0.000464617253128259, 0.30897047333031, 1483.86358434424)]
    [InlineData(5854.76462958725, -0.948294833755258, -0.00602239024856791, 0.31733364002069, 3097.04737926299)]
    public void ShippedReliefRecoversMagellanClimateAndJoinsFreeAtmosphere(
        double visual, double x, double y, double z, double magellan)
    {
        double physical = VenusRelief.SurfaceElevation(visual, x, y, z);
        Assert.InRange(Math.Abs(physical - magellan), 0, 19000.0 / 65535.0);
        Assert.Equal(physical, VenusRelief.AtmosphereElevation(visual, visual, x, y, z), 8);
        double expected = VenusAtmosphere.Evaluate(magellan).TemperatureK;
        Assert.InRange(Math.Abs(VenusAtmosphere.Evaluate(physical).TemperatureK - expected), 0, 0.003);
        double previous = physical;
        for (double air = visual + 25; air <= 77000.0; air += 25)
        {
            double h = VenusRelief.AtmosphereElevation(air, visual, x, y, z);
            Assert.True(h > previous);
            if (air >= 42000.0)
                Assert.Equal(air, h);
            previous = h;
        }
    }

    [Theory]
    [InlineData(-4250.0, -3000.0)]
    [InlineData(-500.0, -500.0)]
    [InlineData(0.0, 0.0)]
    [InlineData(1300.0, 1300.0)]
    [InlineData(28050.0, 12000.0)]
    public void PlainAndHighlandScalingAreReversible(double visual, double physical)
    {
        Assert.Equal(physical, VenusRelief.SurfaceElevation(visual, 0, 0, 1), 9);
    }

    [Fact]
    public void VentIsLocalAndDoesNotChangePressureOrShelterConditions()
    {
        var config = ThermalConfiguration.CreateDefault();
        double x = VenusRelief.VentX, y = VenusRelief.VentY, z = VenusRelief.VentZ;
        Assert.Equal(1.0, VenusRelief.HeatFraction(x, y, z), 9);
        Assert.Equal(0.0, VenusRelief.HeatFraction(-x, -y, -z));
        Assert.Equal(0.0, VenusRelief.HeatFraction(0, 0, 1));
        double angle = VenusRelief.VentRadius * 0.5;
        double heat = VenusRelief.HeatFraction(x * Math.Cos(angle) + z * Math.Sin(angle), y,
            z * Math.Cos(angle) - x * Math.Sin(angle));
        Assert.InRange(heat, 0.83, 0.86);
        var state = VenusAtmosphere.Evaluate(9200.0);
        var input = new ClimateInputs
        {
            AtmosphericDensity = state.DensityKgM3 / VenusAtmosphere.StandardAirDensityKgM3,
            AltitudeMeters = 9200.0,
            AtmosphereSubtypeId = VenusRelief.SubtypeId,
            GroundSubtypeId = VenusRelief.SubtypeId,
            HasGroundReference = true,
            GroundK = state.TemperatureK + VenusRelief.VentTemperatureRiseK,
            ContactK = state.TemperatureK + VenusRelief.VentTemperatureRiseK,
            ContactWPerK = 3.0,
            WindFactor = 1.0
        };
        ClimateResult outside = ClimateModel.Evaluate(config, input);
        Assert.True(outside.IsVenusAtmosphere);
        Assert.False(outside.IsGenericProfile);
        Assert.Equal(state.PressurePa, outside.PressurePa);
        Assert.Equal(state.TemperatureK, outside.Sample.AirK);
        Assert.Equal(input.GroundK, outside.DisplaySurfaceK);
        input.ShelterStatus = ShelterStatus.Maintained;
        ClimateResult inside = ClimateModel.Evaluate(config, input);
        Assert.Equal(0.0, inside.Sample.ContactWPerK);
        Assert.Equal(293.15, inside.Sample.AirK, 8);
    }

    [Fact]
    public void InvalidSamplingCannotCorruptClimate()
    {
        Assert.Throws<ArgumentException>(() => VenusRelief.SurfaceElevation(1, 0, 0, 0));
        Assert.Throws<ArgumentException>(() => VenusRelief.SurfaceElevation(double.NaN, 0, 1, 0));
        Assert.Throws<ArgumentException>(() => VenusRelief.AtmosphereElevation(double.PositiveInfinity, 0, 0, 1, 0));
    }
}
