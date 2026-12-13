using System;
using DonJThermal.Core;

namespace DonJThermal.Networking
{
    internal enum ThermalRegulation : byte
    {
        Pending,
        Standby,
        Heating,
        Cooling,
        BatteryEmpty,
        Suspended
    }

    internal struct ThermalSnapshot
    {
        public const int PacketSize = 108;
        private const byte Version = 3;
        private const int KnownFlags = 63;

        public long Sequence;
        public long CharacterId;
        public double CoreK;
        public double ShellK;
        public double AirK;
        public double SurfaceK;
        public double CoreTrendKPerMinute;
        public double HudX;
        public double HudY;
        public double HudScale;
        public double ExposureK;
        public double SolarWm2;
        public double PressurePa;
        public bool HasAir;
        public bool HasSurface;
        public bool InSun;
        public bool GenericProfile;
        public bool IsVenusAtmosphere;
        public bool VolcanicExposure;
        public ShelterStatus Shelter;
        public ThermalRegulation Regulation;

        public byte[] Encode()
        {
            var data = new byte[PacketSize];
            data[0] = Version;
            data[1] = (byte)((HasAir ? 1 : 0) | (HasSurface ? 2 : 0)
                | (InSun ? 4 : 0) | (GenericProfile ? 8 : 0) | (IsVenusAtmosphere ? 16 : 0) | (VolcanicExposure ? 32 : 0));
            data[2] = (byte)Shelter;
            data[3] = (byte)Regulation;
            WriteLong(data, 4, Sequence);
            WriteLong(data, 12, CharacterId);
            WriteDouble(data, 20, CoreK);
            WriteDouble(data, 28, ShellK);
            WriteDouble(data, 36, AirK);
            WriteDouble(data, 44, SurfaceK);
            WriteDouble(data, 52, CoreTrendKPerMinute);
            WriteDouble(data, 60, HudX);
            WriteDouble(data, 68, HudY);
            WriteDouble(data, 76, HudScale);
            WriteDouble(data, 84, ExposureK);
            WriteDouble(data, 92, SolarWm2);
            WriteDouble(data, 100, PressurePa);
            return data;
        }

        public static bool TryAccept(byte[] data, bool fromServer, long currentBody,
            long lastSequence, out ThermalSnapshot result)
        {
            result = default(ThermalSnapshot);
            if (!fromServer || currentBody == 0 || data == null || data.Length != PacketSize
                || data[0] != Version || (data[1] & ~KnownFlags) != 0
                || data[2] > (byte)ShelterStatus.Indeterminate
                || data[3] < (byte)ThermalRegulation.Standby
                || data[3] > (byte)ThermalRegulation.Suspended)
                return false;

            var snapshot = new ThermalSnapshot
            {
                Sequence = ReadLong(data, 4),
                CharacterId = ReadLong(data, 12),
                CoreK = ReadDouble(data, 20),
                ShellK = ReadDouble(data, 28),
                AirK = ReadDouble(data, 36),
                SurfaceK = ReadDouble(data, 44),
                CoreTrendKPerMinute = ReadDouble(data, 52),
                HudX = ReadDouble(data, 60),
                HudY = ReadDouble(data, 68),
                HudScale = ReadDouble(data, 76),
                ExposureK = ReadDouble(data, 84),
                SolarWm2 = ReadDouble(data, 92),
                PressurePa = ReadDouble(data, 100),
                HasAir = (data[1] & 1) != 0,
                HasSurface = (data[1] & 2) != 0,
                InSun = (data[1] & 4) != 0,
                GenericProfile = (data[1] & 8) != 0,
                IsVenusAtmosphere = (data[1] & 16) != 0,
                VolcanicExposure = (data[1] & 32) != 0,
                Shelter = (ShelterStatus)data[2],
                Regulation = (ThermalRegulation)data[3]
            };

            if (snapshot.CharacterId != currentBody || snapshot.Sequence <= lastSequence
                || !IsTemperature(snapshot.CoreK) || !IsTemperature(snapshot.ShellK)
                || !IsTemperature(snapshot.AirK) || !IsTemperature(snapshot.SurfaceK)
                || !InRange(snapshot.ExposureK, 1.0, 1300.0)
                || !InRange(snapshot.SolarWm2, 0.0, 20000.0)
                || !InRange(snapshot.PressurePa, 0.0, VenusAtmosphere.MaximumPressurePa)
                || (snapshot.IsVenusAtmosphere && (!snapshot.HasAir
                    || snapshot.Shelter == ShelterStatus.Maintained || snapshot.PressurePa <= 0.0))
                || (snapshot.VolcanicExposure && (!snapshot.IsVenusAtmosphere || snapshot.Shelter != ShelterStatus.Exterior))
                || (!snapshot.IsVenusAtmosphere && snapshot.PressurePa != 0.0)
                || !InRange(snapshot.CoreTrendKPerMinute, -100.0, 100.0)
                || !InRange(snapshot.HudX, 0.0, 1.0) || !InRange(snapshot.HudY, 0.0, 1.0)
                || !InRange(snapshot.HudScale, 0.05, 4.0))
                return false;

            result = snapshot;
            return true;
        }

        internal static bool IsTemperature(double kelvin)
        {
            return InRange(kelvin, 1.0, 1200.0);
        }

        private static bool InRange(double value, double minimum, double maximum)
        {
            return value >= minimum && value <= maximum;
        }

        private static void WriteDouble(byte[] data, int offset, double value)
        {
            WriteLong(data, offset, BitConverter.DoubleToInt64Bits(value));
        }

        private static double ReadDouble(byte[] data, int offset)
        {
            return BitConverter.Int64BitsToDouble(ReadLong(data, offset));
        }

        // L'ordre des octets est fixé par le protocole.
        private static void WriteLong(byte[] data, int offset, long value)
        {
            for (int i = 0; i < 8; i++)
                data[offset + i] = unchecked((byte)(value >> (8 * i)));
        }

        private static long ReadLong(byte[] data, int offset)
        {
            long value = 0;
            for (int i = 0; i < 8; i++)
                value |= (long)data[offset + i] << (8 * i);
            return value;
        }
    }
}
