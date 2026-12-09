using DonJThermal.Core;
using DonJThermal.Networking;
using DonJThermal.Presentation;
using Xunit;

public sealed class ThermalHudFormatterTests
{
    [Fact]
    public void MoonShowsVacuumAndSurfaceTemperature()
    {
        ThermalHudData data = CreateData();
        data.HasAir = false;
        data.SurfaceK = 100.15;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.True(view.HasMeasurements);
        Assert.Equal("Air : absent · Vide", view.Medium);
        Assert.Equal("Surface : −173 °C", view.Surface);
        Assert.Equal("Ombre", view.Environment);
        Assert.Null(view.ProfileNote);
        Assert.Null(view.ShelterNote);
        Assert.Equal("36,8 °C", view.Core);
        Assert.Equal("Combinaison : −24 °C", view.Suit);
        Assert.Equal("Stable", view.Trend);
        Assert.Equal(ThermalHudSeverity.Normal, view.Severity);
    }

    [Fact]
    public void DeepSpaceOmitsGroundAndShowsEmptyBatteryAndTrend()
    {
        ThermalHudData data = CreateData();
        data.HasAir = false;
        data.HasSurface = false;
        data.InSun = true;
        data.CoreTrendKPerMinute = -0.5;
        data.Regulation = ThermalRegulation.BatteryEmpty;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Air : absent · Vide", view.Medium);
        Assert.Null(view.Surface);
        Assert.Equal("Soleil", view.Environment);
        Assert.Equal("Batterie vide", view.Regulation);
        Assert.Equal("En baisse", view.Trend);
        Assert.Null(view.Warning);
        Assert.Equal(ThermalHudSeverity.Warning, view.Severity);
    }

    [Fact]
    public void VacuumDisplaysExposureWithoutInventingAirTemperature()
    {
        var data = new ThermalHudData
        {
            HasAir = false,
            HasSurface = false,
            AirK = 3.0,
            ExposureK = 208.0937849064153,
            CoreK = 310.15,
            ShellK = 293.15,
            InSun = true,
            Regulation = ThermalRegulation.Standby
        };

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Air : absent · Vide", view.Medium);
        Assert.Equal("Équilibre passif : −65 °C", view.Exposure);
        Assert.Null(view.Surface);
        Assert.Equal("37,0 °C", view.Core);
    }

    [Fact]
    public void DisplaysVacuumContactAndKeepsMeasurementsAndContextDistinct()
    {
        ThermalHudData data = CreateData();
        data.HasAir = false;
        data.SurfaceK = 285.15;
        data.ExposureK = 233.15;
        data.CoreK = 310.15;
        data.GenericProfile = true;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Air : absent · Vide", view.Medium);
        Assert.Equal("Surface : +12 °C", view.Surface);
        Assert.Equal("Équilibre passif : −40 °C", view.Exposure);
        Assert.Equal("Ombre", view.Environment);
        Assert.Equal("Profil générique", view.ProfileNote);
        Assert.Null(view.ShelterNote);
        Assert.Equal("Combinaison : −24 °C", view.Suit);
        Assert.Equal("37,0 °C", view.Core);
        Assert.Equal("Régulation en veille", view.Regulation);
        Assert.Null(view.Warning);
    }

    [Theory]
    [InlineData(34.0, 0.6, (byte)ThermalRegulation.Heating, "Chauffage actif", "Danger de froid")]
    [InlineData(40.0, -0.6, (byte)ThermalRegulation.Cooling, "Refroidissement actif", "Danger de surchauffe")]
    public void MaintainedShelterShowsRecoveryWithoutHidingInjuryWarning(
        double coreC, double trend, byte regulation, string regulationText, string warning)
    {
        ThermalHudData data = CreateData();
        data.Shelter = ShelterStatus.Maintained;
        data.AirK = 293.15;
        data.CoreK = coreC + 273.15;
        data.CoreTrendKPerMinute = trend;
        data.Regulation = (ThermalRegulation)regulation;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Intérieur : +20 °C", view.Medium);
        Assert.Equal("Récupération", view.Trend);
        Assert.Equal(regulationText, view.Regulation);
        Assert.Equal(warning, view.Warning);
        Assert.Equal(ThermalHudSeverity.Danger, view.Severity);
    }

    [Theory]
    [InlineData(34.9, "Danger de froid", (int)ThermalHudSeverity.Danger)]
    [InlineData(35.0, "Alerte de refroidissement", (int)ThermalHudSeverity.Warning)]
    [InlineData(36.0, null, (int)ThermalHudSeverity.Normal)]
    [InlineData(38.0, null, (int)ThermalHudSeverity.Normal)]
    [InlineData(39.0, "Alerte de surchauffe", (int)ThermalHudSeverity.Warning)]
    [InlineData(39.1, "Danger de surchauffe", (int)ThermalHudSeverity.Danger)]
    public void AlertsMatchTheCoreTemperatureThresholds(double coreC, string warning, int expectedSeverity)
    {
        ThermalHudData data = CreateData();
        data.CoreK = coreC + 273.15;
        data.ExposureK = 440.0;
        data.Shelter = ShelterStatus.Indeterminate;
        data.GenericProfile = true;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Ombre", view.Environment);
        Assert.Equal("Profil générique", view.ProfileNote);
        Assert.Equal("Abri indéterminé", view.ShelterNote);
        Assert.Equal(warning, view.Warning);
        Assert.Equal((ThermalHudSeverity)expectedSeverity, view.Severity);
    }

