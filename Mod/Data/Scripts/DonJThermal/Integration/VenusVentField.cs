using System;
using DonJThermal.Core;
using Sandbox.Game.Entities;
using VRageMath;

namespace DonJThermal.Integration
{
    internal struct SurfaceVent
    {
        internal VenusVent Source;
        internal Vector3D Position;
        internal Vector3D Up;
        internal Vector3D Wind;

        internal static Vector3D Direction(VenusVent vent)
        {
            return new Vector3D(vent.X, vent.Y, vent.Z);
        }
    }

    // Je ne mémorise que les bouches à portée. Le serveur travaille autour du
    // personnage et le rendu autour de la caméra, avec la même projection.
    internal sealed class VenusVentField
    {
        internal readonly SurfaceVent[] Nearby = new SurfaceVent[VenusVolcanism.Stride * 4];
        internal int Count;
        private long _planetId;
        private Vector3D _anchor;
        private int _life;

        internal void Clear()
        {
            Count = 0;
            _life = 0;
        }

        internal void Update(MyPlanet planet, Vector3D position, bool visual)
        {
            if (planet == null || planet.Generator == null || planet.Generator.Id.SubtypeName != VenusReliefs.SubtypeId)
            {
                Clear();
                return;
            }
            double margin = visual ? 32 : 6;
            if (_planetId == planet.EntityId && _life-- > 0 && Vector3D.DistanceSquared(position, _anchor) < margin * margin)
                return;
            _planetId = planet.EntityId;
            _anchor = position;
            _life = visual ? 15 : 2;
            Count = 0;
            Vector3D center = planet.WorldMatrix.Translation;
            Vector3D relative = position - center;
            double distance = relative.Length();
            if (!(distance > 1) || distance > planet.MaximumRadius + (visual ? 1000 : 20))
                return;
            Vector3D unit = relative / distance;
            double scale = Math.Min(planet.MinimumRadius, distance);
            var vents = VenusVolcanism.Vents;
            for (int i = 0; i < vents.Length; i += VenusVolcanism.Stride)
            {
                VenusVent root = vents[i];
                double limit = (visual ? root.Range : root.HeatRadius) + margin + 65 * planet.AverageRadius / 60000;
                if (root.DistanceSquared(unit.X, unit.Y, unit.Z) * scale * scale > limit * limit)
                    continue;
                for (int j = 0; j < VenusVolcanism.Stride; j++)
                {
                    VenusVent source = vents[i + j];
                    double range = (visual ? source.Range : source.HeatRadius) + margin;
                    if (source.DistanceSquared(unit.X, unit.Y, unit.Z) * scale * scale > range * range)
                        continue;
                    Vector3D up = SurfaceVent.Direction(source);
                    Vector3D ground = planet.GetClosestSurfacePointGlobal(center + up * planet.AverageRadius);
                    double squared = Vector3D.DistanceSquared(ground, position);
                    if (!(squared <= range * range))
                        continue;
                    int slot = Count;
                    if (Count < Nearby.Length)
                        Count++;
                    else
                    {
                        // Sur une petite planète très dense, je conserve les plus proches.
                        double farthest = squared;
                        for (int k = 0; k < Count; k++)
                        {
                            double other = Vector3D.DistanceSquared(Nearby[k].Position, position);
                            if (other > farthest) { farthest = other; slot = k; }
                        }
                        if (slot == Count)
                            continue;
                    }
                    var axis = Math.Abs(up.Y) < 0.999 ? Vector3D.UnitY : Vector3D.UnitZ;
                    Nearby[slot] = new SurfaceVent
                    {
                        Source = source, Up = up, Position = ground,
                        Wind = Vector3D.Normalize(Vector3D.Cross(up, axis))
                    };
                }
            }
        }
    }
}
