<script setup>
import { ref, computed, watch } from 'vue';

const props = defineProps({
  calendar: { type: String, default: 'solar' },
  birthDate: { type: String, default: '1998-05-12' },
  isLeapMonth: { type: Boolean, default: false },
  birthTime: { type: String, default: '08:30' },
  timeUnknown: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
});

const emit = defineEmits([
  'update:calendar',
  'update:birthDate',
  'update:isLeapMonth',
  'update:birthTime',
  'update:timeUnknown',
]);

const LUNAR_MONTHS = ['正月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '冬月', '腊月'];
const LUNAR_DAYS = [
  '初一', '初二', '初三', '初四', '初五', '初六', '初七', '初八', '初九', '初十',
  '十一', '十二', '十三', '十四', '十五', '十六', '十七', '十八', '十九', '二十',
  '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八', '廿九', '三十',
];

const SHICHEN = [
  { key: '子', label: '子时', range: '23–01', time: '00:30' },
  { key: '丑', label: '丑时', range: '01–03', time: '02:00' },
  { key: '寅', label: '寅时', range: '03–05', time: '04:00' },
  { key: '卯', label: '卯时', range: '05–07', time: '06:00' },
  { key: '辰', label: '辰时', range: '07–09', time: '08:00' },
  { key: '巳', label: '巳时', range: '09–11', time: '10:00' },
  { key: '午', label: '午时', range: '11–13', time: '12:00' },
  { key: '未', label: '未时', range: '13–15', time: '14:00' },
  { key: '申', label: '申时', range: '15–17', time: '16:00' },
  { key: '酉', label: '酉时', range: '17–19', time: '18:00' },
  { key: '戌', label: '戌时', range: '19–21', time: '20:00' },
  { key: '亥', label: '亥时', range: '21–23', time: '22:00' },
];

const YEARS = Array.from({ length:201 }, (_, i) => 2100 - i);
const HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
const MINUTES = Array.from({ length: 60 }, (_, i) => String(i).padStart(2, '0'));

const showShichenGrid = ref(false);

const parsedDate = computed(() => {
  const m = String(props.birthDate || '1998-05-12').match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  return {
    y: m ? Number(m[1]) : 1998,
    m: m ? Number(m[2]) : 5,
    d: m ? Number(m[3]) : 12,
  };
});

const maxDays = computed(() => {
  if (props.calendar === 'lunar') return 30;
  return new Date(parsedDate.value.y, parsedDate.value.m, 0).getDate();
});

const parsedTime = computed(() => {
  const m = String(props.birthTime || '08:30').match(/^(\d{1,2}):(\d{1,2})$/);
  return {
    h: m ? String(Number(m[1])).padStart(2, '0') : '08',
    min: m ? String(Number(m[2])).padStart(2, '0') : '30',
  };
});

const activeShichenKey = computed(() => {
  if (props.timeUnknown) return '';
  const h = Number(parsedTime.value.h);
  if (h === 23 || h === 0) return '子';
  const idx = Math.floor((h + 1) / 2);
  return SHICHEN[idx]?.key || '';
});

function emitDate(y, m, d) {
  const clampedD = Math.min(d, props.calendar === 'lunar' ? 30 : new Date(y, m, 0).getDate());
  emit('update:birthDate', `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(clampedD).padStart(2, '0')}`);
}

function onYearChange(e) {
  emitDate(Number(e.target.value), parsedDate.value.m, parsedDate.value.d);
}

function onMonthChange(e) {
  emitDate(parsedDate.value.y, Number(e.target.value), parsedDate.value.d);
}

function onDayChange(e) {
  emitDate(parsedDate.value.y, parsedDate.value.m, Number(e.target.value));
}

function onHourChange(e) {
  emit('update:birthTime', `${e.target.value}:${parsedTime.value.min}`);
}

function onMinChange(e) {
  emit('update:birthTime', `${parsedTime.value.h}:${e.target.value}`);
}

function pickShichen(sc) {
  emit('update:timeUnknown', false);
  emit('update:birthTime', sc.time);
  showShichenGrid.value = false;
}

watch(
  () => props.calendar,
  (cal) => {
    if (cal === 'solar' && props.isLeapMonth) emit('update:isLeapMonth', false);
  },
);
</script>

<template>
  <div class="cbp-root" :class="{ compact }">
    <!-- Date Row -->
    <div class="cbp-row">
      <div class="cbp-block">
        <div class="cbp-label-row">
          <label>历法与出生日期</label>
          <div class="cal-mini-seg">
            <button
              type="button"
              :class="{ active: calendar === 'solar' }"
              :aria-pressed="calendar === 'solar'"
              @click="emit('update:calendar', 'solar')"
            >
              公历
            </button>
            <button
              type="button"
              :class="{ active: calendar === 'lunar' }"
              :aria-pressed="calendar === 'lunar'"
              @click="emit('update:calendar', 'lunar')"
            >
              农历
            </button>
          </div>
        </div>
        <div class="date-selects">
          <select aria-label="出生年份" :value="parsedDate.y" class="cbp-sel" @change="onYearChange">
            <option v-for="yr in YEARS" :key="yr" :value="yr">{{ yr }}年</option>
          </select>
          <select aria-label="出生月份" :value="parsedDate.m" class="cbp-sel" @change="onMonthChange">
            <option v-for="mo in 12" :key="mo" :value="mo">
              {{ calendar === 'lunar' ? LUNAR_MONTHS[mo - 1] : `${mo}月` }}
            </option>
          </select>
          <select aria-label="出生日" :value="parsedDate.d" class="cbp-sel" @change="onDayChange">
            <option v-for="da in maxDays" :key="da" :value="da">
              {{ calendar === 'lunar' ? LUNAR_DAYS[da - 1] : `${da}日` }}
            </option>
          </select>
          <label v-if="calendar === 'lunar'" class="leap-chk">
            <input
              :checked="isLeapMonth"
              type="checkbox"
              @change="emit('update:isLeapMonth', $event.target.checked)"
            />
            <span>闰月</span>
          </label>
        </div>
      </div>

      <!-- Time + 12-Shichen Quick Grid -->
      <div class="cbp-block">
        <div class="cbp-label-row">
          <label>出生时刻 / 十二时辰</label>
          <div class="time-right-tools">
            <button
              type="button"
              class="shichen-btn"
              :aria-expanded="showShichenGrid"
              :class="{ active: showShichenGrid }"
              @click="showShichenGrid = !showShichenGrid"
            >
              {{ activeShichenKey ? `${activeShichenKey}时` : '选时辰' }}
              <svg viewBox="0 0 20 20" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M5 7.5l5 5 5-5" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
            <label class="leap-chk">
              <input
                :checked="timeUnknown"
                type="checkbox"
                @change="emit('update:timeUnknown', $event.target.checked)"
              />
              <span>未知</span>
            </label>
          </div>
        </div>
        <div class="time-selects">
          <select aria-label="出生小时" :value="parsedTime.h" class="cbp-sel" :disabled="timeUnknown" @change="onHourChange">
            <option v-for="hr in HOURS" :key="hr" :value="hr">{{ hr }} 时</option>
          </select>
          <span class="time-sep">:</span>
          <select aria-label="出生分钟" :value="parsedTime.min" class="cbp-sel" :disabled="timeUnknown" @change="onMinChange">
            <option v-for="mn in MINUTES" :key="mn" :value="mn">{{ mn }} 分</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Expandable 12-Shichen Visual Grid -->
    <div v-if="showShichenGrid" class="shichen-drawer">
      <button
        v-for="sc in SHICHEN"
        :key="sc.key"
        type="button"
        class="sc-pill"
        :aria-pressed="activeShichenKey === sc.key"
        :class="{ active: activeShichenKey === sc.key }"
        @click="pickShichen(sc)"
      >
        <strong>{{ sc.label }}</strong>
        <span>{{ sc.range }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.cbp-root {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cbp-row {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 12px;
}

.cbp-root.compact .cbp-row {
  grid-template-columns: 1fr;
}

.cbp-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.cbp-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.cbp-label-row label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-500);
}

.cal-mini-seg {
  display: inline-flex;
  background: var(--bg-subtle);
  padding: 2px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
}

.cal-mini-seg button {
  border: none;
  background: transparent;
  padding: 2px 9px;
  border-radius: 5px;
  font-size: 11.5px;
  color: var(--ink-500);
  cursor: pointer;
}

.cal-mini-seg button.active, .sc-pill.active {
  background: var(--selected-bg);
  color: var(--selected-ink);
  font-weight: 600;
}

.date-selects,
.time-selects {
  display: flex;
  align-items: center;
  gap: 6px;
}

.cbp-sel {
  flex: 1;
  min-width: 0;
  padding: 7px 8px;
  border-radius: 8px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-900);
  font-size: 13px;
  cursor: pointer;
}