    [Fact]
    public void BatteryEmptyDoesNotReduceTheSeverityOfInjury()
    {
        ThermalHudData data = CreateData();
        data.Regulation = ThermalRegulation.BatteryEmpty;
        data.CoreK = 313.15;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.Equal("Batterie vide", view.Regulation);
        Assert.Equal("Danger de surchauffe", view.Warning);
        Assert.Equal(ThermalHudSeverity.Danger, view.Severity);
    }

    [Theory]
    [InlineData(-30.0, 0f)]
    [InlineData(34.0, 0f)]
    [InlineData(35.0, 1f / 6f)]
    [InlineData(36.0, 1f / 3f)]
    [InlineData(37.0, 0.5f)]
    [InlineData(38.0, 2f / 3f)]
    [InlineData(39.0, 5f / 6f)]
    [InlineData(40.0, 1f)]
    [InlineData(80.0, 1f)]
    public void GaugePlacesThresholdsAndClampsExtremeTemperatures(double coreC, float expectedPosition)
    {
        ThermalHudData data = CreateData();
        data.CoreK = coreC + 273.15;

        Assert.Equal(expectedPosition, ThermalHudFormatter.Format(data).GaugePosition);
    }

    [Theory]
    [InlineData(-0.02, "En baisse")]
    [InlineData(-0.019, "Stable")]
    [InlineData(0.019, "Stable")]
    [InlineData(0.02, "En hausse")]
    public void TrendUsesTheExistingThresholdInBothDirections(double trend, string expectedLabel)
    {
        ThermalHudData data = CreateData();
        data.CoreTrendKPerMinute = trend;

        Assert.Equal(expectedLabel, ThermalHudFormatter.Format(data).Trend);
    }

    [Theory]
    [InlineData(2.99, false)]
    [InlineData(3.0, true)]
    [InlineData(8.0, true)]
    public void AgedMeasurementsAreReplacedWithStaleStatus(double age, bool expired)
    {
        ThermalHudData data = CreateData();
        data.GenericProfile = true;
        data.Shelter = ShelterStatus.Indeterminate;
        ThermalHudView snapshot = ThermalHudFormatter.Format(data);
        ThermalHudView visible = ThermalHudFormatter.GetVisibleView(snapshot, age, 10, 10);

        if (expired)
        {
            Assert.False(visible.HasMeasurements);
            Assert.Null(visible.Core);
            Assert.Null(visible.Exposure);
            Assert.Null(visible.ProfileNote);
            Assert.Null(visible.ShelterNote);
            Assert.Equal("Données thermiques périmées", visible.Status);
            Assert.Equal(ThermalHudSeverity.Warning, visible.Severity);
        }
        else
        {
            Assert.Same(snapshot, visible);
        }
    }

    [Fact]
    public void NoAcceptedSnapshotLeavesMeasurementsPending()
    {
        ThermalHudView visible = ThermalHudFormatter.GetVisibleView(null, 8.0, 0, 10);

        Assert.False(visible.HasMeasurements);
        Assert.Equal("Mesures thermiques en attente", visible.Status);
        Assert.Equal(ThermalHudSeverity.Unavailable, visible.Severity);
    }

    [Theory]
    [InlineData(0.0)]
    [InlineData(3.0)]
    public void ChangingCharacterImmediatelyHidesPreviousMeasurements(double age)
    {
        ThermalHudView snapshot = ThermalHudFormatter.Format(CreateData());
        ThermalHudView visible = ThermalHudFormatter.GetVisibleView(snapshot, age, 10, 11);

        Assert.False(visible.HasMeasurements);
        Assert.Null(visible.Core);
        Assert.Equal("Mesures thermiques en attente", visible.Status);
        Assert.Equal(ThermalHudSeverity.Unavailable, visible.Severity);
    }

    [Theory]
    [InlineData((byte)ThermalRegulation.Pending, "Mesures thermiques en attente", (int)ThermalHudSeverity.Unavailable)]
    [InlineData((byte)ThermalRegulation.Suspended, "Suivi thermique suspendu", (int)ThermalHudSeverity.Warning)]
    public void UnavailableMeasurementsDoNotDisplayTemperatures(byte regulation,
        string expectedText, int expectedSeverity)
    {
        ThermalHudData data = CreateData();
        data.Regulation = (ThermalRegulation)regulation;

        ThermalHudView view = ThermalHudFormatter.Format(data);

        Assert.False(view.HasMeasurements);
        Assert.Null(view.Core);
        Assert.Null(view.Medium);
        Assert.Null(view.Warning);
        Assert.Equal(expectedText, view.Status);
        Assert.Equal((ThermalHudSeverity)expectedSeverity, view.Severity);
    }

    private static ThermalHudData CreateData()
    {
        return new ThermalHudData
        {
            AirK = 208.15,
            SurfaceK = 383.15,
            ExposureK = 213.15,
            SolarWm2 = 0.0,
            CoreK = 309.95,
            ShellK = 249.15,
            HasAir = true,
            HasSurface = true,
            Regulation = ThermalRegulation.Standby
        };
    }
}
