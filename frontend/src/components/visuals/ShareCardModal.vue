<script setup>
import { ref, onMounted, watch, nextTick } from 'vue';
import { charColor } from '../../utils/wuxing.js';

const props = defineProps({
  open: { type: Boolean, default: false },
  cardData: { type: Object, default: null },
});
const emit = defineEmits(['close']);

const canvasEl = ref(null);
const previewUrl = ref('');
const posterStyle = ref('ink-gold'); // 'ink-gold' (9:16 Cinema Dark Gold) | 'xuan-jade' (9:16 Classical Paper)

function wrapText(ctx, text, x, y, maxWidth, lineHeight, maxLines = 5) {
  const paragraphs = String(text || '').split('\n');
  let drawn = 0;
  for (const para of paragraphs) {
    const chars = Array.from(para);
    let line = '';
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
      drawn++;
      ctx.fillText(line, x, y);
      y += lineHeight;
      if (drawn >= maxLines) return y;
    }
  }
  return y;
}

function drawPoster() {
  const c = canvasEl.value;
  const d = props.cardData;
  if (!c || !d) return;

  // True 9:16 Social Cinema Ratio (Xiaohongshu / WeChat Moments / Story HD)
  const W = 750;
  const H = 1334;
  c.width = W;
  c.height = H;
  const ctx = c.getContext('2d');
  if (!ctx) return;

  const isDark = posterStyle.value === 'ink-gold';

  if (isDark) {
    const grad = ctx.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, '#0c1615');
    grad.addColorStop(0.45, '#112422');
    grad.addColorStop(1, '#0b1211');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, W, H);

    // Subtle radial celadon & gilt nebula
    const neb1 = ctx.createRadialGradient(W * 0.82, H * 0.16, 10, W * 0.82, H * 0.16, 360);
    neb1.addColorStop(0, 'rgba(207, 169, 98, 0.22)');
    neb1.addColorStop(1, 'transparent');
    ctx.fillStyle = neb1;
    ctx.fillRect(0, 0, W, H);

    const neb2 = ctx.createRadialGradient(W * 0.18, H * 0.72, 10, W * 0.18, H * 0.72, 420);
    neb2.addColorStop(0, 'rgba(59, 176, 164, 0.18)');
    neb2.addColorStop(1, 'transparent');
    ctx.fillStyle = neb2;
    ctx.fillRect(0, 0, W, H);

    // Fine deterministic celestial star dust
    for (let i = 0; i < 65; i++) {
      const sx = ((i * 197 + 43) % (W - 80)) + 40;
      const sy = ((i * 353 + 91) % (H - 120)) + 60;
      const sr = (i % 3 === 0 ? 1.8 : 1.0);
      ctx.fillStyle = i % 4 === 0 ? 'rgba(232, 208, 148, 0.55)' : 'rgba(218, 238, 234, 0.35)';
      ctx.beginPath();
      ctx.arc(sx, sy, sr, 0, Math.PI * 2);
      ctx.fill();
    }
  } else {
    const grad = ctx.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, '#fcfaf5');
    grad.addColorStop(0.55, '#f4f0e6');
    grad.addColorStop(1, '#eae5d8');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, W, H);
  }

  // Concentric decorative celestial astrolabe ring in upper-right corner
  ctx.save();
  ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.14)' : 'rgba(27, 99, 92, 0.08)';
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.arc(W - 90, 210, 175, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([4, 7]);
  ctx.beginPath();
  ctx.arc(W - 90, 210, 140, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();

  // Double gilt/celadon collector frame
  ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.52)' : '#cfc8b6';
  ctx.lineWidth = 2;
  ctx.strokeRect(28, 28, W - 56, H - 56);
  ctx.strokeStyle = isDark ? 'rgba(59, 176, 164, 0.32)' : 'rgba(20, 73, 68, 0.22)';
  ctx.lineWidth = 1;
  ctx.strokeRect(40, 40, W - 80, H - 80);

  // Header brand + date
  ctx.fillStyle = isDark ? '#e8d094' : '#144944';
  ctx.font = '700 22px "Songti SC", "Noto Serif SC", Georgia, serif';
  ctx.fillText('国学命理 · SuanminAgent', 66, 96);

  ctx.fillStyle = isDark ? 'rgba(232, 234, 228, 0.72)' : '#636e69';
  ctx.font = '500 17px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.textAlign = 'right';
  ctx.fillText(d.dateLabel || '', W - 66, 96);
  ctx.textAlign = 'left';

  ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.24)' : '#dfd9cb';
  ctx.beginPath();
  ctx.moveTo(66, 122);
  ctx.lineTo(W - 66, 122);
  ctx.stroke();

  let cursorY = 194;

  // Main Headline (wraps gracefully if long)
  ctx.fillStyle = isDark ? '#f6f2e8' : '#0f3834';
  ctx.font = '700 40px "Songti SC", "Noto Serif SC", Georgia, serif';
  const headlineMaxW = typeof d.score === 'number' ? W - 260 : W - 132;
  cursorY = wrapText(ctx, d.headline || '今日运势日签', 66, cursorY, headlineMaxW, 54, 2);
  cursorY += 8;

  if (d.subtitle) {
    ctx.fillStyle = isDark ? '#6cd4a8' : '#1b635c';
    ctx.font = '500 21px "PingFang SC", "Microsoft YaHei", sans-serif';
    cursorY = wrapText(ctx, d.subtitle, 66, cursorY, headlineMaxW, 32, 2);
    cursorY += 18;
  }

  // Luminous Score Ring (if present)
  if (typeof d.score === 'number') {
    const rx = W - 140;
    const ry = 224;
    ctx.beginPath();
    ctx.arc(rx, ry, 58, 0, Math.PI * 2);
    ctx.strokeStyle = isDark ? 'rgba(255,255,255,0.12)' : '#e4e0d5';
    ctx.lineWidth = 10;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(rx, ry, 58, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * d.score) / 100);
    ctx.strokeStyle = isDark ? '#e8d094' : '#1b635c';
    ctx.lineCap = 'round';
    ctx.lineWidth = 10;
    ctx.stroke();

    ctx.fillStyle = isDark ? '#f6f2e8' : '#0f3834';
    ctx.font = '700 34px "PingFang SC", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(`${d.score}`, rx, ry + 8);
    ctx.fillStyle = isDark ? '#9eb2ac' : '#636e69';
    ctx.font = '500 14px "PingFang SC", sans-serif';
    ctx.fillText('能量指数', rx, ry + 32);
    ctx.textAlign = 'left';
  }

  cursorY = Math.max(cursorY, 326);

  // 4 Pillars strip with Wu Xing mineral colors
  if (Array.isArray(d.pillars) && d.pillars.length) {
    const boxW = 140;
    const gap = 19;
    d.pillars.slice(0, 4).forEach((p, idx) => {
      const bx = 66 + idx * (boxW + gap);
      ctx.fillStyle = isDark ? 'rgba(255, 255, 255, 0.05)' : '#ffffff';
      ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.34)' : '#e2dfd4';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(bx, cursorY, boxW, 122, 14);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = isDark ? '#9caea7' : '#87928c';
      ctx.font = '500 16px "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(p.label, bx + boxW / 2, cursorY + 30);

      const gz = String(p.value || '');
      ctx.font = '700 32px "Songti SC", "Noto Serif SC", serif';
      ctx.fillStyle = isDark ? '#e8d094' : charColor(gz[0]);
      ctx.fillText(gz[0] || '—', bx + boxW / 2 - 19, cursorY + 84);
      ctx.fillStyle = isDark ? '#6cd4a8' : charColor(gz[1]);
      ctx.fillText(gz[1] || '', bx + boxW / 2 + 19, cursorY + 84);
    });
    ctx.textAlign = 'left';
    cursorY += 156;
  }

  // Body Quote / Editorial Synthesis Box
  if (d.body) {
    const boxH = d.isQuote ? 210 : 250;
    ctx.fillStyle = isDark ? 'rgba(255, 255, 255, 0.045)' : '#ffffff';
    ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.28)' : '#e4e0d5';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(66, cursorY, W - 132, boxH, 18);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = isDark ? '#f2efe6' : '#1c221f';
    ctx.font = d.isQuote
      ? '700 30px "Songti SC", "Noto Serif SC", Georgia, serif'
      : '400 21px "PingFang SC", "Microsoft YaHei", sans-serif';
    wrapText(ctx, d.body, 94, cursorY + 56, W - 188, d.isQuote ? 44 : 36, d.isQuote ? 4 : 5);
    cursorY += boxH + 38;
  }

  // Bullet Highlights
  if (Array.isArray(d.bullets) && d.bullets.length) {
    ctx.fillStyle = isDark ? '#e8d094' : '#144944';
    ctx.font = '700 21px "PingFang SC", sans-serif';
    ctx.fillText(d.bulletsTitle || '核心指引线索', 66, cursorY);
    cursorY += 38;

    ctx.fillStyle = isDark ? 'rgba(232, 236, 233, 0.88)' : '#3d4743';
    ctx.font = '400 19px "PingFang SC", "Microsoft YaHei", sans-serif';
    for (const b of d.bullets.slice(0, 4)) {
      cursorY = wrapText(ctx, `✦  ${b}`, 66, cursorY, W - 132, 32, 2) + 12;
    }
  }

  // Footer + Traditional Vermilion Seal Stamp
  ctx.strokeStyle = isDark ? 'rgba(207, 169, 98, 0.25)' : '#e0ddd2';
  ctx.beginPath();
  ctx.moveTo(66, H - 152);
  ctx.lineTo(W - 66, H - 152);
  ctx.stroke();

  ctx.fillStyle = isDark ? '#d8c593' : '#144944';
  ctx.font = '600 18px "Songti SC", "Noto Serif SC", serif';
  ctx.fillText('民俗研习笔记', 66, H - 106);

  ctx.fillStyle = isDark ? 'rgba(200, 210, 205, 0.65)' : '#636e69';
  ctx.font = '400 15px "PingFang SC", sans-serif';
  ctx.fillText(d.footerNote || '民俗文化学习与自我反思参考 · 非科学预测', 66, H - 74);

  // Red vermilion collector seal stamp
  ctx.strokeStyle = isDark ? '#d9574c' : '#b83c32';
  ctx.lineWidth = 2.5;
  ctx.strokeRect(W - 134, H - 130, 68, 68);
  ctx.fillStyle = isDark ? '#e0665b' : '#b83c32';
  ctx.font = '700 21px "Songti SC", "Noto Serif SC", serif';
  ctx.textAlign = 'center';
  ctx.fillText('观历', W - 100, H - 99);
  ctx.fillText('参典', W - 100, H - 73);
  ctx.textAlign = 'left';

  previewUrl.value = c.toDataURL('image/png');
}

