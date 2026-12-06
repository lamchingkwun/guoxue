<script setup>
import { ref } from 'vue';
import { useAgentStore } from '../../stores/agent.js';
import ChineseBirthPicker from '../common/ChineseBirthPicker.vue';
import CityPicker from '../common/CityPicker.vue';

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(['close', 'completed']);

const store = useAgentStore();
const step = ref(1);
const saving = ref(false);
const errorText = ref('');

const form = ref({
  name: '我的命盘',
  relation_tag: '自己',
  gender: 'male',
  calendar: 'solar',
  birth_date: '1998-05-12',
  is_leap_month: false,
  birth_time: '08:30',
  time_unknown: false,
  birth_place: '广州',
});

async function submitProfile() {
  errorText.value = '';
  saving.value = true;
  try {
    const prof = await store.saveAppProfile({
      name: form.value.name.trim() || '我的命盘',
      relation_tag: '自己',
      is_primary: true,
      calendar: form.value.calendar,
      birth_date: form.value.birth_date,
      is_leap_month: form.value.calendar === 'lunar' ? form.value.is_leap_month : false,
      birth_time: form.value.time_unknown ? null : form.value.birth_time,
      gender: form.value.gender,
      birth_place: form.value.birth_place.trim() || null,
    });
    if (prof?.id) {
      await store.activateAppProfile(prof.id);
    }
    emit('completed', prof);
  } catch (err) {
    errorText.value = err.message || '建档失败，请核对日期信息。';
  } finally {
    saving.value = false;
  }
}

function skipOnboarding() {
  try {
    localStorage.setItem('suanmin_onboarding_done_v2', '1');
  } catch {
    /* ignore */
  }
  emit('close');
}
</script>

<template>
  <div v-if="open" class="ob-scrim" @click.self="skipOnboarding">
    <div class="ob-card">
      <div class="ob-top">
        <div class="ob-steps">
          <span :class="{ active: step >= 1 }">1. 称呼</span>
          <span class="sep">·</span>
          <span :class="{ active: step >= 2 }">2. 生辰</span>
          <span class="sep">·</span>
          <span :class="{ active: step >= 3 }">3. 出生地</span>
        </div>
        <button type="button" class="ob-skip-x" @click="skipOnboarding">稍后再说</button>
      </div>

      <!-- Step 1 -->
      <div v-if="step === 1" class="ob-body">
        <h2 class="ob-title">建立你的专属个人命盘</h2>
        <p class="ob-desc">
          档案仅保存在你本机数据库，建档后全站的「今日运势」「全景报告」「大运流年」「黄历避冲」都将为你量身定制。
        </p>

        <div class="ob-field">
          <label>档案称呼</label>
          <input v-model="form.name" class="ob-input" placeholder="如：林清 / 我的命盘" />
        </div>

        <div class="ob-field">
          <label>性别（决定大运顺逆排布）</label>
          <div class="gender-pills">
            <button type="button" :class="{ active: form.gender === 'male' }" @click="form.gender = 'male'">
              男 · 乾造
            </button>
            <button type="button" :class="{ active: form.gender === 'female' }" @click="form.gender = 'female'">
              女 · 坤造
            </button>
          </div>
        </div>

        <div class="ob-footer">
          <button type="button" class="btn-ghost" @click="skipOnboarding">先逛体验命盘</button>
          <button type="button" class="btn-solid" @click="step = 2">下一步：填写生辰</button>
        </div>
      </div>

      <!-- Step 2 -->
      <div v-else-if="step === 2" class="ob-body">
        <h2 class="ob-title">选择出生日期与时辰</h2>
        <p class="ob-desc">支持公历与农历（含闰月），如果不记得精确分钟，可以直接点选十二时辰。</p>

        <ChineseBirthPicker
          v-model:calendar="form.calendar"
          v-model:birth-date="form.birth_date"
          v-model:is-leap-month="form.is_leap_month"
          v-model:birth-time="form.birth_time"
          v-model:time-unknown="form.time_unknown"
          compact
        />

        <div class="ob-footer">
          <button type="button" class="btn-ghost" @click="step = 1">上一步</button>
          <button type="button" class="btn-solid" @click="step = 3">下一步：选择出生地</button>
        </div>
      </div>

      <!-- Step 3 -->
      <div v-else class="ob-body">
        <h2 class="ob-title">选择出生城市</h2>
        <p class="ob-desc">出生城市用于计算经度真太阳时与西洋占星上升星座及十二宫位（可随时修改）。</p>

        <div class="ob-field">
          <label>出生城市</label>
          <CityPicker v-model="form.birth_place" placeholder="搜索或下拉选择出生城市" />
        </div>

        <div v-if="errorText" class="ob-err">{{ errorText }}</div>

        <div class="ob-footer">
          <button type="button" class="btn-ghost" @click="step = 2">上一步</button>
          <button type="button" class="btn-solid" :disabled="saving" @click="submitProfile">
            {{ saving ? '正在排算三盘并保存…' : '完成建档，开启专属日签' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ob-scrim {
  position: fixed;
  inset: 0;
  background: rgba(15, 35, 32, 0.42);
  backdrop-filter: blur(5px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 90;
}

.ob-card {
  width: 100%;
  max-width: 520px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: 20px;
  box-shadow: var(--shadow-modal);
  overflow: visible;
  animation: fade-rise 0.24s var(--ease-spring);
}

.ob-top {
  padding: 14px 22px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--bg-canvas);
  border-radius: 20px 20px 0 0;
}

.ob-steps {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-400);
}

.ob-steps span.active {
  color: var(--jade-900);
  font-weight: 600;
}

.ob-skip-x {
  border: none;
  background: transparent;
  color: var(--ink-400);
  font-size: 12.5px;
  cursor: pointer;
}

.ob-skip-x:hover {
  color: var(--ink-900);
}

.ob-body {
  padding: 24px 24px 22px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ob-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 21px;
  color: var(--jade-950);
}

.ob-desc {
  margin: -8px 0 0;
  font-size: 13.5px;
  color: var(--ink-500);
  line-height: 1.6;
}

.ob-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ob-field label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-700);
}

.ob-input {
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  font-size: 14px;
  color: var(--ink-900);
}

.gender-pills {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.gender-pills button {
  padding: 10px 12px;
  border-radius: 11px;
  border: 1px solid var(--border-strong);
  background: var(--bg-canvas);
  color: var(--ink-700);
  font-size: 13.5px;
  cursor: pointer;
}

.gender-pills button.active {
  background: var(--jade-900);
  border-color: var(--jade-900);
  color: #fff;
  font-weight: 600;
}

.ob-err {
  padding: 9px 12px;
  border-radius: 9px;
  background: var(--red-100);
  color: var(--red-700);
  font-size: 13px;
}

.ob-footer {
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.btn-solid {
  background: var(--jade-900);
  color: #fff;
  border: none;
  border-radius: 10px;
  padding: 9px 18px;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
}

.btn-solid:hover:not(:disabled) {
  background: var(--jade-700);
}

.btn-ghost {
  border: none;
  background: transparent;
  color: var(--ink-500);
  font-size: 13px;
  cursor: pointer;
  padding: 8px 6px;
}

.btn-ghost:hover {
  color: var(--ink-900);
}

@media (max-width: 768px) {
  .ob-scrim {
    padding: 10px;
    align-items: flex-start;
    overflow-y: auto;
  }
  .ob-card {
    margin: 12px 0 80px;
    border-radius: 16px;
  }
  .ob-top,
  .ob-body {
    padding-left: 14px;
    padding-right: 14px;
  }
}
</style>
