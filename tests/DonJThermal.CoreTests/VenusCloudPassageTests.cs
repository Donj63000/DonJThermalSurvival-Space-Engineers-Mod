using System;
using DonJThermal.Core;
using Xunit;

public sealed class VenusCloudPassageTests
{
    [Fact]
    public void AtmosphereHaloIsBoundedAcrossSlopesAndReturnsToNativeAtTheCloudTop()
    {
        for (int height = -3000; height <= 70000; height += 100)
        {
            var sample = VenusCloudPassage.SampleReliefs(height, 0, 0, 1, 150, 1);
            double attenuation = sample.Atmosphere * (1 - Math.Exp(-1000.0 * sample.Density));
            Assert.InRange(attenuation, 0.96499, 0.98001);
            if (height <= 42000)
                Assert.InRange(attenuation, 0.97999, 0.98001);
        }
        Assert.Equal(1.014f, VenusCloudPassage.SampleReliefs(76999.99, 0, 0, 1, 0, 1).Atmosphere);
        Assert.Equal(0f, VenusCloudPassage.SampleReliefs(77000, 0, 0, 1, 0, 1).Atmosphere);
        Assert.Equal(0f, VenusCloudPassage.Sample(57000, 0).Atmosphere);
    }

    [Theory]
    [InlineData(-3000, 231, 187, 16)]
    [InlineData(0, 240, 201, 23)]
    [InlineData(12000, 242, 207, 46)]
    [InlineData(42000, 244, 214, 121)]
    [InlineData(70000, 243, 232, 205)]
    public void ReliefsUsesGoldenHazeAndCreamCloudsInDaylight(double altitude, int red, int green, int blue)
    {
        var day = VenusCloudPassage.SampleReliefs(altitude, 1, 0, 0, 100, 1);
        var night = VenusCloudPassage.SampleReliefs(altitude, 1, 0, 0, 100, -1);
        Assert.Equal(red, (int)Math.Round(day.Red * 255));
        Assert.Equal(green, (int)Math.Round(day.Green * 255));
        Assert.Equal(blue, (int)Math.Round(day.Blue * 255));
        Assert.True(night.Red < day.Red && night.Green < day.Green && night.Blue < day.Blue);
        Assert.Equal(day.Density, night.Density);
    }

