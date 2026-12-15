<script setup>
import { ref, watch } from 'vue';
import { storeToRefs } from 'pinia';
import { translateUI } from '../../utils/language.js';
import { changeAppearance } from '../../utils/appearance.js';
import { useAgentStore } from '../../stores/agent.js';
import FluidToggle from '../vfx/FluidToggle.vue';
import CelestialMotion from '../vfx/CelestialMotion.vue';
import { DIRECT_LLM_PRESETS, clearDirectLlmConfig, testDirect } from '../../engine/directLlmClient.js';

const props = defineProps({
  open: { type: Boolean, default: false },
  personaOptions: { type: Array, default: () => [] },
  apiBaseInput: { type: String, default: '' },
  providerStatus: { type: String, default: '' },
  initialShowAdvanced: { type: Boolean, default: false },
});

const emit = defineEmits([
  'close',
  'update:apiBaseInput',
  'save-api-base',
  'launch-tour',
  'open-cmd-palette',
  'open-admin',
]);

const store = useAgentStore();
const {
  providers,
  activeProviderId,
  persona,
  theme,
  motionLevel,
  skipDailySeal,
  soundEnabled,
  cursorVfxEnabled,
  directLlmConfig,
  isDirectAiActive,
} = storeToRefs(store);

const showAdvancedConn = ref(props.initialShowAdvanced);
const directForm = ref({ ...directLlmConfig.value });
const directSavedTip = ref('');

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      directForm.value = { ...directLlmConfig.value };
      directSavedTip.value = '';
    }
  },
);

function selectDirectPreset(presetKey) {
  const p = DIRECT_LLM_PRESETS[presetKey];
  if (!p) return;
  directForm.value.preset = presetKey;
  directForm.value.apiKey = '';
  directForm.value.baseUrl = p.baseUrl;
  directSavedTip.value = '';
  if (p.model) directForm.value.model = p.model;
}

async function checkDirect() {
  directSavedTip.value = '正在获取模型列表…';
  try { directSavedTip.value = await testDirect(directForm.value); }
  catch { directSavedTip.value = '未能连接，请检查地址、模型名、权限与跨域设置。'; }
}
function forgetDirect() {
  directLlmConfig.value = clearDirectLlmConfig();
  directForm.value = directLlmConfig.value;
  directForm.value = { ...directForm.value };
  directSavedTip.value = '已移除直连配置。';
}
function saveDirectSettings() {
  try {
    store.updateDirectLlmConfig(directForm.value);
    directSavedTip.value = isDirectAiActive.value ? '已保存，后续问题将发往所选端点。' : '已关闭直连。';
  } catch (e) { directSavedTip.value = e.message; }
}
function toggleStorage() {
  store.changeStorageMode(!store.deviceMode);
  if (store.storageNotice) directSavedTip.value = store.storageNotice;
}
</script>

