<script setup>
import { ref, onMounted, watch } from 'vue';
import { charColor } from '../../utils/wuxing.js';

const props = defineProps({
  open: { type: Boolean, default: false },
  cardData: { type: Object, default: null },
});
const emit = defineEmits(['close']);

const canvasEl = ref(null);
const previewUrl = ref('');

function wrapText(ctx, text, x, y, maxWidth, lineHeight, maxLines = 4) {
  const chars = Array.from(String(text || ''));
  let line = '';
  let drawn = 0;
  for (let i = 0; i < chars.length; i++) {
    const test = line + chars[i];
    if (ctx.measureText(test).width > maxWidth && line) {
      drawn++;
      if (drawn >= maxLines) {
        ctx.fillText(line.slice(0, -1) + '…', x, y);
        return y + lineHeight;
      }
      ctx.fillText(line, x, y);
      line = chars[i];
      y += lineHeight;
    } else {
      line = test;
    }
  }
  if (line) {
    ctx.fillText(line, x, y);
    y += lineHeight;
  }
  return y;
}

function drawPoster() {
  const c = canvasEl.value;
  const d = props.cardData;
  if (!c || !d) return;
  const W = 780;
  const H = 1040;
  c.width = W;
  c.height = H;
  const ctx = c.getContext('2d');
  if (!ctx) return;

  // Warm Xuan-paper gradient backdrop
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, '#fbf9f4');
  grad.addColorStop(0.55, '#f4f1e8');
  grad.addColorStop(1, '#ece9de');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Outer editorial frame
  ctx.strokeStyle = '#d4d0c3';
  ctx.lineWidth = 2;
  ctx.strokeRect(28, 28, W - 56, H - 56);
  ctx.strokeStyle = 'rgba(20, 73, 68, 0.22)';
  ctx.lineWidth = 1;
  ctx.strokeRect(38, 38, W - 76, H - 76);

  // Header brand + date
  ctx.fillStyle = '#144944';
  ctx.font = '600 22px "Songti SC", "Noto Serif SC", Georgia, serif';
  ctx.fillText('国学命理 · 观历参典', 68, 94);

  ctx.fillStyle = '#636e69';
  ctx.font = '500 18px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.textAlign = 'right';
  ctx.fillText(d.dateLabel || '', W - 68, 94);
  ctx.textAlign = 'left';

  // Horizontal divider
  ctx.strokeStyle = '#e0ddd2';
  ctx.beginPath();
  ctx.moveTo(68, 118);
  ctx.lineTo(W - 68, 118);
  ctx.stroke();

  let cursorY = 178;

  // Main Headline
  ctx.fillStyle = '#0f3834';
  ctx.font = '700 40px "Songti SC", "Noto Serif SC", Georgia, serif';
  ctx.fillText(d.headline || '今日运势日签', 68, cursorY);
  cursorY += 42;

  if (d.subtitle) {
    ctx.fillStyle = '#1b635c';
    ctx.font = '500 22px "PingFang SC", "Microsoft YaHei", sans-serif';
    ctx.fillText(d.subtitle, 68, cursorY);
    cursorY += 44;
  }

  // Score Ring (if present)
  if (typeof d.score === 'number') {
    const rx = W - 150;
    const ry = 212;
    ctx.beginPath();
    ctx.arc(rx, ry, 54, 0, Math.PI * 2);
    ctx.strokeStyle = '#e4e0d5';
    ctx.lineWidth = 10;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(rx, ry, 54, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * d.score) / 100);
    ctx.strokeStyle = '#1b635c';
    ctx.lineCap = 'round';
    ctx.lineWidth = 10;
    ctx.stroke();

    ctx.fillStyle = '#0f3834';
    ctx.font = '700 32px "PingFang SC", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(`${d.score}`, rx, ry + 8);
    ctx.fillStyle = '#636e69';
    ctx.font = '500 14px "PingFang SC", sans-serif';
    ctx.fillText('能量分', rx, ry + 30);
    ctx.textAlign = 'left';
  }

  // Optional 4 Pillars strip with Wu Xing colors
  if (Array.isArray(d.pillars) && d.pillars.length) {
    cursorY += 12;
    const boxW = 144;
    const gap = 22;
    d.pillars.slice(0, 4).forEach((p, idx) => {
      const bx = 68 + idx * (boxW + gap);
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#e2dfd4';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(bx, cursorY, boxW, 118, 14);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = '#87928c';
      ctx.font = '500 16px "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(p.label, bx + boxW / 2, cursorY + 28);

      const gz = String(p.value || '');
      ctx.font = '700 30px "Songti SC", "Noto Serif SC", serif';
      ctx.fillStyle = charColor(gz[0]);
      ctx.fillText(gz[0] || '—', bx + boxW / 2 - 18, cursorY + 80);
      ctx.fillStyle = charColor(gz[1]);
      ctx.fillText(gz[1] || '', bx + boxW / 2 + 18, cursorY + 80);
    });
    ctx.textAlign = 'left';
    cursorY += 154;
  }

  // Body Quote / Summary Box
  if (d.body) {
    ctx.fillStyle = '#ffffff';
    ctx.strokeStyle = '#e4e0d5';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(68, cursorY, W - 136, 170, 16);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#1c221f';
    ctx.font = d.isQuote
      ? '700 28px "Songti SC", "Noto Serif SC", Georgia, serif'
      : '400 21px "PingFang SC", "Microsoft YaHei", sans-serif';
    wrapText(ctx, d.body, 96, cursorY + 52, W - 192, 36, 4);
    cursorY += 200;
  }

  // Bullet Highlights
  if (Array.isArray(d.bullets) && d.bullets.length) {
    ctx.fillStyle = '#144944';
    ctx.font = '600 20px "PingFang SC", sans-serif';
    ctx.fillText(d.bulletsTitle || '今日指引', 68, cursorY);
    cursorY += 34;

    ctx.fillStyle = '#3d4743';
    ctx.font = '400 19px "PingFang SC", "Microsoft YaHei", sans-serif';
    for (const b of d.bullets.slice(0, 4)) {
      cursorY = wrapText(ctx, `· ${b}`, 68, cursorY, W - 136, 30, 2) + 8;
    }
  }

  // Footer + Traditional Seal Stamp
  ctx.strokeStyle = '#e0ddd2';
  ctx.beginPath();
  ctx.moveTo(68, H - 132);
  ctx.lineTo(W - 68, H - 132);
  ctx.stroke();

  ctx.fillStyle = '#636e69';
  ctx.font = '400 16px "PingFang SC", sans-serif';
  ctx.fillText(d.footerNote || '民俗文化学习与自我反思参考 · 非科学预测', 68, H - 82);

  // Red vermilion seal stamp
  ctx.strokeStyle = '#b83c32';
  ctx.lineWidth = 2.5;
  ctx.strokeRect(W - 136, H - 114, 64, 64);
  ctx.fillStyle = '#b83c32';
  ctx.font = '700 20px "Songti SC", "Noto Serif SC", serif';
  ctx.textAlign = 'center';
  ctx.fillText('观历', W - 104, H - 86);
  ctx.fillText('参典', W - 104, H - 62);
  ctx.textAlign = 'left';

  previewUrl.value = c.toDataURL('image/png');
}

