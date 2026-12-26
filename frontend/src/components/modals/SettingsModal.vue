<script setup>
import { computed, nextTick, ref, watch } from 'vue';
import { storeToRefs } from 'pinia';
import { translateUI } from '../../utils/language.js';
import { changeAppearance } from '../../utils/appearance.js';
import { useAgentStore } from '../../stores/agent.js';
import FluidToggle from '../vfx/FluidToggle.vue';
import CelestialMotion from '../vfx/CelestialMotion.vue';
import { DIRECT_LLM_PRESETS, clearDirectLlmConfig, hasSavedModel, testDirect } from '../../engine/directLlmClient.js';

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
const editingModel = ref(false);
const savedModel = ref(hasSavedModel());
const defaultModel = computed(() => {
  if (isDirectAiActive.value || providers.value.length !== 1 || store.health?.online_llm_configured === false) return '';
  const name = providers.value[0].model;
  return name === 'offline' ? '' : name;
});
const testing = ref(false);
let testSequence = 0;

watch(directForm, () => {
  testSequence++;
  testing.value = false;
  directSavedTip.value = '';
}, {deep:true, flush:'sync'});

const modelEditor = ref(null);
async function toggleModelEditor() {
  directForm.value = { ...directLlmConfig.value };
  editingModel.value = !editingModel.value;
  if (editingModel.value) {
    await nextTick();
    modelEditor.value?.scrollIntoView({ block:'nearest', behavior:'instant' });
  }
}

function selectDirectPreset(presetKey) {
  const p = DIRECT_LLM_PRESETS[presetKey];
  if (!p || directForm.value.preset === presetKey) return;
  directForm.value.preset = presetKey;
  directForm.value.apiKey = '';
  directForm.value.baseUrl = p.baseUrl;
  directSavedTip.value = '';
  directForm.value.model = p.model;
}

