using System;
using System.IO;
using System.Xml.Linq;
using System.Xml.Serialization;
using DonJThermal.Configuration;
using Xunit;

public sealed class ThermalConfigurationMigrationTests
{
    [Fact]
    public void MigrationPreservesAnEntireCustomizedSurfaceBand()
    {
        // Le constructeur brut conserve les valeurs historiques v1.
        var configuration = new ThermalConfiguration();
        ClimateProfile europa = configuration.GetProfile("Europa");

        europa.SurfaceDayC = -72.0;
        double originalNight = europa.SurfaceNightC;
        double originalLapse = europa.SurfaceLapseKPerKm;

        ThermalConfigurationMigration.Upgrade(configuration);

        europa = configuration.GetProfile("Europa");
        Assert.Equal(originalNight, europa.SurfaceNightC);
        Assert.Equal(-72.0, europa.SurfaceDayC);
        Assert.Equal(originalLapse, europa.SurfaceLapseKPerKm);
        Assert.Equal(ThermalConfiguration.CurrentConfigurationVersion, configuration.ConfigurationVersion);
        configuration.Validate();
    }

    [Fact]
    public void UnversionedStandardXmlUpgradesToTheSameProfilesAsANewWorld()
    {
        var document = XDocument.Parse(Serialize(new ThermalConfiguration()));
        document.Root.Element("ConfigurationVersion").Remove();
        ThermalConfiguration configuration = Deserialize(document.ToString());
        Assert.Equal(0, configuration.ConfigurationVersion);
        Assert.Equal(-80.0, configuration.GetProfile("Europa").SurfaceDayC);

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.Equal(Serialize(ThermalConfiguration.CreateDefault()), Serialize(configuration));
        Assert.Equal(-140.0, configuration.GetProfile("Europa").SurfaceDayC);
        Assert.Equal(15.0, configuration.GetProfile("Titan").SolarFluxWm2);
        Assert.Equal(-240.0, configuration.GetProfile("Triton").SurfaceNightC);
    }

    [Fact]
    public void FutureVersionIsRejectedWithoutChangingTheConfiguration()
    {
        var configuration = new ThermalConfiguration { ConfigurationVersion = ThermalConfiguration.CurrentConfigurationVersion + 1 };
        string before = Serialize(configuration);

        Assert.Throws<InvalidOperationException>(() => ThermalConfigurationMigration.Upgrade(configuration));

        Assert.Equal(before, Serialize(configuration));
    }

    [Fact]
    public void MigrationAddsMissingStandardProfilesAndKeepsCustomSubtype()
    {
        var configuration = new ThermalConfiguration();
        var custom = new ClimateProfile
        {
            SubtypeId = "EuropaRevisited",
            AirDayC = 5.0,
            SurfaceDayC = 10.0,
            SolarFluxWm2 = 80.0
        };
        configuration.Profiles = new[] { configuration.GetProfile("Mars"), custom };

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.Equal(10, configuration.Profiles.Length);
        Assert.Equal(-220.0, configuration.GetProfile("Europa").SurfaceNightC);
        Assert.Same(custom, configuration.GetProfile("EuropaRevisited"));
        Assert.Equal(10.0, custom.SurfaceDayC);
        Assert.Equal(80.0, custom.SolarFluxWm2);
        Assert.Same(configuration.GenericProfile, configuration.GetProfile("EuropaRevisited2"));
        Assert.Same(configuration.GenericProfile, configuration.GetProfile("europa"));
    }

    [Fact]
    public void LegacyNoAirPreferenceBecomesAnExplicitExchangeOverride()
    {
        var configuration = new ThermalConfiguration();
        ClimateProfile europa = configuration.GetProfile("Europa");
        europa.HasAir = false;
        europa.SkyCoolingK = 200.0;

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.True(europa.DisableAtmosphericExchange);
        Assert.True(europa.HasAir);
        Assert.Equal(200.0, europa.SkyCoolingK);
        Assert.Contains("échanges atmosphériques désactivés", ThermalConfigurationMigration.DescribeOverrides(europa));
        Assert.False(configuration.GetProfile("Moon").HasAir);
        Assert.False(configuration.GetProfile("Moon").DisableAtmosphericExchange);
    }

    [Fact]
    public void ProfileWithoutHistoricalCounterpartKeepsLegacyExchangeIntent()
    {
        var custom = new ClimateProfile { SubtypeId = "CustomMoon", HasAir = false };
        var configuration = new ThermalConfiguration { Profiles = new[] { custom } };

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.False(custom.HasAir);
        Assert.True(custom.DisableAtmosphericExchange);
        Assert.Equal(0.0, custom.SurfaceDayC);
    }

    [Fact]
    public void ObservedEuropaAliasUsesTheCryogenicProfileUnlessAnExactProfileIsConfigured()
    {
        var configuration = new ThermalConfiguration();
        ThermalConfigurationMigration.Upgrade(configuration);

        Assert.Same(configuration.GetProfile("Europa"), configuration.GetProfile("RSS_Europa"));
        Assert.Same(configuration.GenericProfile, configuration.GetProfile("RSS_Europa_Custom"));
        Assert.Same(configuration.GenericProfile, configuration.GetProfile("Europa Workshop"));

        var custom = new ClimateProfile { SubtypeId = "RSS_Europa", SurfaceNightC = -170.0 };
        configuration.Profiles = new[] { configuration.GetProfile("Europa"), custom };
        configuration.Validate();
        Assert.Same(custom, configuration.GetProfile("RSS_Europa"));
    }

    [Fact]
    public void ChangesToTheSharedWeatherScalePreserveBothClimateBands()
    {
        var configuration = new ThermalConfiguration();
        ClimateProfile europa = configuration.GetProfile("Europa");
        europa.WeatherAdjustmentScaleK = 24.0;
        europa.SolarFluxWm2 = 60.0;
        europa.AtmosphericSolarTransmission = 0.3;

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.Equal(-120.0, europa.AirNightC);
        Assert.Equal(-80.0, europa.SurfaceDayC);
        Assert.Equal(24.0, europa.WeatherAdjustmentScaleK);
        Assert.Equal(60.0, europa.SolarFluxWm2);
        Assert.Equal(0.3, europa.AtmosphericSolarTransmission);
    }

    [Fact]
    public void SecondUpgradeOfRoundTrippedConfigurationDoesNotChangeAnySetting()
    {
        var configuration = new ThermalConfiguration();
        configuration.GetProfile("Titan").SurfaceDayC = 19.0;
        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        string first = Serialize(configuration);

        ThermalConfiguration reloaded = Deserialize(first);
        Assert.False(ThermalConfigurationMigration.Upgrade(reloaded));

        Assert.Equal(first, Serialize(reloaded));
    }

    private static string Serialize(ThermalConfiguration configuration)
    {
        using (var writer = new StringWriter())
        {
            new XmlSerializer(typeof(ThermalConfiguration)).Serialize(writer, configuration);
            return writer.ToString();
        }
    }

    private static ThermalConfiguration Deserialize(string xml)
    {
        using (var reader = new StringReader(xml))
            return (ThermalConfiguration)new XmlSerializer(typeof(ThermalConfiguration)).Deserialize(reader);
    }
}
