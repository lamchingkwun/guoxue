/**
 * Celebratory Eastern Stardust Burst (canvas-confetti) & subtle mobile haptics.
 * Respects motionLevel ('rich' | 'balanced' | 'minimal') and prefers-reduced-motion.
 */
import confetti from 'canvas-confetti';

const EASTERN_PALETTE = ['#cfa962', '#e8d094', '#1b635c', '#3bb0a4', '#f4ebd4'];

export function prefersReducedMotion() {
  if (typeof window === 'undefined') return false;
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
}

export function burstGoldDust({
  motionLevel = 'rich',
  origin = { x: 0.5, y: 0.58 },
  intensity = 'medium',
} = {}) {
  if (typeof window === 'undefined') return;
  if (motionLevel === 'minimal' || prefersReducedMotion()) return;

  const isLight = motionLevel === 'balanced' || intensity === 'soft';
  const count = isLight ? 36 : intensity === 'grand' ? 78 : 54;

  try {
    confetti({
      particleCount: count,
      spread: isLight ? 52 : 70,
      startVelocity: isLight ? 24 : 32,
      decay: 0.91,
      gravity: 0.72,
      ticks: 140,
      scalar: 0.82,
      colors: EASTERN_PALETTE,
      origin,
      disableForReducedMotion: true,
    });
  } catch {
    /* ignore canvas errors */
  }
}

export function hapticTap(pattern = 14) {
  try {
    if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
      navigator.vibrate(pattern);
    }
  } catch {
    /* ignore */
  }
}
