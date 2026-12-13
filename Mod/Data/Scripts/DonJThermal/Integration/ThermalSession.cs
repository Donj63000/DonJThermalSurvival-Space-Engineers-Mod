using System;
using System.Collections.Generic;
using DonJThermal.Configuration;
using DonJThermal.Core;
using DonJThermal.Networking;
using DonJThermal.Presentation;
using Sandbox.ModAPI;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.Utils;

namespace DonJThermal.Integration
{
    [MySessionComponentDescriptor(MyUpdateOrder.AfterSimulation)]
    public sealed class ThermalSession : MySessionComponentBase
    {
        private sealed class TrackedBody
        {
            public long IdentityId;
            public ThermalState State;
            public bool HasState;
            public double SuitEnergyCapacityMultiplier;
            public double PendingDamage;
            public double DamageInterval;
            public string LastFailure;
            public readonly SuitChangeTracker SuitChanges = new SuitChangeTracker();
        }

        private const ushort SnapshotChannel = 49162;
        private const double SampleSeconds = ThermalSimulation.SamplingIntervalSeconds;
        private const int FramesPerSecond = (int)MyEngineConstants.UPDATE_STEPS_PER_SECOND;

        private readonly SimulationClock _clock = new SimulationClock((int)(FramesPerSecond * SampleSeconds));
        private readonly List<IMyPlayer> _players = new List<IMyPlayer>();
        private readonly Dictionary<long, TrackedBody> _bodies = new Dictionary<long, TrackedBody>();
        private readonly HashSet<long> _seen = new HashSet<long>();
        private readonly List<long> _removed = new List<long>();

        private IMyMultiplayer _network;
        private EnvironmentSampler _environment;
        private NativeThermalBridge _native;
        private ThermalStateStore _store;
        private ThermalConfiguration _configuration = ThermalConfiguration.CreateDefault();
        private ThermalHud _hud;
        private bool _server;
        private bool _active;
        private bool _running;
        private bool _registered;
        private long _sequence;
        private long _lastSequence;
        private int _previousFrame;
        private double _simulationSeconds;
        private double _hudX = 0.02;
        private double _hudY = 0.72;
        private double _hudScale = 0.8;

        public override void BeforeStart()
        {
            var session = MyAPIGateway.Session;
            if (session == null || !session.SurvivalMode)
                return;

            _network = MyAPIGateway.Multiplayer;
            _server = session.IsServer;
            _previousFrame = session.GameplayFrameCounter;
            _active = true;
            if (!MyAPIGateway.Utilities.IsDedicated)
                _hud = new ThermalHud();

            if (!_server)
            {
                if (_network != null)
                {
                    _network.RegisterSecureMessageHandler(SnapshotChannel, ReceiveSnapshot);
                    _registered = true;
                }
                return;
            }

            try
            {
                _store = new ThermalStateStore();
                _configuration = _store.Load();
                _hudX = _configuration.HudX;
                _hudY = _configuration.HudY;
                _hudScale = _configuration.HudScale;
                _environment = new EnvironmentSampler(_configuration);
                _environment.Start();
                _native = new NativeThermalBridge();
                _native.Start(MyAPIGateway.Session.DamageSystem);
                _running = true;
                Log("Simulation thermique de Survie prête.");
            }
            catch (Exception exception)
            {
                _active = false;
                Log("Initialisation de la simulation suspendue. " + exception);
            }
        }

        public override void UpdateAfterSimulation()
        {
            if (!_active)
                return;

            int frame = MyAPIGateway.Session.GameplayFrameCounter;
            if (_running && _clock.Advance(frame))
            {
                _simulationSeconds += SampleSeconds;
                UpdateCharacters();
            }
            if (_hud != null)
            {
                int passed = unchecked(frame - _previousFrame);
                double elapsed = passed > 0 && passed <= FramesPerSecond
                    ? (double)passed / FramesPerSecond : 0.0;
                _hud.Update(LocalCharacterId(), _hudX, _hudY, _hudScale, elapsed);
            }
            _previousFrame = frame;
        }