    [Fact]
    public void ReliefsSlowHazeKeepsTheForegroundVisibleAndVeilsTheHorizon()
    {
        var initial = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, 0, 1);
        Assert.NotEqual(initial.Density, VenusCloudPassage.SampleReliefs(0, 0, 1, 0, 0, 1).Density);
        Assert.NotEqual(initial.Density, VenusCloudPassage.SampleReliefs(0, 1, 0, 0, 120, 1).Density);
        for (int time = 0; time <= 1000; time += 5)
        {
            double density = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, time, 1).Density;
            double next = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, time + 1, 1).Density;
            Assert.True(Math.Abs(next - density) < 0.000004);
            Assert.True(0.97 * (1.0 - Math.Exp(-20.0 * density)) < 0.068);
            Assert.InRange(0.97 * (1.0 - Math.Exp(-1000.0 * density)), 0.93, 0.945);
            Assert.True(VenusCloudPassage.SampleReliefs(10000, 1, 0, 0, time, 1).Density < density);
        }
    }

    [Fact]
    public void VeneraKeepsNearRocksVisibleAndSeparatesRidgesWithoutChangingOtherWorlds()
    {
        var plain = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, 0, 1);
        Assert.Equal(0.97f, plain.Multiplier);
        Assert.Equal(0f, VenusCloudPassage.Sample(50000, 0).Multiplier);
        Assert.Equal(0f, VenusCloudPassage.SampleReliefs(77000, 1, 0, 0, 0, 1).Multiplier);
        Assert.InRange(plain.Density, 0.00322f, 0.00358f);
        var basin = VenusCloudPassage.SampleReliefs(-3000, 1, 0, 0, 0, 1);
        var high = VenusCloudPassage.SampleReliefs(12000, 1, 0, 0, 0, 1);
        Assert.Equal(0.0006f, basin.Density - plain.Density, 6);
        Assert.Equal(0.0008f, plain.Density - high.Density, 6);
        Func<double, double> veil = d => plain.Multiplier * (1 - Math.Exp(-Math.Min(d, 1000) * plain.Density));
        Assert.InRange(veil(20), 0.060, 0.068);
        Assert.InRange(veil(200), 0.459, 0.50);
        Assert.InRange(veil(500), 0.775, 0.81);
        Assert.Equal(veil(1000), veil(2000));
    }

    [Fact]
    public void TwilightWarmsTheLowlandsWithoutTintingCloudsOrCreatingBands()
    {
        var noon = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, 0, 1);
        var dusk = VenusCloudPassage.SampleReliefs(0, 1, 0, 0, 0, 0);
        Assert.True(dusk.Blue / dusk.Red < noon.Blue / noon.Red);
        Assert.Equal(noon.Density, dusk.Density);
        foreach (double altitude in new[] { -3000, 0, 12000, 42000, 53500, 70000, 76999 })
        {
            var before = VenusCloudPassage.SampleReliefs(altitude - 0.1, 0, 0, 1, 12, 0);
            var after = VenusCloudPassage.SampleReliefs(altitude + 0.1, 0, 0, 1, 12, 0);
            Assert.InRange(Math.Abs(after.Density - before.Density), 0f, 0.000001f);
            Assert.InRange(Math.Abs(after.Blue - before.Blue), 0f, 0.0001f);
            if (altitude >= 42000 && altitude <= 70000)
            {
                var day = VenusCloudPassage.SampleReliefs(altitude - 0.1, 0, 0, 1, 12, 1);
                Assert.Equal(day.Blue / day.Red, before.Blue / before.Red, 5);
            }
        }
    }

    [Fact]
    public void ReliefsCrossesAllThreeCloudsAndReturnsToNativeHazeWithoutAStep()
    {
        foreach (double radius in new[] { 9500.0, 30000.0, 60000.0 })
        {
            foreach (double height in new[] { 48000.0, 57000.0, 70000.0 })
            {
                double scaled = VenusAtmosphere.ScaleAltitudeMeters(
                    radius * height / VenusAtmosphere.MapReferenceRadiusMeters, radius);
                var sample = VenusCloudPassage.SampleReliefs(scaled, 0, 0, 1, 0, 1);
                Assert.InRange(sample.Density, 0.009f, 0.025f);
            }
        }
        var last = VenusCloudPassage.SampleReliefs(76999.99, 0, 0, 1, 100, 1);
        Assert.Equal(0.0034f, last.Density);
        Assert.Equal(240f / 255, last.Red);
        Assert.Equal(201f / 255, last.Green);
        Assert.Equal(23f / 255, last.Blue);
        var night = VenusCloudPassage.SampleReliefs(76999.99, 0, 0, 1, 100, -1);
        Assert.Equal(last.Red * 0.5f, night.Red);
    }

    [Theory]
    [InlineData(77000, 1, 0, 1)]
    [InlineData(-11000, 1, 0, 1)]
    [InlineData(double.NaN, 1, 0, 1)]
    [InlineData(0, 0, 0, 1)]
    [InlineData(0, double.PositiveInfinity, 0, 1)]
    [InlineData(0, 1, double.NaN, 1)]
    [InlineData(0, 1, 0, double.NaN)]
    public void ReliefsReleasesFogOutsideTheAtmosphereOrWithInvalidInputs(
        double height, double x, double time, double sunDot)
    {
        Assert.Equal(0f, VenusCloudPassage.SampleReliefs(height, x, 0, 0, time, sunDot).Density);
    }

    [Theory]
    [InlineData(-3500.0)]
    [InlineData(0.0)]
    [InlineData(30000.0)]
    [InlineData(42000.0)]
    [InlineData(77000.0)]
    [InlineData(130000.0)]
    [InlineData(double.NaN)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(double.PositiveInfinity)]
    public void OutsideCloudsReleasesVisualOverrides(double altitude)
    {
        Assert.Equal(0f, VenusCloudPassage.Sample(altitude, 0).Density);
    }

    [Theory]
    [InlineData(9500.0)]
    [InlineData(30000.0)]
    [InlineData(60000.0)]
    public void CrossingTracksTheThreeLayersAtAnyPlanetSize(double radius)
    {
        double gameAltitude = radius * 57000.0 / VenusAtmosphere.MapReferenceRadiusMeters;
        double altitude = VenusAtmosphere.ScaleAltitudeMeters(gameAltitude, radius);
        VenusCloudPassage middle = VenusCloudPassage.Sample(altitude, 0);
        VenusCloudPassage lower = VenusCloudPassage.Sample(48000, 0);
        VenusCloudPassage upper = VenusCloudPassage.Sample(70000, 0);

        Assert.InRange(middle.Density, 0.02f, 0.025f);
        Assert.InRange(lower.Density, 0.005f, middle.Density);
        Assert.InRange(upper.Density, 0.005f, middle.Density);
        Assert.True(upper.Blue > lower.Blue);
        Assert.True(upper.Green > lower.Green);
    }

    [Fact]
    public void CloudEdgesJoinTheNativeHazeAndTurbulenceRemainsBounded()
    {
        foreach (double edge in new[] { 42000.1, 76999.9 })
        {
            VenusCloudPassage haze = VenusCloudPassage.Sample(edge, 0);
            Assert.Equal(0.0015f, haze.Density);
            Assert.Equal(0.78f, haze.Red);
            Assert.Equal(0.60f, haze.Green);
            Assert.Equal(0.21f, haze.Blue);
        }
        for (int altitude = 42001; altitude < 77000; altitude += 100)
        {
            VenusCloudPassage low = VenusCloudPassage.Sample(altitude, -Math.PI / 2.0);
            VenusCloudPassage high = VenusCloudPassage.Sample(altitude, Math.PI / 2.0);
            Assert.InRange(low.Density, 0.0015f, high.Density);
            Assert.True(high.Density < 0.025f);
            Assert.True(high.Red <= 1 && high.Red > high.Green && high.Green > high.Blue);
        }
        Assert.Equal(0f, VenusCloudPassage.Sample(56000, double.NaN).Density);
    }
}
