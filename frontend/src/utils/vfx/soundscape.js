/**
 * Procedural Web Audio API Eastern Zen Soundscape & Tactile SFX Engine.
 * Zero external audio files, zero network requests, muted by default.
 * Features:
 * - True continuous Oriental Ambient Soundscape (warm pentatonic temple pad, soft bamboo breeze,
 *   sparse guqin droplets every 4-7s) with smooth fade-in/out and tab-visibility pause.
 * - Proper async AudioContext.resume() handling so first click NEVER gets swallowed silently.
 * - Crisp audible guqin chimes, parchment card flips, bamboo slip detents, and bronze singing bowl.
 */

let _ctx = null;
let _enabled = false;
let _ambientRunning = false;
let _ambientNodes = null;
let _dropletTimer = null;
let _unlockBound = false;
let _visibilityBound = false;

const PENTATONIC_HZ = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33, 659.25];

function getAudioContext() {
  if (typeof window === 'undefined') return null;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!_ctx) {
    _ctx = new AudioCtx();
  }
  return _ctx;
}

function withReadyContext(callback) {
  const ctx = getAudioContext();
  if (!ctx) return;
  if (ctx.state === 'running') {
    callback(ctx);
    return;
  }
  ctx
    .resume()
    .then(() => {
      if (_enabled && ctx.state === 'running') {
        callback(ctx);
      }
    })
    .catch(() => {
      /* Autoplay blocked until next user gesture */
    });
}

function bindGestureUnlocker() {
  if (_unlockBound || typeof window === 'undefined') return;
  _unlockBound = true;
  const onFirstGesture = () => {
    if (!_enabled) return;
    withReadyContext(() => {
      if (_enabled && !_ambientRunning) {
        startAmbientSoundscape();
      }
    });
  };
  window.addEventListener('pointerdown', onFirstGesture, { passive: true });
  window.addEventListener('keydown', onFirstGesture, { passive: true });
}

function bindVisibilityHandler() {
  if (_visibilityBound || typeof document === 'undefined') return;
  _visibilityBound = true;
  document.addEventListener('visibilitychange', () => {
    if (!_ctx || !_ambientNodes) return;
    const now = _ctx.currentTime;
    try {
      const target = document.hidden || !_enabled ? 0.0001 : 0.22;
      _ambientNodes.masterGain.gain.cancelScheduledValues(now);
      _ambientNodes.masterGain.gain.setTargetAtTime(target, now, 0.25);
    } catch {
      /* ignore */
    }
  });
}

function scheduleNextDroplet() {
  if (_dropletTimer) {
    clearTimeout(_dropletTimer);
    _dropletTimer = null;
  }
  if (!_enabled || !_ambientRunning) return;
  const delayMs = 3600 + Math.floor(Math.random() * 3200);
  _dropletTimer = setTimeout(() => {
    if (!_enabled || !_ambientRunning) return;
    if (typeof document === 'undefined' || !document.hidden) {
      const idx = Math.floor(Math.random() * PENTATONIC_HZ.length);
      playGuqinPluck(idx, 0.14);
    }
    scheduleNextDroplet();
  }, delayMs);
}