function downloadPng() {
  if (!previewUrl.value) return;
  const a = document.createElement('a');
  a.href = previewUrl.value;
  a.download = `${props.cardData?.filename || 'suanmin-card'}.png`;
  a.click();
}

watch(
  () => [props.open, props.cardData],
  () => {
    if (props.open && props.cardData) {
      setTimeout(drawPoster, 30);
    }
  },
  { deep: true },
);

onMounted(() => {
  if (props.open && props.cardData) drawPoster();
});
</script>

<template>
  <div v-if="open" class="share-scrim" @click.self="emit('close')">
    <div class="share-dialog">
      <div class="share-head">
        <h3>生成分享长图</h3>
        <button type="button" class="close-btn" @click="emit('close')">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
          </svg>
        </button>
      </div>
      <div class="share-preview-box">
        <canvas ref="canvasEl" style="display: none" />
        <img v-if="previewUrl" :src="previewUrl" alt="分享海报预览" class="poster-img" />
      </div>
      <div class="share-actions">
        <button type="button" class="btn-outline" @click="emit('close')">关闭</button>
        <button type="button" class="btn-solid" @click="downloadPng">下载高清长图 (.png)</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.share-scrim {
  position: fixed;
  inset: 0;
  background: rgba(15, 35, 32, 0.42);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 80;
}

.share-dialog {
  width: 100%;
  max-width: 440px;
  background: var(--bg-surface);
  border-radius: 18px;
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-modal);
  overflow: hidden;
  animation: fade-rise 0.2s var(--ease-spring);
}

.share-head {
  padding: 14px 18px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.share-head h3 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  color: var(--ink-900);
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  cursor: pointer;
  padding: 4px;
  border-radius: 8px;
}

.close-btn:hover {
  background: var(--bg-hover);
}

.share-preview-box {
  padding: 16px;
  background: var(--bg-canvas);
  display: flex;
  justify-content: center;
  max-height: 68vh;
  overflow-y: auto;
}

.poster-img {
  width: 100%;
  max-width: 360px;
  border-radius: 12px;
  box-shadow: 0 10px 28px rgba(15, 56, 52, 0.12);
}

.share-actions {
  padding: 14px 18px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.btn-solid {
  background: var(--jade-900);
  color: #fff;
  border: none;
  border-radius: 10px;
  padding: 8px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid:hover {
  background: var(--jade-700);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--ink-700);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 8px 14px;
  font-size: 13px;
  cursor: pointer;
}
</style>
