using System;
using System.Collections.Generic;
using DonJThermal.Configuration;
using DonJThermal.Core;
using Sandbox.Definitions;
using Sandbox.ModAPI;
using SpaceEngineers.Game.ModAPI;
using VRage.Game;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRageMath;

namespace DonJThermal.Integration
{
    internal sealed class ShelterDetector
    {
        private readonly ThermalConfiguration _configuration;
        private readonly Dictionary<long, Observation> _observations = new Dictionary<long, Observation>();
        private readonly Dictionary<long, GridVents> _gridVents = new Dictionary<long, GridVents>();
        private readonly Dictionary<string, IMyModelDummy> _dummies = new Dictionary<string, IMyModelDummy>();

        public ShelterDetector(ThermalConfiguration configuration)
        {
            _configuration = configuration;
        }

        public ShelterStatus Detect(IMyCharacter character, Vector3D position, double simulationSeconds,
            out bool maintainedShelterVerified)
        {
            maintainedShelterVerified = false;
            var cockpit = character.Parent as IMyCockpit;
            if (cockpit != null)
            {
                MyCubeBlockDefinition block;
                MyDefinitionManager.Static.TryGetCubeBlockDefinition(cockpit.BlockDefinition, out block);
                var definition = block as MyCockpitDefinition;
                if (definition != null && definition.IsPressurized)
                {
                    // La réserve d'un cockpit fermé est distincte de celle de la salle qui l'entoure.
                    ShelterStatus cabin = cockpit.IsWorking && definition.OxygenCapacity > 0.0f
                        && IsPressurized(cockpit.OxygenFilledRatio)
                        ? ShelterStatus.Maintained : ShelterStatus.Exterior;
                    maintainedShelterVerified = cabin == ShelterStatus.Maintained;
                    return Remember(character.EntityId, cockpit.EntityId, cabin, simulationSeconds);
                }
            }

            var area = new BoundingSphereD(position, 1.0);
            List<IMyEntity> nearby = MyAPIGateway.Entities.GetTopMostEntitiesInSphere(ref area);
            long uncertainGrid = 0;
            Observation previous;
            _observations.TryGetValue(character.EntityId, out previous);
            foreach (IMyEntity entity in nearby)
            {
                var grid = entity as IMyCubeGrid;
                if (grid == null || grid.MarkedForClose)
                    continue;

                IMyGridGasSystem gas = grid.GasSystem;
                if (gas == null)
                    continue;

                // Je ne lis pas les positions et les salles pendant la reconstruction du système d'air.
                if (gas.IsProcessingData)
                {
                    if (uncertainGrid == 0 || grid.EntityId == previous.GridId)
                        uncertainGrid = grid.EntityId;
                    continue;
                }

                IMyOxygenBlock oxygenBlock = gas.GetOxygenBlock(position);
                IMyOxygenRoom room = oxygenBlock == null ? null : oxygenBlock.Room;
                if (room == null)
                    continue;

                if (room.IsDirty)
                {
                    if (uncertainGrid == 0 || grid.EntityId == previous.GridId)
                        uncertainGrid = grid.EntityId;
                    continue;
                }

                if (room.IsAirtight && IsPressurized(room.OxygenLevel(grid.GridSize))
                    && HasWorkingVentInRoom(grid, gas, room))
                {
                    maintainedShelterVerified = true;
                    return Remember(character.EntityId, grid.EntityId, ShelterStatus.Maintained, simulationSeconds);
                }
            }

            if (uncertainGrid == 0)
                return Remember(character.EntityId, 0, ShelterStatus.Exterior, simulationSeconds);

            // Je garde une observation appartenant à la même grille, sans prolonger sa durée à chaque lecture.
            if (previous.GridId == uncertainGrid && simulationSeconds >= previous.SampledAt
                && simulationSeconds - previous.SampledAt <= _configuration.ShelterMemorySeconds)
                return previous.Status;

            return ShelterStatus.Indeterminate;
        }

        public void Forget(long characterId)
        {
            _observations.Remove(characterId);
        }

        public void RemoveGrid(long gridId)
        {
            GridVents vents;
            if (_gridVents.TryGetValue(gridId, out vents))
            {
                vents.Stop();
                _gridVents.Remove(gridId);
            }
        }

        public void Stop()
        {
            foreach (GridVents vents in _gridVents.Values)
                vents.Stop();
            _gridVents.Clear();
            _observations.Clear();
            _dummies.Clear();
        }

        private bool IsPressurized(float fraction)
        {
            return !float.IsNaN(fraction) && !float.IsInfinity(fraction)
                && fraction >= _configuration.MinimumShelterPressure;
        }

        private bool HasWorkingVentInRoom(IMyCubeGrid grid, IMyGridGasSystem gas, IMyOxygenRoom room)
        {
            GridVents cache;
            if (!_gridVents.TryGetValue(grid.EntityId, out cache))
            {
                cache = new GridVents(grid);
                _gridVents.Add(grid.EntityId, cache);
            }

            foreach (IMyAirVent vent in cache.Vents)
            {
                if (vent.MarkedForClose || !vent.IsWorking || vent.Depressurize || vent.Model == null)
                    continue;

                _dummies.Clear();
                vent.Model.GetDummies(_dummies);
                IMyModelDummy outlet;
                if (!_dummies.TryGetValue("vent_001", out outlet))
                    continue;

                // Je vérifie la bouche d'aération utilisée par le moteur, qui peut desservir une pièce voisine.
                Vector3D outletPosition = (MatrixD.Normalize(outlet.Matrix) * vent.WorldMatrix).Translation;
                IMyOxygenBlock block = gas.GetOxygenBlock(outletPosition);
                if (block != null && object.ReferenceEquals(room, block.Room))
                    return true;
            }

            return false;
        }

        private ShelterStatus Remember(long characterId, long gridId, ShelterStatus status, double at)
        {
            _observations[characterId] = new Observation { GridId = gridId, Status = status, SampledAt = at };
            return status;
        }

        private struct Observation
        {
            public long GridId;
            public ShelterStatus Status;
            public double SampledAt;
        }

        private sealed class GridVents
        {
            private readonly IMyCubeGrid _grid;
            private readonly List<IMySlimBlock> _blocks = new List<IMySlimBlock>();
            private readonly List<IMyAirVent> _vents = new List<IMyAirVent>();
            private bool _refresh = true;

            public GridVents(IMyCubeGrid grid)
            {
                _grid = grid;
                _grid.OnBlockAdded += Refresh;
                _grid.OnBlockRemoved += Refresh;
            }

            public List<IMyAirVent> Vents
            {
                get
                {
                    if (_refresh)
                    {
                        _vents.Clear();
                        _grid.GetBlocks(_blocks, IsVent);
                        foreach (IMySlimBlock block in _blocks)
                            _vents.Add((IMyAirVent)block.FatBlock);
                        _blocks.Clear();
                        _refresh = false;
                    }

                    return _vents;
                }
            }

            public void Stop()
            {
                _grid.OnBlockAdded -= Refresh;
                _grid.OnBlockRemoved -= Refresh;
                _blocks.Clear();
                _vents.Clear();
            }

            private void Refresh(IMySlimBlock block)
            {
                _refresh = true;
            }

            private static bool IsVent(IMySlimBlock block)
            {
                return block.FatBlock is IMyAirVent;
            }
        }
    }
}