.cbp-sel:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.time-sep {
  color: var(--ink-400);
  font-weight: 700;
}

.time-right-tools {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.shichen-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: 1px solid var(--border-strong);
  background: var(--bg-subtle);
  color: var(--jade-700);
  border-radius: 999px;
  padding: 2px 9px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.shichen-btn.active,
.shichen-btn:hover {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.leap-chk {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--ink-700);
  white-space: nowrap;
  cursor: pointer;
}

.shichen-drawer {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 6px;
  padding: 10px;
  border-radius: 11px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  animation: fade-rise 0.16s var(--ease-spring);
}

.sc-pill {
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  border-radius: 8px;
  padding: 6px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  cursor: pointer;
  transition: all 0.13s ease;
}

.sc-pill strong {
  font-size: 12.5px;
  color: var(--ink-900);
}

.sc-pill span {
  font-size: 10.5px;
  color: var(--ink-400);
}

.sc-pill:hover:not(.active) {
  background: var(--jade-50);
  border-color: var(--jade-700);
}

.sc-pill.active strong, .sc-pill.active span {
  color: inherit;
}

@media (max-width: 720px) {
  .cbp-sel, .leap-chk { min-height: 44px; }
  .cbp-row {
    grid-template-columns: 1fr;
  }
  .shichen-drawer {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
</style>
