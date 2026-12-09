namespace DonJThermal.Integration
{
    internal sealed class SimulationClock
    {
        private readonly int _framesPerSample;
        private int _previousFrame;
        private int _frames;
        private bool _initialized;

        public SimulationClock(int framesPerSample)
        {
            _framesPerSample = framesPerSample;
        }

        public bool Advance(int frame)
        {
            int previous = _previousFrame;
            _previousFrame = frame;
            if (!_initialized)
            {
                _initialized = true;
                return false;
            }

            // Je reprends au dernier tick après une interruption ou un changement de compteur.
            int elapsed = unchecked(frame - previous);
            if (elapsed < 0 || elapsed > _framesPerSample)
            {
                _frames = 0;
                return false;
            }

            _frames += elapsed;
            if (_frames < _framesPerSample)
                return false;

            _frames -= _framesPerSample;
            return true;
        }
    }
}
