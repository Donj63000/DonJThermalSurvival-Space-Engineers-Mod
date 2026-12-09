using System;
using System.Buffers.Binary;
using DonJThermal.Core;
using DonJThermal.Integration;
using DonJThermal.Networking;
using Xunit;

public sealed class SessionContractTests
{
    [Fact]
    public void OneSampleUsesThirtySimulationTicksEvenWithRepeatedFrames()
    {
        var clock = new SimulationClock(30);
        Assert.False(clock.Advance(100));
        for (int tick = 101; tick < 130; tick++)
        {
            Assert.False(clock.Advance(tick));
            Assert.False(clock.Advance(tick));
        }
        Assert.True(clock.Advance(130));
        Assert.False(clock.Advance(130));
    }

    [Fact]
    public void ReloadAndLongPauseDoNotAccumulateDamageTime()
    {
        var clock = new SimulationClock(30);
        Assert.False(clock.Advance(600));
        Assert.False(clock.Advance(629));
        Assert.False(clock.Advance(36000));
        Assert.False(clock.Advance(2));
        Assert.False(clock.Advance(31));
        Assert.True(clock.Advance(32));
    }

    [Fact]
    public void ValidSnapshotRoundTripsWithinPayloadBudget()
    {
        ThermalSnapshot original = Snapshot();
        byte[] packet = original.Encode();
        ThermalSnapshot received;

        Assert.Equal(108, packet.Length);
        Assert.True(packet.Length < 512);
        Assert.Equal(3, packet[0]);
        Assert.Equal(BitConverter.DoubleToInt64Bits(original.ExposureK),
            BinaryPrimitives.ReadInt64LittleEndian(packet.AsSpan(84, 8)));
        Assert.Equal(BitConverter.DoubleToInt64Bits(original.SolarWm2),
            BinaryPrimitives.ReadInt64LittleEndian(packet.AsSpan(92, 8)));
        Assert.True(ThermalSnapshot.TryAccept(packet, true, 44, 2, out received));
        Assert.Equal(original.CoreK, received.CoreK);
        Assert.Equal(original.SurfaceK, received.SurfaceK);
        Assert.Equal(original.ExposureK, received.ExposureK);
        Assert.Equal(original.SolarWm2, received.SolarWm2);
        Assert.Equal(original.CoreTrendKPerMinute, received.CoreTrendKPerMinute);
        Assert.Equal(original.Shelter, received.Shelter);
        Assert.Equal(original.Regulation, received.Regulation);
        Assert.False(received.HasAir);
        Assert.True(received.HasSurface);
    }

    [Fact]
    public void RejectsClientPacketsWrongBodiesOldSequencesAndMalformedHeaders()
    {
        byte[] packet = Snapshot().Encode();
        ThermalSnapshot unused;

        Assert.False(ThermalSnapshot.TryAccept(packet, false, 44, 2, out unused));
        Assert.False(ThermalSnapshot.TryAccept(packet, true, 0, 2, out unused));
        Assert.False(ThermalSnapshot.TryAccept(packet, true, 55, 2, out unused));
        Assert.False(ThermalSnapshot.TryAccept(packet, true, 44, 3, out unused));
        Assert.False(ThermalSnapshot.TryAccept(new byte[512], true, 44, 2, out unused));
        packet[2] = 9;
        Assert.False(ThermalSnapshot.TryAccept(packet, true, 44, 2, out unused));
        packet = Snapshot().Encode();
        packet[0] = 255;
        Assert.False(ThermalSnapshot.TryAccept(packet, true, 44, 2, out unused));
    }

    [Fact]
    public void RejectsVersionOneWithOrWithoutExtraBytes()
    {
        byte[] oversizedLegacy = Snapshot().Encode();
        oversizedLegacy[0] = 1;
        var legacy = new byte[84];
        Buffer.BlockCopy(oversizedLegacy, 0, legacy, 0, legacy.Length);
        ThermalSnapshot unused;

        Assert.False(ThermalSnapshot.TryAccept(legacy, true, 44, 2, out unused));
        Assert.False(ThermalSnapshot.TryAccept(oversizedLegacy, true, 44, 2, out unused));
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(0.0)]
    public void RejectsInvalidTemperaturesEvenInVacuum(double invalid)
    {
        ThermalSnapshot snapshot = Snapshot();
        snapshot.AirK = invalid;
        ThermalSnapshot unused;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out unused));
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(0.99)]
    [InlineData(1300.01)]
    public void RejectsInvalidPassiveEquilibrium(double invalid)
    {
        ThermalSnapshot snapshot = Snapshot();
        snapshot.ExposureK = invalid;
        ThermalSnapshot unused;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out unused));
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(-0.01)]
    [InlineData(20000.01)]
    public void RejectsInvalidSolarIrradiance(double invalid)
    {
        ThermalSnapshot snapshot = Snapshot();
        snapshot.SolarWm2 = invalid;
        ThermalSnapshot unused;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out unused));
    }

    [Theory]
    [InlineData(1.0, 0.0)]
    [InlineData(1300.0, 20000.0)]
    public void AcceptsTheNewFieldsAtTheirBounds(double exposureK, double solarWm2)
    {
        ThermalSnapshot snapshot = Snapshot();
        snapshot.ExposureK = exposureK;
        snapshot.SolarWm2 = solarWm2;
        ThermalSnapshot received;

        Assert.True(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out received));
        Assert.Equal(exposureK, received.ExposureK);
        Assert.Equal(solarWm2, received.SolarWm2);
    }

    [Fact]
    public void RestoresSameBodyAndRejectsRespawnOrCorruptSave()
    {
        var saved = new ThermalPlayerData { IdentityId = 12, CharacterId = 44, CoreK = 305.0, ShellK = 200.0 };
        var world = new ThermalWorldData { Schema = ThermalWorldData.CurrentSchema, Generation = 1 };
        world.Players.Add(saved);

        Assert.True(world.IsValid());
        ThermalState state;
        Assert.True(saved.TryRestore(44, out state));
        Assert.Equal(305.0, state.CoreK);
        Assert.False(saved.TryRestore(45, out state));
        world.Players.Add(saved);
        Assert.False(world.IsValid());
        world.Players.RemoveAt(1);
        saved.ShellK = double.NaN;
        Assert.False(world.IsValid());
    }

    private static ThermalSnapshot Snapshot()
    {
        return new ThermalSnapshot
        {
            Sequence = 3,
            CharacterId = 44,
            CoreK = 310.5,
            ShellK = 200.4,
            AirK = 3.0,
            SurfaceK = 100.15,
            ExposureK = 208.0937849064153,
            SolarWm2 = 1361.0,
            CoreTrendKPerMinute = -0.02,
            HudX = 0.02,
            HudY = 0.72,
            HudScale = 0.8,
            HasSurface = true,
            Shelter = ShelterStatus.Exterior,
            Regulation = ThermalRegulation.Heating
        };
    }
}
