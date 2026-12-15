<script setup>
import { ref, onBeforeUnmount, watch, nextTick } from 'vue';
import { burstGoldDust, hapticTap } from '../../utils/vfx/celebrate.js';
import { playGuqinPluck } from '../../utils/vfx/soundscape.js';

const props = defineProps({
  revealed: { type: Boolean, default: false },
  blindBox: { type: Object, required: true },
  dateKey: { type: String, default: '' },
  motionLevel: { type: String, default: 'rich' },
});

const emit = defineEmits(['revealed', 'open-wallpaper']);

const canvasEl = ref(null);
const localRevealed = ref(props.revealed);
const scratching = ref(false);
let ctx = null;
let strokeCount = 0;

function paintGoldFoil() {
  const c = canvasEl.value;
  if (!c || localRevealed.value) return;
  const rect = c.getBoundingClientRect();
  const w = Math.max(220, Math.round(rect.width || 360));
  const h = Math.max(124, Math.round(rect.height || 148));
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  c.width = w * dpr;
  c.height = h * dpr;
  ctx = c.getContext('2d');
  if (!ctx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.globalCompositeOperation = 'source-over';

  // Brushed 24K Gilt Gold Foil gradient
  const grad = ctx.createLinearGradient(0, 0, w, h);
  grad.addColorStop(0, '#a67d30');
  grad.addColorStop(0.28, '#dfbe70');
  grad.addColorStop(0.52, '#f2dc9b');
  grad.addColorStop(0.76, '#c89e49');
  grad.addColorStop(1, '#9d742a');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  // Fine brushed metallic shimmer lines
  ctx.strokeStyle = 'rgba(255, 248, 224, 0.16)';
  ctx.lineWidth = 1;
  for (let i = -h; i < w + h; i += 9) {
    ctx.beginPath();
    ctx.moveTo(i, 0);
    ctx.lineTo(i - h * 0.55, h);
    ctx.stroke();
  }

  // Subtle decorative border frame
  ctx.strokeStyle = 'rgba(72, 48, 12, 0.28)';
  ctx.lineWidth = 1.2;
  ctx.strokeRect(8, 8, w - 16, h - 16);

  // Embossed Chinese prompt typography
  ctx.fillStyle = 'rgba(48, 32, 8, 0.84)';
  ctx.font = '700 15px "Songti SC", "Noto Serif SC", serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('划开金箔', w / 2, h / 2 - 11);

  ctx.fillStyle = 'rgba(64, 44, 12, 0.72)';
  ctx.font = '500 11.5px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.fillText('方位 · 五行色 · 时辰', w / 2, h / 2 + 14);
}

function scratchAt(clientX, clientY) {
  const c = canvasEl.value;
  if (!c || !ctx || localRevealed.value) return;
  const rect = c.getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;

  ctx.globalCompositeOperation = 'destination-out';
  const r = 24;
  const g = ctx.createRadialGradient(x, y, 2, x, y, r);
  g.addColorStop(0, 'rgba(0,0,0,1)');
  g.addColorStop(0.7, 'rgba(0,0,0,0.92)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();

  strokeCount += 1;
  if (strokeCount % 10 === 0) {
    checkCoverage();
  }
}

function checkCoverage() {
  const c = canvasEl.value;
  if (!c || !ctx || localRevealed.value) return;
  try {
    const img = ctx.getImageData(0, 0, c.width, c.height).data;
    let cleared = 0;
    let total = 0;
    const stride = 24;
    for (let i = 3; i < img.length; i += 4 * stride) {
      total += 1;
      if (img[i] < 80) cleared += 1;
    }
    if (total > 0 && cleared / total >= 0.36) {
      finishReveal();
    }
  } catch {
    /* ignore */
  }
}

function finishReveal() {
  if (localRevealed.value) return;
  localRevealed.value = true;
  scratching.value = false;
  playGuqinPluck(4);
  hapticTap(14);
  burstGoldDust({
    motionLevel: props.motionLevel,
    intensity: 'soft',
    origin: { x: 0.35, y: 0.68 },
  });
  emit('revealed');
}

function onPointerDown(e) {
  if (localRevealed.value) return;
  scratching.value = true;
  e.currentTarget?.setPointerCapture?.(e.pointerId);
  scratchAt(e.clientX, e.clientY);
}

function onPointerMove(e) {
  if (!scratching.value || localRevealed.value) return;
  scratchAt(e.clientX, e.clientY);
}

function onPointerUp() {
  if (!scratching.value) return;
  scratching.value = false;
  checkCoverage();
}

watch(
  () => [props.revealed, props.dateKey],
  async ([rev]) => {
    localRevealed.value = Boolean(rev);
    strokeCount = 0;
    if (!localRevealed.value) {
      await nextTick();
      paintGoldFoil();
    }
  },
);

let resizeObserver;
watch(canvasEl, (canvas) => {
  resizeObserver?.disconnect();
  if (!canvas) return;
  paintGoldFoil();
  if(typeof ResizeObserver!=='undefined'){
    resizeObserver=new ResizeObserver(()=>{
      if(!scratching.value && !strokeCount && canvas.clientWidth) paintGoldFoil();
    });
    resizeObserver.observe(canvas);
  }
}, {flush:'post'});
onBeforeUnmount(()=>resizeObserver?.disconnect());
</script>

<template>
  <section class="scratch-shell">
    <div class="sc-head">
      <div class="sc-title-row">
        <strong>今日金箔签</strong>
      </div>
      <button v-if="!localRevealed" type="button" class="sc-quick-btn" @click="finishReveal">
        一键揭开
      </button>
      <button v-else type="button" class="sc-quick-btn" @click="emit('open-wallpaper')">
        开运色卡 →
      </button>
    </div>

    <div class="sc-stage">
      <!-- Underlying Revealed Content -->
      <div class="sc-prize" :class="{ revealed: localRevealed }">
        <div class="sc-prize-row">
          <div class="sc-chip">
            <span class="sc-chip-lbl">喜财方位</span>
            <strong>{{ blindBox.directions }}</strong>
          </div>
          <div class="sc-chip clickable" @click="emit('open-wallpaper')">
            <span class="sc-chip-lbl">开运五行色</span>
            <strong class="sc-color-val">
              <i class="sc-dot" :style="{ background: blindBox.colorHex }" />
              {{ blindBox.colorName }}
            </strong>
          </div>
          <div class="sc-chip">
            <span class="sc-chip-lbl">黄道吉时</span>
            <strong>{{ blindBox.auspiciousHours }}</strong>
          </div>
        </div>
        <div class="sc-pitfall">
          <span class="sc-pf-tag">提醒</span>
          <span>{{ blindBox.pitfall }}</span>
        </div>
      </div>

      <!-- Interactive Metallic Gold Foil Overlay -->
      <canvas
        v-if="!localRevealed"
        ref="canvasEl"
        class="sc-foil-canvas"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerUp"
      />
    </div>
  </section>
</template>

<style scoped>
.scratch-shell {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 16px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.sc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sc-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  color: var(--jade-950);
}

.sc-badge {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(207, 169, 98, 0.22);
  color: var(--amber-700);
}

.sc-quick-btn {
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  padding: 2px 4px;
}

.sc-quick-btn:hover {
  text-decoration: underline;
}

.sc-stage {
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  min-height: 134px;
  border: 1px solid var(--tint-bazi-border);
  background: var(--tint-bazi-bg);
}

.sc-prize {
  padding: 12px 13px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sc-prize-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.sc-chip {
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 7px 9px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sc-chip.clickable {
  cursor: pointer;
}

.sc-chip-lbl {
  font-size: 10.5px;
  color: var(--ink-500);
}

.sc-chip strong {
  font-size: 12px;
  line-height: 1.38;
  color: var(--jade-950);
  word-break: break-word;
}

.sc-color-val {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.sc-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.35);
}

.sc-pitfall {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-700);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 10px;
  padding: 8px 10px;
}

.sc-pf-tag {
  flex-shrink: 0;
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--amber-100);
  color: var(--amber-700);
  margin-top: 1px;
}

.sc-foil-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  touch-action: none;
  display: block;
}

@media (max-width: 640px) {
  .sc-prize-row {
    grid-template-columns: 1fr;
  }
}
</style>
