using System;
using DonJThermal.Core;
using Xunit;

public sealed class VenusCloudPassageTests
{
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
