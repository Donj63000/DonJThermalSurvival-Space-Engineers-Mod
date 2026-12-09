using DonJThermal.Integration;
using Xunit;

public sealed class EnvironmentGeometryTests
{
    [Fact]
    public void DistantDiskIsHiddenOnlyByAnAlignedForegroundBody()
    {
        Assert.True(EnvironmentGeometry.IsDiskFullyOccluded(20, 50, 20, 100, 1));
        Assert.False(EnvironmentGeometry.IsDiskFullyOccluded(20, 50, 20, 100, 0.95));
        Assert.False(EnvironmentGeometry.IsDiskFullyOccluded(20, 100, 20, 50, 1));
        Assert.False(EnvironmentGeometry.IsDiskFullyOccluded(10, 50, 80, 100, 1));
    }

    [Fact]
    public void AtmosphereFalloffDoesNotBoundOrbitalView()
    {
        Assert.Equal(0.0, EnvironmentGeometry.Influence(15000.0, 15000.0));
        Assert.Equal(0.2, EnvironmentGeometry.SurfaceView(60000.0, 75000.0), 12);
        Assert.True(EnvironmentGeometry.SurfaceView(60000.0, 1e15) > 0.0);
    }

    [Fact]
    public void PlanetBehindTheObserverDoesNotBlockSun()
    {
        double entry;
        double exit;
        Assert.False(EnvironmentGeometry.IntersectSolarRay(100.0, -10.0, 5.0, out entry, out exit));
    }

    [Fact]
    public void NegativeSunDotInOrbitCanMissPlanet()
    {
        double entry;
        double exit;
        Assert.False(EnvironmentGeometry.IntersectSolarRay(100.0, 6.0, 5.0, out entry, out exit));
    }

    [Fact]
    public void PlanetBlocksSunWhenSolarRayCrossesIt()
    {
        double entry;
        double exit;
        Assert.True(EnvironmentGeometry.IntersectSolarRay(100.0, 10.0, 5.0, out entry, out exit));
        Assert.Equal(5.0, entry);
        Assert.Equal(15.0, exit);
    }

    [Fact]
    public void ObserverBelowSurfaceCanCastTowardExit()
    {
        double entry;
        double exit;
        Assert.True(EnvironmentGeometry.IntersectSolarRay(9.0, -3.0, 5.0, out entry, out exit));
        Assert.True(entry < 0.0);
        Assert.Equal(2.0, exit);
    }

    [Fact]
    public void RelativeInfluenceAndVisibleSurfaceFadeWithAltitude()
    {
        Assert.Equal(1.0, EnvironmentGeometry.Influence(0, 15000));
        Assert.Equal(0.5, EnvironmentGeometry.Influence(7500, 15000));
        Assert.Equal(0.0, EnvironmentGeometry.Influence(15000, 15000));
        Assert.Equal(0.5, EnvironmentGeometry.SurfaceView(60000, 60000));
        Assert.InRange(EnvironmentGeometry.SurfaceView(60000, 120000), 0.066, 0.068);
    }
}