async function checkDirect() {
  const seq = ++testSequence;
  testing.value = true;
  directSavedTip.value = '正在获取模型列表…';
  try {
    const message = await testDirect({ ...directForm.value, enabled:true });
    if (seq === testSequence) directSavedTip.value = message;
  } catch {
    if (seq === testSequence) directSavedTip.value = '未能连接，请检查地址、模型名、权限与跨域设置。';
  } finally {
    if (seq === testSequence) testing.value = false;
  }
}
function forgetDirect() {
  directLlmConfig.value = clearDirectLlmConfig();
  directForm.value = { ...directLlmConfig.value };
  savedModel.value = false;
  editingModel.value = false;
  directSavedTip.value = '已清除配置与密钥';
}
function saveDirectSettings(enabled = true, config = directForm.value) {
  try {
    store.updateDirectLlmConfig({ ...config, enabled });
    directForm.value = { ...directLlmConfig.value };
    savedModel.value = true;
    editingModel.value = false;
    directSavedTip.value = enabled ? '已启用自己的模型' : '已停用，配置已保留';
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
        <p class="dac-desc">切换后会重新加载，两个模式的记录分开保存。</p>
        <a href="./privacy/" target="_blank" rel="noopener">数据与隐私</a>
      </div>
      <div ref="modelEditor" class="field-group direct-ai-card" :class="{ active: editingModel }">
        <div v-if="defaultModel && !editingModel" class="default-model">
          <span>{{ translateUI('默认模型') }}</span>
          <strong dir="auto">{{ defaultModel }}</strong>
        </div>
        <div class="dac-head">
          <button type="button" class="model-entry" :aria-expanded="editingModel"
            :aria-controls="editingModel ? 'own-model-form' : undefined" @click="toggleModelEditor">
            <svg class="model-icon" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true">
              <path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10"/>
            </svg>
            <span>配置自己的模型</span>
            <svg class="model-chevron" viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="m5 8 5 5 5-5"/></svg>
          </button>
          <FluidToggle v-if="savedModel && !editingModel" :model-value="isDirectAiActive"
            aria-label="使用自己的模型" @change="saveDirectSettings($event, directLlmConfig)" />
        </div>
        <span v-if="savedModel && !editingModel" class="saved-model">{{ directLlmConfig.model }}</span>
        <form v-if="editingModel" id="own-model-form" class="dac-body" @submit.prevent="saveDirectSettings()">
          <div class="dac-presets">
            <button
              v-for="(p, pKey) in DIRECT_LLM_PRESETS"
              :key="pKey"
              type="button"
              class="dac-preset-btn"
              :class="{ active: directForm.preset === pKey }"
              :aria-pressed="directForm.preset === pKey"
              @click="selectDirectPreset(pKey)"
            >
              {{ translateUI(p.label) }}
            </button>
          </div>

          <div class="dac-fields">
            <label for="model-url">模型地址</label>
            <input id="model-url" v-model.trim="directForm.baseUrl" type="url" required spellcheck="false"
              @input="directForm.apiKey = ''" autocomplete="off" class="field-input" placeholder="https://example.com/v1" />
            <div class="dac-row-2">
              <div>
                <label for="model-name">模型名称</label>
                <input id="model-name" v-model.trim="directForm.model" class="field-input" required
                  autocomplete="off" spellcheck="false" placeholder="Model ID" />
              </div>
              <div>
                <label for="model-key">API Key</label>
                <input id="model-key" v-model="directForm.apiKey" type="password" class="field-input"
                  autocomplete="off" placeholder="本地模型可留空" />
              </div>
            </div>
            <label class="remember-key"><input type="checkbox" v-model="directForm.remember" /> 在此浏览器长期保存密钥（仅限私人设备）</label>
            <p class="dac-desc">问题、最近对话和排盘摘要会发送到所选模型服务，可能计费。密钥默认只在本标签页保存。</p>
            <div class="dac-actions">
              <button type="button" class="btn-outline sm" :disabled="testing" @click="checkDirect">{{ testing ? '连接中…' : '测试连接' }}</button>
              <button type="submit" class="btn-solid sm">保存并启用</button>
            </div>
          </div>
        </form>
        <p v-if="directSavedTip" role="status" class="dac-desc">{{ translateUI(directSavedTip) }}</p>
        <button v-if="savedModel" type="button" class="model-forget" @click="forgetDirect">清除配置与密钥</button>
      </div>
      <div v-if="!editingModel && !isDirectAiActive && providers.length > 1" class="field-group">
        <label>应用提供的模型</label>
        <div class="pref-option-list">
          <button
            v-for="p in providers"
            :key="p.id"
            type="button"
            class="pref-option-card"
            :class="{ active: activeProviderId === p.id }"
            :aria-pressed="activeProviderId === p.id"
            @click="activeProviderId = p.id"
          >
            <div class="poc-top">
              <strong>{{ p.label || p.model }}</strong>
              <span v-if="activeProviderId === p.id" class="poc-check">当前选用</span>
            </div>
            <span v-if="p.label && p.label !== p.model" class="poc-sub">{{ p.model }}</span>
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
  z-index: 130;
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
  scroll-margin-block: 64px 12px;
  background: var(--bg-subtle);
  border: 1px solid var(--border-hairline);
  border-radius: 13px;
  padding: 4px 14px;
  transition: border-color 0.2s ease;
}

.direct-ai-card.active {
  border-color: var(--jade-700);
  background: var(--jade-50);
  padding-bottom: 14px;
}

.default-model,
.dac-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.default-model {
  min-height: 42px;
  margin-bottom: -6px;
  border-bottom: 1px solid var(--border-hairline);
  font-size: 13px;
  color: var(--ink-700);
}
.default-model span { flex-shrink: 0; }
.default-model strong { color: var(--jade-700); overflow-wrap: anywhere; text-align: end; }

.model-entry,.model-forget{display:flex;align-items:center;border:0;background:none;cursor:pointer;padding:0;color:var(--ink-700)}
.model-entry{flex:1;gap:10px;min-height:44px;font:600 14px var(--font-sans);text-align:left;color:var(--ink-900)}
.model-icon,.model-entry:hover,.model-entry[aria-expanded=true]{color:var(--jade-700)}
.model-chevron{margin-left:auto;transition:transform .2s ease}
.model-entry[aria-expanded=true] .model-chevron{transform:rotate(180deg)}
.saved-model{font-size:13px;color:var(--ink-700);overflow-wrap:anywhere;margin-top:-6px}
.model-forget{font-size:12px;align-self:flex-start;min-height:34px;color:var(--seal)}
.direct-ai-card button:focus-visible,.dac-fields input:focus-visible{outline:2px solid var(--jade-700);outline-offset:2px}
.direct-ai-card > .dac-desc{padding-bottom:6px}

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
  display: grid;
  grid-template-columns:repeat(4,minmax(0,1fr));
  gap: 6px;
}

.dac-preset-btn {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 8px;
  padding: 5px 4px;
  min-height: 37px;
  font-size: 12.5px;
  transition: background-color .16s, border-color .16s;
  cursor: pointer;
}

.dac-preset-btn.active {
  border-color: var(--selected-bg);
  background: var(--selected-bg);
  color: var(--selected-ink);
  font-weight: 600;
}

.dac-fields {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.dac-row-2 {
  display: grid;
  grid-template-columns: minmax(0,1fr) minmax(0,1fr);
  gap: 10px;
}
.dac-row-2 > div {display:grid;gap:6px;min-width:0}
.dac-fields .field-input {min-width:0;min-height:42px;font-size:14px;background:var(--bg-surface)}
.dac-fields .remember-key {display:flex;align-items:center;gap:7px;font-weight:400;min-height:32px;cursor:pointer}
.remember-key input{accent-color:var(--jade-700);width:16px;height:16px;margin:0;flex-shrink:0}

.dac-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 6px;
}
.dac-actions button {min-height:42px;flex:1}
.dac-actions button:disabled {opacity:.6;cursor:wait}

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
  .modal-scrim {padding:10px}
  .pref-modal {padding:14px;gap:14px}
  .pref-modal .drawer-head {top:-14px}
  .direct-ai-card {padding-inline:11px}
  .dac-presets {grid-template-columns:1fr 1fr}
  .dac-fields .field-input {font-size:16px}
  .dac-actions button, .dac-preset-btn {min-height:44px}
  .pref-persona-grid,
  .dac-row-2 {
    grid-template-columns: 1fr;
  }
}
</style>