export function startAmbientSoundscape() {
  if (!_enabled || _ambientRunning) return;
  withReadyContext((ctx) => {
    if (!_enabled || _ambientRunning) return;
    _ambientRunning = true;
    bindVisibilityHandler();

    const now = ctx.currentTime;
    const masterGain = ctx.createGain();
    masterGain.gain.setValueAtTime(0.0001, now);
    masterGain.gain.linearRampToValueAtTime(0.22, now + 1.1);
    masterGain.connect(ctx.destination);

    // 1. Warm velvet temple drone (C3 130.81Hz + G3 196.00Hz + slow breathing LFO)
    const padFilter = ctx.createBiquadFilter();
    padFilter.type = 'lowpass';
    padFilter.frequency.setValueAtTime(420, now);
    padFilter.connect(masterGain);

    const droneGain = ctx.createGain();
    droneGain.gain.setValueAtTime(0.18, now);
    droneGain.connect(padFilter);

    const oscRoot = ctx.createOscillator();
    oscRoot.type = 'sine';
    oscRoot.frequency.setValueAtTime(130.81, now); // C3

    const oscFifth = ctx.createOscillator();
    oscFifth.type = 'triangle';
    oscFifth.frequency.setValueAtTime(196.0, now); // G3
    const fifthGain = ctx.createGain();
    fifthGain.gain.setValueAtTime(0.45, now);

    // Slow breathing LFO modulating filter warmth
    const lfo = ctx.createOscillator();
    lfo.type = 'sine';
    lfo.frequency.setValueAtTime(0.09, now);
    const lfoDepth = ctx.createGain();
    lfoDepth.gain.setValueAtTime(130, now);
    lfo.connect(lfoDepth);
    lfoDepth.connect(padFilter.frequency);

    oscRoot.connect(droneGain);
    oscFifth.connect(fifthGain);
    fifthGain.connect(droneGain);

    // 2. Soft mountain bamboo breeze (filtered pink-ish noise loop)
    const bufLen = ctx.sampleRate * 3;
    const noiseBuf = ctx.createBuffer(1, bufLen, ctx.sampleRate);
    const out = noiseBuf.getChannelData(0);
    let b0 = 0;
    let b1 = 0;
    let b2 = 0;
    for (let i = 0; i < bufLen; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.997 * b0 + white * 0.029;
      b1 = 0.985 * b1 + white * 0.032;
      b2 = 0.95 * b2 + white * 0.048;
      out[i] = (b0 + b1 + b2) * 0.35;
    }
    const breezeSrc = ctx.createBufferSource();
    breezeSrc.buffer = noiseBuf;
    breezeSrc.loop = true;

    const breezeFilter = ctx.createBiquadFilter();
    breezeFilter.type = 'bandpass';
    breezeFilter.frequency.setValueAtTime(520, now);
    breezeFilter.Q.setValueAtTime(0.9, now);

    const breezeGain = ctx.createGain();
    breezeGain.gain.setValueAtTime(0.11, now);

    breezeSrc.connect(breezeFilter);
    breezeFilter.connect(breezeGain);
    breezeGain.connect(masterGain);

    oscRoot.start(now);
    oscFifth.start(now);
    lfo.start(now);
    breezeSrc.start(now);

    _ambientNodes = { masterGain, oscRoot, oscFifth, lfo, breezeSrc };
    scheduleNextDroplet();
  });
}

export function stopAmbientSoundscape() {
  _ambientRunning = false;
  if (_dropletTimer) {
    clearTimeout(_dropletTimer);
    _dropletTimer = null;
  }
  const nodes = _ambientNodes;
  _ambientNodes = null;
  if (!nodes || !_ctx) return;

  const now = _ctx.currentTime;
  try {
    nodes.masterGain.gain.cancelScheduledValues(now);
    nodes.masterGain.gain.setValueAtTime(Math.max(0.0001, nodes.masterGain.gain.value), now);
    nodes.masterGain.gain.linearRampToValueAtTime(0.0001, now + 0.42);
    setTimeout(() => {
      try {
        nodes.oscRoot.stop();
        nodes.oscFifth.stop();
        nodes.lfo.stop();
        nodes.breezeSrc.stop();
        nodes.masterGain.disconnect();
      } catch {
        /* ignore already stopped */
      }
    }, 480);
  } catch {
    /* ignore */
  }
}

export function setSoundEnabled(flag, opts = {}) {
  const next = Boolean(flag);
  _enabled = next;
  bindGestureUnlocker();

  if (next) {
    if (opts.fromUserGesture) {
      playWelcomeChord();
      startAmbientSoundscape();
    } else {
      // If restored from localStorage on page load, start ambient once browser allows audio
      const ctx = getAudioContext();
      if (ctx && ctx.state === 'running') {
        startAmbientSoundscape();
      }
    }
  } else {
    stopAmbientSoundscape();
  }
}

