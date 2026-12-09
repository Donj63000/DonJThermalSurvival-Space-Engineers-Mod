using DonJThermal.Presentation;
using Xunit;

public sealed class ThermalHudLayoutTests
{
    [Theory]
    [InlineData(0.4f, 0.5f, 0.4f, 0.5f)]
    [InlineData(0.95f, 0.95f, 0.79f, 0.89f)]
    [InlineData(0.0f, 0.95f, 0.0f, 0.89f)]
    [InlineData(0.95f, 0.0f, 0.79f, 0.0f)]
    [InlineData(-0.02f, -0.02f, 0.0f, 0.0f)]
    [InlineData(0.03f, 0.72f, 0.03f, 0.72f)]
    public void ClampsCustomPositionToWholeSafeArea(float x, float y, float expectedX, float expectedY)
    {
        ThermalHudLayout layout = ThermalHudLayout.Fit(x, y, 0.2f, 0.1f);

        Assert.Equal(expectedX, layout.X, 5);
        Assert.Equal(expectedY, layout.Y, 5);
        Assert.Equal(1f, layout.ScaleFactor);
    }

    [Fact]
    public void DefaultPositionLeavesRoomForNativeHud()
    {
        double configuredX = 0.02;
        double configuredY = 0.72;
        ThermalHudLayout layout = ThermalHudLayout.Fit((float)configuredX, (float)configuredY, 0.2f, 0.15f);

        Assert.Equal(0.02f, layout.X);
        Assert.Equal(0.47f, layout.Y, 5);
        Assert.Equal(0.62f, layout.Y + 0.15f * layout.ScaleFactor, 5);
        Assert.Equal(1f, layout.ScaleFactor);
    }

    [Theory]
    [InlineData(0f, 960f, 720f, 10.08f)]
    [InlineData(240f, 1440f, 1080f, 15.12f)]
    [InlineData(560f, 1440f, 1080f, 15.12f)]
    public void DefaultPixelPositionFollowsTheScreenEdge(float safeLeft, float safeWidth, float safeHeight,
        float expectedPixelX)
    {
        ThermalHudLayout layout = ThermalHudLayout.Fit(0.02f, 0.72f, 0.2f, 0.1f);

        Assert.Equal(expectedPixelX, layout.GetPixelX(safeLeft, safeWidth, safeHeight), 3);
    }

    [Theory]
    [InlineData(0.02f, 0.71f, 268.8f)]
    [InlineData(0.95f, 0.95f, 1377.6f)]
    public void CustomPixelPositionFollowsTheSafeArea(float x, float y, float expectedPixelX)
    {
        ThermalHudLayout layout = ThermalHudLayout.Fit(x, y, 0.2f, 0.1f);

        Assert.Equal(expectedPixelX, layout.GetPixelX(240f, 1440f, 1080f), 3);
    }

    [Theory]
    [InlineData(0.5f, 0.5f, 1.98f, 0.4f, 0.5f, 0f, 0.5f)]
    [InlineData(0.5f, 0.5f, 0.4f, 1.98f, 0.5f, 0.5f, 0f)]
    [InlineData(0.02f, 0.72f, 1.50f, 1.24f, 0.5f, 0.02f, 0f)]
    public void ReducesOversizedPanelUniformly(float x, float y, float width, float height,
        float expectedScale, float expectedX, float expectedY)
    {
        ThermalHudLayout layout = ThermalHudLayout.Fit(x, y, width, height);

        Assert.Equal(expectedScale, layout.ScaleFactor, 5);
        Assert.Equal(expectedX, layout.X, 5);
        Assert.Equal(expectedY, layout.Y, 5);
    }
}