<template>
  <div v-if="open" class="modal-scrim" @click.self="emit('close')">
    <div class="modal-box pref-modal" role="dialog" aria-modal="true" aria-label="偏好与模型设置">
      <div class="drawer-head">
        <h3>偏好与模型设置</h3>
        <button class="close-btn" aria-label="关闭设置" @click="emit('close')">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M6 6l12 12M18 6L6 18" stroke-linecap="round" />
          </svg>
        </button>
      </div>

      <div class="field-group">
        <FluidToggle :model-value="store.deviceMode" label="仅在此设备保存" @change="toggleStorage" />
        <p class="dac-desc">切换后会重新加载，两个模式的记录分开保存。模型直连不受影响。</p>
        <a href="./privacy/" target="_blank" rel="noopener">数据与隐私</a>
      </div>
      <!-- Flagship Zero-Backend Direct Browser BYOK / Local Ollama Panel -->
      <div class="field-group direct-ai-card" :class="{ active: directForm.enabled }">
        <div class="dac-head">
          <div>

            <label>浏览器直连 AI</label>
          </div>
          <FluidToggle
            v-model="directForm.enabled"
            aria-label="浏览器直连 AI"
            @change="(v) => { if (!v) saveDirectSettings() }"
          />
        </div>
        <p class="dac-desc">
          问题、最近对话和排盘摘要会发送到所选模型服务，可能计费。密钥默认只在本标签页保存。
        </p>

        <div v-if="directForm.enabled" class="dac-body">
          <div class="dac-presets">
            <button
              v-for="(p, pKey) in DIRECT_LLM_PRESETS"
              :key="pKey"
              type="button"
              class="dac-preset-btn"
              :class="{ active: directForm.preset === pKey }"
              @click="selectDirectPreset(pKey)"
            >
              {{ p.label }}
            </button>
          </div>

          <div class="dac-fields">
            <input
              v-model="directForm.baseUrl" aria-label="模型地址" @input="directForm.apiKey = ''"
              class="field-input"
              placeholder="API Base URL（如 https://api.deepseek.com/v1 或 http://localhost:11434/v1）"
            />
            <div class="dac-row-2">
              <input
                v-model="directForm.model" aria-label="模型名称"
                class="field-input"
                placeholder="模型名（如 deepseek-chat / qwen2.5:14b）"
              />
              <input
                v-model="directForm.apiKey" aria-label="直连密钥"
                type="password"
                class="field-input"
                autocomplete="off"
                placeholder="API Key（本地 Ollama 可留空）"
              />
            </div>
            <label><input type="checkbox" v-model="directForm.remember" /> 在此浏览器长期保存密钥（仅限私人设备）</label>
            <div class="dac-actions">
              <button type="button" class="btn-outline sm" @click="checkDirect">测试连接</button>
              <button type="button" class="btn-solid sm" @click="saveDirectSettings">保存直连配置</button>
              <span v-if="isDirectAiActive" class="dac-ok-pill">直连已启用</span>
            </div>

          </div>
        </div>
      </div>

      <button type="button" class="btn-outline sm" @click="forgetDirect">清除直连配置与密钥</button>
      <p v-if="directSavedTip" role="status">{{ directSavedTip }}</p>
      <div v-if="!isDirectAiActive && providers.length" class="field-group">
        <label>选用云端 AI 推理档位</label>
        <div class="pref-option-list">
          <button
            v-for="p in providers"
            :key="p.id"
            type="button"
            class="pref-option-card"
            :class="{ active: activeProviderId === p.id }"
            @click="activeProviderId = p.id"
          >
            <div class="poc-top">
              <strong>{{ p.label || p.model }}</strong>
              <span v-if="activeProviderId === p.id" class="poc-check">当前选用</span>
            </div>
            <span class="poc-sub">模型引擎：{{ p.model }}</span>
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>默认解读语气</label>
        <div class="pref-persona-grid">
          <button
            v-for="opt in personaOptions"
            :key="opt.key"
            type="button"
            class="pref-persona-btn"
            :class="{ active: persona === opt.key }"
            @click="persona = opt.key"
          >
            <strong>{{ opt.label }}</strong>
            <span>{{ opt.tip }}</span>
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>外观</label>
        <div class="pref-theme-row swatches">
          <button
            type="button"
            class="pref-theme-btn"
            :class="{ active: theme === 'light' }"
            :aria-pressed="theme === 'light'"
            @click="theme !== 'light' && changeAppearance($event,store.toggleTheme)"
          >
            <span class="scape day" aria-hidden="true"></span>日间
          </button>
          <button
            type="button"
            class="pref-theme-btn"
            :class="{ active: theme === 'dark' }"
            :aria-pressed="theme === 'dark'"
            @click="theme !== 'dark' && changeAppearance($event,store.toggleTheme)"
          >
            <span class="scape night" aria-hidden="true"></span>玄夜
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>动效</label>
        <div class="pref-motion-row">
          <button
            v-for="ml in [
              { key: 'rich', label: '丰富', sub: '星轨与流光' },
              { key: 'balanced', label: '标准', sub: '轻量过渡' },
              { key: 'minimal', label: '减少动效', sub: '静态显示' },
            ]"
            :key="ml.key"
            type="button"
            class="pref-motion-btn"
            :class="{ active: motionLevel === ml.key }"
            :aria-pressed="motionLevel === ml.key"
            @click="motionLevel = ml.key"
          >
            <span class="motion-sample" :class="ml.key" aria-hidden="true">
              <CelestialMotion v-if="ml.key==='rich' && motionLevel==='rich'" preview />
              <svg viewBox="0 0 136 58" fill="none" stroke="currentColor">
                <path v-if="ml.key!=='minimal'" d="M5 45Q64 -12 131 45" stroke-width=".75" stroke-dasharray="1.5 3" opacity=".7" />
                <g class="sample-sun">
                  <circle cx="68" cy="22" r="6" fill="currentColor" />
                  <g v-if="ml.key==='balanced'" stroke="none" fill="currentColor">
                    <circle cx="54" cy="23" r="4" opacity=".47"/>
                    <circle cx="43" cy="25" r="2.6" opacity=".28"/>
                  </g>
                  <g v-if="ml.key==='rich'" class="sample-orbits">
                    <ellipse cx="68" cy="22" rx="20" ry="10" transform="rotate(28 68 22)"/>
                    <ellipse cx="68" cy="22" rx="20" ry="10" transform="rotate(-28 68 22)"/>
                    <circle cx="86" cy="31" r="2.3" fill="currentColor" />
                  </g>
                </g>
              </svg>
            </span>
            <strong>{{ translateUI(ml.label) }}</strong>
            <span>{{ translateUI(ml.sub) }}</span>
          </button>
        </div>
      </div>

      <div class="field-group">
        <label>声音与交互</label>
        <div class="pref-fluid-list">
          <div class="pref-fluid-row">
            <FluidToggle
              :model-value="!skipDailySeal"
              label="日签启封动画"
              desc="可在日签指南中重播"
              @change="store.toggleSkipDailySeal()"
            />
          </div>
          <div class="pref-fluid-row">
            <FluidToggle
              :model-value="soundEnabled"
              label="交互音效"
              @change="store.toggleSound()"
            />
          </div>
          <div class="pref-fluid-row">
            <FluidToggle
              :model-value="cursorVfxEnabled"
              label="指针星光"
              @change="store.toggleCursorVfx()"
            />
          </div>
        </div>
        <div class="pref-theme-row" style="margin-top: 10px">
          <button type="button" class="pref-theme-btn" @click="emit('launch-tour')">
            启动聚光灯功能导览 →
          </button>
          <button
            type="button"
            class="pref-theme-btn"
            @click="emit('close'); emit('open-cmd-palette')"
          >
            打开天枢指令台（⌘K）→
          </button>
        </div>
      </div>

      <div class="adv-conn-wrap">
        <button type="button" class="adv-toggle" @click="showAdvancedConn = !showAdvancedConn">
          <span>{{ showAdvancedConn ? '收起高级连接设置 ▴' : '高级连接设置（远程后端地址）▾' }}</span>
        </button>
        <div v-if="showAdvancedConn" class="field-group" style="margin-top: 8px">
          <div style="display: flex; gap: 6px">
            <input
              :value="apiBaseInput" aria-label="应用服务地址"
              class="field-input"
              style="flex: 1"
              placeholder="同源部署留空；远程静态前端可填 https://你的后端域名"
              @input="emit('update:apiBaseInput', $event.target.value)"
            />
            <button type="button" class="btn-outline sm" @click="emit('save-api-base')">应用</button>
          </div>
          <div v-if="providerStatus" class="status-note" style="margin-top: 6px">{{ providerStatus }}</div>
        </div>
      </div>

      <div class="pref-footer">
        <button
          type="button"
          v-if="!store.deviceMode" class="admin-secret-link"
          title="需管理员口令验证（快捷键 Ctrl+Shift+A 或访问 ?admin=1）"
          @click="emit('open-admin')"
        >
          管理后台 · 供应商与运维 →
        </button>
        <button class="btn-solid" @click="emit('close')">完成</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-scrim {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(10, 14, 15, 0.56);
  backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
}