        private void UpdateCharacters()
        {
            _seen.Clear();
            _players.Clear();
            MyAPIGateway.Players.GetPlayers(_players);
            foreach (IMyPlayer player in _players)
            {
                IMyCharacter character = player.Character;
                if (player.IdentityId == 0 || !IsLive(character) || !_seen.Add(character.EntityId))
                    continue;

                TrackedBody body;
                if (!_bodies.TryGetValue(character.EntityId, out body))
                {
                    body = new TrackedBody { IdentityId = player.IdentityId };
                    _bodies.Add(character.EntityId, body);
                }
                try
                {
                    if (body.IdentityId != player.IdentityId)
                        throw new InvalidOperationException("Identité du corps modifiée.");
                    UpdateCharacter(player, character, body);
                    body.LastFailure = null;
                }
                catch (Exception exception)
                {
                    _native.Release(character.EntityId);
                    body.PendingDamage = 0.0;
                    body.DamageInterval = 0.0;
                    body.SuitChanges.Forget();
                    if (body.LastFailure != exception.Message)
                    {
                        Log("Effets suspendus pour le corps " + character.EntityId + ". " + exception);
                        body.LastFailure = exception.Message;
                    }
                }
            }

            _removed.Clear();
            foreach (long body in _bodies.Keys)
            {
                if (!_seen.Contains(body))
                    _removed.Add(body);
            }
            foreach (long body in _removed)
            {
                _native.Release(body);
                _environment.Forget(body);
                _bodies.Remove(body);
            }
        }

        private void UpdateCharacter(IMyPlayer player, IMyCharacter character, TrackedBody body)
        {
            var definition = character.Definition;
            string modelSubtype = definition == null ? null : definition.Id.SubtypeName;
            SuitThermalProfile suit = SuitThermalProfile.ForCharacter(modelSubtype);
            ClimateResult climate = _environment.Sample(character, _simulationSeconds);
            if (suit.IsReinforced)
                climate.Sample.MetabolicW = suit.MetabolicPowerW(climate.Sample.MetabolicW,
                    IsLocomotion(character.CurrentMovementState));
            double exposureK = ThermalKernel.PassiveEquilibriumK(climate.Sample, suit);
            ThermalState before = body.State;
            double previousCapacity = body.SuitEnergyCapacityMultiplier;
            if (!body.HasState)
            {
                double restoredCapacity;
                if (!_store.TryRestore(player.IdentityId, character.EntityId, out before, out restoredCapacity))
                    before = ThermalSimulation.Initialize();
                if (previousCapacity == 0.0)
                    previousCapacity = restoredCapacity;
            }

            _native.Manage(character);
            before = body.SuitChanges.Observe(modelSubtype,
                climate.IsMaintainedShelter && climate.ShelterVerified, climate.Sample.AirK, before);

            float charge = SuitEnergyAdapter.Read(character);
            if (previousCapacity != 0.0 && previousCapacity != suit.EnergyCapacityMultiplier)
            {
                charge = SuitEnergyAdapter.TransferCapacity(player, character, charge,
                    previousCapacity, suit.EnergyCapacityMultiplier);
                body.State = before;
                body.HasState = true;
                body.SuitEnergyCapacityMultiplier = suit.EnergyCapacityMultiplier;
                _store.Record(player.IdentityId, character.EntityId, before, suit.EnergyCapacityMultiplier);
            }
            else
                body.SuitEnergyCapacityMultiplier = suit.EnergyCapacityMultiplier;
            double fullChargeJ = _configuration.SuitEnergyEquivalentWh * 3600.0 * suit.EnergyCapacityMultiplier;
            ThermalInterval result = ThermalSimulation.Advance(
                before, climate.Sample, SampleSeconds, charge * fullChargeJ, suit);

            if (!SuitEnergyAdapter.TryDebit(player, character, charge, result.ElectricalJ, fullChargeJ))
            {
                // Une dépense trop petite pour être confirmée laisse la combinaison évoluer passivement.
                result = ThermalSimulation.Advance(before, climate.Sample, SampleSeconds, 0.0, suit);
            }
            body.State = result.State;
            body.HasState = true;
            _store.Record(player.IdentityId, character.EntityId, result.State, suit.EnergyCapacityMultiplier);

            body.PendingDamage += result.Damage;
            body.DamageInterval += SampleSeconds;
            if (body.DamageInterval >= 1.0)
            {
                if (body.PendingDamage > 0.0)
                    NativeThermalBridge.ApplyDamage(character, body.PendingDamage);
                body.PendingDamage = 0.0;
                body.DamageInterval = 0.0;
            }

            var snapshot = new ThermalSnapshot
            {
                Sequence = ++_sequence,
                CharacterId = character.EntityId,
                CoreK = result.State.CoreK,
                ShellK = result.State.ShellK,
                AirK = climate.Sample.AirK,
                SurfaceK = climate.DisplaySurfaceK,
                ExposureK = exposureK,
                SolarWm2 = climate.Sample.SolarWm2,
                PressurePa = climate.PressurePa,
                IsVenusAtmosphere = climate.IsVenusAtmosphere,
                VolcanicExposure = climate.VolcanicExposure,
                HasAir = climate.HasAir,
                HasSurface = climate.HasSurface,
                InSun = climate.SunVisible,
                GenericProfile = climate.IsGenericProfile,
                Shelter = climate.ShelterStatus,
                Regulation = GetRegulation(charge, result),
                CoreTrendKPerMinute = (result.State.CoreK - before.CoreK) * 60.0 / SampleSeconds,
                HudX = _configuration.HudX,
                HudY = _configuration.HudY,
                HudScale = _configuration.HudScale
            };
            if (_hud != null && snapshot.CharacterId == LocalCharacterId())
                Show(snapshot);
            else if (_network != null && _network.MultiplayerActive && player.SteamUserId != 0UL)
                _network.SendMessageTo(SnapshotChannel, snapshot.Encode(), player.SteamUserId, false);
        }