function downloadPng() {
  if (!previewUrl.value) return;
  const a = document.createElement('a');
  a.href = previewUrl.value;
  a.download = `${props.cardData?.filename || 'suanmin-poster'}-${posterStyle.value}.png`;
  a.click();
}

watch(
  () => [props.open, props.cardData, posterStyle.value],
  () => {
    if (props.open && props.cardData) {
      if (props.cardData.posterTheme && !previewUrl.value) {
        posterStyle.value = props.cardData.posterTheme;
      }
      previewUrl.value = '';
      nextTick(drawPoster);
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
    <div class="share-dialog" role="dialog" aria-label="分享预览" aria-modal="true">
      <div class="share-head">
        <h3>分享预览</h3>
        <button type="button" class="close-btn" aria-label="关闭分享" @click="emit('close')">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
          </svg>
        </button>
      </div>

      <div class="style-switcher">
        <button
          type="button"
          class="ss-pill"
          :class="{ active: posterStyle === 'ink-gold' }"
          @click="posterStyle = 'ink-gold'"
        >
          玄夜鎏金
        </button>
        <button
          type="button"
          class="ss-pill"
          :class="{ active: posterStyle === 'xuan-jade' }"
          @click="posterStyle = 'xuan-jade'"
        >
          宣纸青玉
        </button>
      </div>

      <div class="share-preview-box">
        <canvas ref="canvasEl" style="display: none" />
        <img v-if="previewUrl" :src="previewUrl" alt="分享海报预览" class="share-img" />
      </div>
      <div class="share-foot">
        <span class="share-tip">保存前请核对图片内容，未自动发布。</span>
        <div class="share-btns">
          <button type="button" class="btn-outline" @click="emit('close')">关闭</button>
          <button type="button" class="btn-solid" @click="downloadPng">保存高清 PNG</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.share-scrim {
  position: fixed;
  inset: 0;
  background: rgba(12, 24, 22, 0.56);
  backdrop-filter: blur(5px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 95;
  padding: 16px;
}

.share-dialog {
  width: 100%;
  max-width: 440px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 18px;
  box-shadow: var(--shadow-modal);
  overflow: hidden;
  animation: fade-rise 0.22s var(--ease-spring);
}

.share-head {
  padding: 13px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--border-hairline);
}

.share-head h3 {
  margin: 0;
  font-size: 15.5px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  cursor: pointer;
  display: inline-flex;
  padding: 4px;
  border-radius: 6px;
}

.style-switcher {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 10px 16px;
  background: var(--bg-canvas);
  border-bottom: 1px solid var(--border-hairline);
}

.ss-pill {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-600);
  border-radius: 9px;
  padding: 6px 8px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ss-pill.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.share-preview-box {
  padding: 14px 18px;
  background: var(--bg-subtle);
  display: flex;
  justify-content: center;
  max-height: 58vh;
  overflow-y: auto;
}

.share-img {
  width: auto;
  max-width: 100%;
  max-height: 54vh;
  border-radius: 12px;
  box-shadow: 0 12px 32px rgba(10, 24, 22, 0.22);
}

.share-foot {
  padding: 12px 16px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.share-tip {
  font-size: 11.5px;
  color: var(--ink-500);
  text-align: center;
}

.share-btns {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.btn-solid {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 9px;
  padding: 7px 16px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 9px;
  padding: 7px 14px;
  font-size: 13px;
  cursor: pointer;
}
</style>