.pref-modal {
  width: min(560px, 100%);
  max-height: 88vh;
  overflow-y: auto;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 18px;
  padding: 20px 22px;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.drawer-head h3 {
  margin: 0;
  font-size: 17px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.close-btn {
  border: none;
  background: transparent;
  color: var(--ink-500);
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.close-btn:hover {
  background: var(--bg-subtle);
  color: var(--ink-900);
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.field-group label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink-700);
}

.direct-ai-card {
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 13px;
  padding: 13px 14px;
  transition: border-color 0.2s ease;
}

.direct-ai-card.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.dac-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.dac-badge {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
}

.dac-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-500);
}

.dac-body {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 4px;
}

.dac-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.dac-preset-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 8px;
  padding: 4px 9px;
  font-size: 11.5px;
  cursor: pointer;
}

.dac-preset-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.dac-fields {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.dac-row-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 7px;
}

.dac-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.dac-ok-pill {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade-700);
}

.field-input {
  border: 1px solid var(--border-strong);
  border-radius: 9px;
  padding: 8px 11px;
  font-size: 12.5px;
  background: var(--bg-canvas);
  color: var(--ink-900);
  width: 100%;
  box-sizing: border-box;
}

.pref-option-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.pref-option-card {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 11px;
  padding: 10px 12px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pref-option-card.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.poc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--ink-900);
}