        private static bool IsLocomotion(MyCharacterMovementEnum movement)
        {
            switch (movement)
            {
                case MyCharacterMovementEnum.Standing:
                case MyCharacterMovementEnum.Sitting:
                case MyCharacterMovementEnum.Crouching:
                case MyCharacterMovementEnum.RotatingLeft:
                case MyCharacterMovementEnum.RotatingRight:
                case MyCharacterMovementEnum.CrouchRotatingLeft:
                case MyCharacterMovementEnum.CrouchRotatingRight:
                case MyCharacterMovementEnum.Falling:
                case MyCharacterMovementEnum.Flying:
                    return false;
                default:
                    return true;
            }
        }

        private static ThermalRegulation GetRegulation(float charge, ThermalInterval result)
        {
            if (charge == 0f)
                return ThermalRegulation.BatteryEmpty;
            if (result.HeatingActive)
                return ThermalRegulation.Heating;
            if (result.CoolingActive)
                return ThermalRegulation.Cooling;
            return ThermalRegulation.Standby;
        }

        private void ReceiveSnapshot(ushort channel, byte[] payload, ulong sender, bool fromServer)
        {
            if (!fromServer || payload == null || payload.Length != ThermalSnapshot.PacketSize)
                return;

            MyAPIGateway.Utilities.InvokeOnGameThread(() =>
            {
                ThermalSnapshot snapshot;
                if (_active && !_server && _hud != null
                    && ThermalSnapshot.TryAccept(payload, fromServer, LocalCharacterId(), _lastSequence, out snapshot))
                {
                    _lastSequence = snapshot.Sequence;
                    Show(snapshot);
                }
            });
        }

        private void Show(ThermalSnapshot snapshot)
        {
            _hudX = snapshot.HudX;
            _hudY = snapshot.HudY;
            _hudScale = snapshot.HudScale;
            _hud.SetSnapshot(snapshot.CharacterId, new ThermalHudData
            {
                CoreK = snapshot.CoreK,
                ShellK = snapshot.ShellK,
                AirK = snapshot.AirK,
                SurfaceK = snapshot.SurfaceK,
                ExposureK = snapshot.ExposureK,
                SolarWm2 = snapshot.SolarWm2,
                PressurePa = snapshot.PressurePa,
                IsVenusAtmosphere = snapshot.IsVenusAtmosphere,
                VolcanicExposure = snapshot.VolcanicExposure,
                HasAir = snapshot.HasAir,
                HasSurface = snapshot.HasSurface,
                InSun = snapshot.InSun,
                GenericProfile = snapshot.GenericProfile,
                Shelter = snapshot.Shelter,
                Regulation = snapshot.Regulation,
                CoreTrendKPerMinute = snapshot.CoreTrendKPerMinute
            });
        }

        public override void Draw()
        {
            if (_active && _hud != null)
                _hud.Draw(LocalCharacterId());
        }

        public override void SaveData()
        {
            if (!_running)
                return;
            try
            {
                _store.Save();
            }
            catch (Exception exception)
            {
                Log("Sauvegarde thermique interrompue. " + exception);
            }
        }

        protected override void UnloadData()
        {
            _active = false;
            _running = false;
            if (_registered)
                _network.UnregisterSecureMessageHandler(SnapshotChannel, ReceiveSnapshot);
            if (_native != null)
                _native.Stop();
            if (_environment != null)
                _environment.Stop();
            _hud = null;
        }

        private static long LocalCharacterId()
        {
            var session = MyAPIGateway.Session;
            IMyPlayer player = session == null ? null : session.LocalHumanPlayer;
            IMyCharacter character = player == null ? null : player.Character;
            return IsLive(character) ? character.EntityId : 0;
        }

        private static bool IsLive(IMyCharacter character)
        {
            return character != null && !character.Closed && !character.MarkedForClose && !character.IsDead;
        }

        internal static void Log(string message)
        {
            MyLog.Default.WriteLineAndConsole("[DonJ Thermal Survival] " + message);
        }
    }
}
