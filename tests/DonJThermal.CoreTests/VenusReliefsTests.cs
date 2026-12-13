using System;
using System.Linq;
using DonJThermal.Configuration;
using DonJThermal.Core;
using Xunit;

public sealed class VenusReliefsTests
{
    [Fact]
    public void NewPlanetSharesThePhysicalProfileAndHonorsCustomOverrides()
    {
        var config = ThermalConfiguration.CreateDefault();
        var physical = config.GetProfile(VenusAtmosphere.SubtypeId);
        Assert.True(physical.UseVenusAtmosphere);
        Assert.Same(physical, config.GetProfile(VenusReliefs.SubtypeId));
        Assert.Same(config.GenericProfile, config.GetProfile(VenusReliefs.SubtypeId + "Other"));
        var custom = ThermalConfiguration.CreateDefault().GetProfile("Mars");
        custom.SubtypeId = VenusReliefs.SubtypeId;
        config.Profiles = config.Profiles.Concat(new[] { custom }).ToArray();
        config.Validate();
        Assert.Same(custom, config.GetProfile(VenusReliefs.SubtypeId));
        Assert.Same(physical, config.GetProfile(VenusRelief.SubtypeId));
    }

    [Fact]
    public void PhysicalElevationsAreNotCorrectedTwice()
    {
        foreach (var site in VenusReliefs.Sites)
        {
            foreach (double altitude in new[] { -2993.0, 0.0, 11579.0 })
            {
                double scaled = VenusAtmosphere.ScaleAltitudeMeters(
                    altitude * 60000.0 / VenusAtmosphere.MapReferenceRadiusMeters, 60000.0);
                double actual = VenusReliefs.GroundElevation(VenusReliefs.SubtypeId, scaled, site.X, site.Y, site.Z);
                Assert.Equal(altitude, actual, 8);
            }
        }
        Assert.Equal(12000.0, VenusReliefs.GroundElevation(VenusRelief.SubtypeId, 28050.0, 0, 0, 1), 8);
    }

    [Fact]
    public void LandmarksAreDistinctUnitDirectionsAndOnlyMaatIntersectsTheVent()
    {
        var sites = VenusReliefs.Sites;
        Assert.Equal(13, sites.Length);
        Assert.Equal(sites.Length, sites.Select(site => site.Name).Distinct().Count());
        foreach (var site in sites)
        {
            Assert.Equal(1.0, site.X * site.X + site.Y * site.Y + site.Z * site.Z, 10);
            Assert.Equal(site.Name == "Maat Mons" ? 1.0 : 0.0,
                VenusReliefs.HeatFraction(VenusReliefs.SubtypeId, site.X, site.Y, site.Z), 9);
        }
    }

    [Theory]
    [InlineData("Maat Mons", 0.9, 194.6)]
    [InlineData("Devana Chasma", 20.15, 281.58)]
    [InlineData("Cléopâtre", 65.815, 7.077)]
    public void PublicLandmarksUseTheMappedTerrain(string name, double latitude, double longitude)
    {
        var site = VenusReliefs.Sites.Single(s => s.Name == name);
        Assert.Equal(latitude, Math.Asin(site.Y) * 180.0 / Math.PI, 9);
        Assert.Equal(longitude, (Math.Atan2(site.X, site.Z) * 180.0 / Math.PI + 360) % 360, 9);
    }

    [Fact]
    public void OnlyThePublicVentMovesAndItsHeatProfileIsPreserved()
    {
        var summit = VenusReliefs.Sites.Single(s => s.Name == "Maat Mons");
        var old = VenusRelief.Maat;
        Assert.Equal(0.5, Math.Asin(old.Y) * 180.0 / Math.PI, 9);
        Assert.Equal(1.0, VenusReliefs.HeatFraction(VenusRelief.SubtypeId, old.X, old.Y, old.Z));
        Assert.Equal(0.0, VenusReliefs.HeatFraction(VenusReliefs.SubtypeId, old.X, old.Y, old.Z));
        Assert.Equal(0.0, VenusReliefs.HeatFraction(VenusRelief.SubtypeId, summit.X, summit.Y, summit.Z));
        foreach (double fraction in new[] { 0.0, 0.5, 0.99, 1.01 })
        {
            double angle = fraction * VenusRelief.VentRadius * 180.0 / Math.PI;
            var before = new VenusReliefs.Site("", "", 0.5 + angle, 194.6);
            var after = new VenusReliefs.Site("", "", 0.9 + angle, 194.6);
            Assert.Equal(VenusRelief.HeatFraction(before.X, before.Y, before.Z),
                VenusReliefs.HeatFraction(VenusReliefs.SubtypeId, after.X, after.Y, after.Z), 9);
        }
    }
}