.poc-check {
  font-size: 11px;
  font-weight: 700;
  color: var(--jade-700);
}

.poc-sub {
  font-size: 11.5px;
  color: var(--ink-500);
}

.pref-persona-grid,
.pref-motion-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.pref-persona-btn,
.pref-motion-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  border-radius: 10px;
  padding: 9px 10px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pref-persona-btn strong,
.pref-motion-btn strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.pref-persona-btn span,
.pref-motion-btn span {
  font-size: 11px;
  line-height: 1.4;
  color: var(--ink-500);
}

.pref-persona-btn.active,
.pref-motion-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
}

.pref-theme-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.pref-theme-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-700);
  border-radius: 10px;
  padding: 9px 12px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.pref-theme-btn.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
  color: var(--jade-950);
}

.pref-modal a {color:var(--jade-700);text-underline-offset:3px}
.swatches .pref-theme-btn{display:flex;align-items:center;gap:10px;padding:5px;font-size:14px}
.swatches .scape{width:46%;height:52px;border-radius:7px;background-size:cover;background-position:50% 60%}
.scape.day{background-image:url('../../art/ridges.webp')}
.scape.night{background-image:url('../../art/ridges-night.webp')}
.swatches .active::after{content:'';width:8px;height:4px;transform:rotate(-45deg);border:solid currentColor;border-width:0 0 2px 2px}
.pref-modal :is(.pref-theme-btn,.pref-persona-btn,.pref-motion-btn,.pref-option-card){transition:background-color .15s,box-shadow .15s,transform .18s}
.pref-modal :is(.pref-theme-btn,.pref-persona-btn,.pref-motion-btn,.pref-option-card):hover{border-color:var(--jade-700)}
.pref-modal :is(.pref-theme-btn,.pref-persona-btn,.pref-motion-btn,.pref-option-card):active{transform:scale(.98)}
.pref-modal .drawer-head{position:sticky;top:-20px;padding:9px 0;z-index:2;background:var(--bg-surface);border-bottom:1px solid var(--border-hairline)}

.pref-fluid-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pref-fluid-row {
  padding: 8px 11px;
  border-radius: 10px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
}

.adv-conn-wrap {
  border-top: 1px dashed var(--border-hairline);
  padding-top: 10px;
}

.adv-toggle {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 12px;
  cursor: pointer;
  padding: 0;
}

.status-note {
  font-size: 12px;
  color: var(--jade-700);
  line-height: 1.5;
}

.pref-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

.admin-secret-link {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12px;
  cursor: pointer;
}

.admin-secret-link:hover {
  color: var(--jade-700);
}

.btn-solid {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 10px;
  padding: 8px 18px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid.sm {
  padding: 6px 13px;
  font-size: 12px;
}

.btn-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 9px;
  padding: 6px 12px;
  font-size: 12px;
  cursor: pointer;
}

.pref-motion-row .pref-motion-btn{padding:5px 5px 10px;align-items:center;gap:4px;min-width:0}
.pref-motion-row .motion-sample{position:relative;display:block;width:100%;overflow:hidden;border-radius:7px;background:linear-gradient(#04152e99,transparent),var(--ridges) center 45%/cover;color:#ffdf9e;margin-bottom:4px}
.motion-sample>svg{width:100%;height:clamp(44px,11vw,64px);display:block;position:relative}
.pref-motion-row .pref-motion-btn.active{box-shadow:0 0 0 1px var(--jade-700)}
.pref-motion-row .pref-motion-btn strong{font-size:14px}
.pref-motion-row .pref-motion-btn>span:last-child{font-size:12px;text-align:center}
.sample-orbits{transform-origin:68px 22px}
@media(prefers-reduced-motion:no-preference){
  .active .sample-orbits{animation:spin-slow 6s linear infinite}
  .active .balanced .sample-sun{animation:preview-glide .55s var(--ease-spring)}
  @keyframes preview-glide{from{transform:translate(-30px,9px);opacity:.4}}
}
@media (max-width: 600px) {
  .pref-persona-grid,
  .dac-row-2 {
    grid-template-columns: 1fr;
  }
}
</style>
