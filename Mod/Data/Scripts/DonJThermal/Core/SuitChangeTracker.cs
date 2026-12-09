using System;

namespace DonJThermal.Core
{
    public sealed class SuitChangeTracker
    {
        private string _modelSubtype;
        private bool _confirmedShelter;

        public ThermalState Observe(string modelSubtype, bool confirmedShelter, double ambientK,
            ThermalState state)
        {
            bool knownModel = !string.IsNullOrEmpty(modelSubtype);
            bool changed = knownModel && !string.IsNullOrEmpty(_modelSubtype)
                && !string.Equals(modelSubtype, _modelSubtype, StringComparison.Ordinal);
            if (changed && confirmedShelter && _confirmedShelter)
            {
                ThermalLimits.Require(ambientK, 1.0, 1200.0, "ambientK");
                state.ShellK = ambientK;
            }

            _modelSubtype = knownModel ? modelSubtype : null;
            _confirmedShelter = knownModel && confirmedShelter;
            return state;
        }

        public void Forget()
        {
            _modelSubtype = null;
            _confirmedShelter = false;
        }
    }
}
