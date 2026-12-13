using System;
using DonJThermal.Core;
using Xunit;

public sealed class VenusConvectionTests
{
    [Theory]
    [InlineData(0, 0, 25)]
    [InlineData(1, 0, 20)]
    [InlineData(0, -1, 20)]
    [InlineData(-1, 1, 16)]
    [InlineData(4, -4, 1)]
    [InlineData(0, 5, 0)]
    [InlineData(-100, 2, 0)]
    public void MovingGridReusesEachOverlappingSurfacePointExactlyOnce(int x, int y, int expected)
    {
        var seen = new System.Collections.Generic.HashSet<int>();
        for (int i = x - 2; i <= x + 2; i++)
        for (int j = y - 2; j <= y + 2; j++)
        {
            int index = VenusConvection.PreviousIndex(i, j);
            if (index == -1)
                continue;
            Assert.InRange(index, 0, 24);
            Assert.Equal(i, index / 5 - 2);
            Assert.Equal(j, index % 5 - 2);
            Assert.True(seen.Add(index));
        }
        Assert.Equal(expected, seen.Count);
    }

    [Theory]
    [InlineData(-2.0, 0.0)]
    [InlineData(-1.0, 0.0)]
    [InlineData(-0.5, 0.5)]
    [InlineData(0.0, 1.0)]
    [InlineData(2.0, 1.0)]
    [InlineData(15.5, 0.5)]
    [InlineData(24.0, 0.0)]
    [InlineData(400.0, 0.0)]
    [InlineData(double.NaN, 0.0)]
    public void FadesAboveGroundAndBelowRock(double clearance, double expected)
    {
        Assert.Equal(expected, VenusConvection.GroundFade(clearance), 8);
    }

    [Theory]
    [InlineData(1.5, 1, 0)]
    [InlineData(4, 1, 0.5)]
    [InlineData(17, 1, 1)]
    [InlineData(17, 0.81, 0.5)]
    [InlineData(17, 0.5, 0)]
    [InlineData(17, 0, 0)]
    [InlineData(28, 1, 0.5)]
    [InlineData(34, 1, 0)]
    [InlineData(double.NaN, 1, 0)]
    [InlineData(12, double.NaN, 0)]
    public void RipplesFadeAtBothDistancesAndSteepAngles(double distance, double grazing, double expected)
    {
        Assert.Equal(expected, VenusConvection.Visibility(distance, grazing), 8);
    }

    [Fact]
    public void HotGroundAmplifiesRipplesIndependentlyOfVolcanoLocations()
    {
        double maximum = 0;
        double minimum = 1;
        for (int i = -500; i < 500; i++)
        {
            double seed = i * 0.0222;
            double day = VenusConvection.Amplitude(seed, 0, 1);
            double night = VenusConvection.Amplitude(seed, 0, -1);
            maximum = Math.Max(day, maximum);
            minimum = Math.Min(day, minimum);
            Assert.InRange(day, 0.01, 0.25);
            Assert.True(night > 0 && night < day);
            Assert.True(VenusConvection.Amplitude(seed, 0.2, 1) > day);
            Assert.Equal(1.0, VenusConvection.Amplitude(seed, 1, -1), 8);
        }
        Assert.True(maximum - minimum > 0.20);
    }

    [Fact]
    public void NegativePhasesAndLongSessionsRemainPeriodic()
    {
        Assert.Equal(0.75, VenusConvection.Age(0.0, 0.5, -2.25));
        Assert.Equal(0.75, VenusConvection.Age(600000.0, 0.5, -2.25));
        Assert.Equal(0.0, VenusConvection.Age(0.5, 0.5, -2.25));
    }
}
