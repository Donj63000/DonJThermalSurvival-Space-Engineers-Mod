using System;
using DonJThermal.Integration;
using Sandbox.ModAPI;
using VRage.Game.Entity;
using VRageMath;

namespace DonJThermal.Presentation
{
    // Prototype local, activé à la demande. Les voiles ordinaires restent disponibles sans modèle.
    internal sealed class VenusRefraction
    {
        private const int Capacity = 3;
        private readonly MyEntity[] _models = new MyEntity[Capacity];
        private readonly MatrixD[] _transforms = new MatrixD[Capacity];
        private readonly double[] _weights = new double[Capacity];
        private int _count;

        public void Begin()
        {
            _count = 0;
        }

        public void Consider(Vector3D surface, Vector3D up, Vector3D camera, Vector3D forward, double intensity)
        {
            Vector3D center = surface + up * 0.63;
            Vector3D ray = center - camera;
            double distance = ray.Length();
            if (!(distance > 7.0 && distance < 25.0))
                return;
            ray /= distance;
            double alignment = Vector3D.Dot(ray, forward);
            if (alignment < 0.6 || Math.Abs(Vector3D.Dot(ray, up)) > 0.34)
                return;

            double weight = intensity * alignment;
            if (weight < 0.075)
                return;

            int slot = _count;
            if (_count == Capacity)
            {
                slot = 0;
                for (int i = 1; i < Capacity; i++)
                    if (_weights[i] < _weights[slot])
                        slot = i;
                if (_weights[slot] >= weight)
                    return;
            }
            else
                _count++;

            _weights[slot] = weight;
            _transforms[slot] = MatrixD.CreateWorld(center, ray, up);
        }

        public void Present(string modPath)
        {
            for (int i = 0; i < _count; i++)
            {
                MyEntity model = _models[i];
                if (model == null || model.MarkedForClose || model.Closed)
                {
                    // J'initialise uniquement le maillage, sans composant physique, réseau ni sauvegarde.
                    model = new MyEntity();
                    _models[i] = model;
                    model.Init(null, modPath + @"/Models/DonJVenusConvection/Refraction.mwm", null, 1f);
                    model.Save = false;
                    model.SyncFlag = false;
                    model.IsPreview = true;
                    model.Render.CastShadows = false;
                    model.WorldMatrix = _transforms[i];
                    MyAPIGateway.Entities.AddEntity(model, true);
                }
                else
                    model.WorldMatrix = _transforms[i];
                model.Render.Visible = true;
            }
            for (int i = _count; i < Capacity; i++)
            {
                MyEntity model = _models[i];
                if (model != null && !model.MarkedForClose && !model.Closed)
                    model.Render.Visible = false;
            }
        }

        public void Clear()
        {
            _count = 0;
            for (int i = 0; i < Capacity; i++)
            {
                MyEntity model = _models[i];
                _models[i] = null;
                if (model == null || model.Closed || model.MarkedForClose)
                    continue;
                try
                {
                    model.Close();
                }
                catch (Exception exception)
                {
                    ThermalSession.Log("Fermeture de la réfraction de Vénus impossible. " + exception);
                }
            }
        }
    }
}