export function isSoundEnabled() {
  return _enabled;
}

/** Unmistakable warm ascending pentatonic guqin chord when enabling Soundscape */
export function playWelcomeChord() {
  if (!_enabled) return;
  withReadyContext((ctx) => {
    const chord = [261.63, 392.0, 523.25]; // C4 -> G4 -> C5
    chord.forEach((freq, idx) => {
      const start = ctx.currentTime + idx * 0.11;
      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();

      osc1.type = 'triangle';
      osc2.type = 'sine';
      osc1.frequency.setValueAtTime(freq, start);
      osc2.frequency.setValueAtTime(freq * 2, start);

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(2200, start);
      filter.frequency.exponentialRampToValueAtTime(420, start + 1.4);

      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.linearRampToValueAtTime(0.22, start + 0.018);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 1.55);

      osc1.connect(filter);
      osc2.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);

      osc1.start(start);
      osc2.start(start);
      osc1.stop(start + 1.6);
      osc2.stop(start + 1.6);
    });
  });
}

/** Crisp guqin pentatonic pluck */
export function playGuqinPluck(noteIndex = 3, peakGain = 0.22) {
  if (!_enabled) return;
  withReadyContext((ctx) => {
    const now = ctx.currentTime;
    const freq = PENTATONIC_HZ[Math.abs(noteIndex) % PENTATONIC_HZ.length];

    const osc1 = ctx.createOscillator();
    const osc2 = ctx.createOscillator();
    const gain = ctx.createGain();
    const filter = ctx.createBiquadFilter();

    osc1.type = 'triangle';
    osc2.type = 'sine';
    osc1.frequency.setValueAtTime(freq, now);
    osc2.frequency.setValueAtTime(freq * 2.0, now);

    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(1900, now);
    filter.frequency.exponentialRampToValueAtTime(360, now + 1.0);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(peakGain, now + 0.015);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 1.25);

    osc1.connect(filter);
    osc2.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);

    osc1.start(now);
    osc2.start(now);
    osc1.stop(now + 1.3);
    osc2.stop(now + 1.3);
  });
}

/** Tactile parchment card turn + soft sparkle */
export function playCardFlip() {
  if (!_enabled) return;
  withReadyContext((ctx) => {
    const now = ctx.currentTime;
    const bufferSize = Math.floor(ctx.sampleRate * 0.09);
    const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      const env = Math.sin((i / bufferSize) * Math.PI);
      data[i] = (Math.random() * 2 - 1) * env * 0.35;
    }

    const noise = ctx.createBufferSource();
    noise.buffer = buffer;

    const bandpass = ctx.createBiquadFilter();
    bandpass.type = 'bandpass';
    bandpass.frequency.setValueAtTime(1500, now);
    bandpass.frequency.exponentialRampToValueAtTime(2900, now + 0.08);
    bandpass.Q.value = 1.4;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.28, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.095);

    noise.connect(bandpass);
    bandpass.connect(gain);
    gain.connect(ctx.destination);
    noise.start(now);
  });
}

/** Crisp woody bamboo slip detent */
export function playBambooClick(pitchShift = 0) {
  if (!_enabled) return;
  withReadyContext((ctx) => {
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    const base = 760 + pitchShift * 70;
    osc.frequency.setValueAtTime(base, now);
    osc.frequency.exponentialRampToValueAtTime(base * 0.52, now + 0.055);

    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(0.22, now + 0.004);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.08);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.085);
  });
}

/** Meditative bronze temple singing bowl chime */
export function playBronzeBell() {
  if (!_enabled) return;
  withReadyContext((ctx) => {
    const now = ctx.currentTime;
    const partials = [
      { freq: 396, amp: 0.16, dur: 2.3 },
      { freq: 794, amp: 0.06, dur: 1.6 },
      { freq: 1188, amp: 0.028, dur: 1.0 },
    ];

    for (const p of partials) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(p.freq, now);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(p.amp, now + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + p.dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + p.dur + 0.05);
    }
  });
}
