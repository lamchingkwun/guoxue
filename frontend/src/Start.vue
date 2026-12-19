<script setup>
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref, shallowRef, watch, nextTick } from 'vue';
import SolarDial from './components/SolarDial.vue';
import MomentField from './components/common/MomentField.vue';
import { calcLocalBaziQuick, calcLocalSolarTerm } from './engine/localBaziEngine.js';
import { languageCodes, elements, elementNames, meanings, readingText, routes } from './utils/reading.js';
import { readSetting, writeSetting, countEvent, motionPreference } from './utils/preferences.js';
import { deviceOnly } from './utils/api.js';
import { searchLocalKb } from './engine/localKbEngine.js';
import SealMark from './components/common/SealMark.vue';
import { changeAppearance } from './utils/appearance.js';
const Share = defineAsyncComponent(() => import('./components/ReadingShare.vue'));
const CelestialMotion = defineAsyncComponent(()=>import('./components/vfx/CelestialMotion.vue'));
const code = ref(languageCodes.find(c => c === readSetting('suanmin_language')) || 'zh-CN');
const i = computed(() => languageCodes.indexOf(code.value));
const t = (...values) => values[i.value];
const app = shallowRef(null);
const inStudio = ref(false);
const birth = ref('');
const time = ref('');
const gender = ref(null);
const genderOptions = computed(() => [
  { value: 'male', label: t('男','男','Male') },
  { value: 'female', label: t('女','女','Female') },
]);
const result = ref(null);
const sources = ref([]);
const slot = ref(null);
const saved = ref('');
const busy = ref(false);
const error = ref('');
const privacy = computed(() => './privacy/' + ['', 'zh-Hant/', 'en/'][i.value]);
const shared = ref(null);
const night = ref(readSetting('suanmin_theme_v1','light') === 'dark');
const selectedTerm = ref(null);
const term = computed(() => selectedTerm.value || calcLocalSolarTerm(validBirthDate(),birth.value ? time.value : ''));
const homeMotion = computed(() => inStudio.value ? null : motionPreference());
const quiet = computed(() => homeMotion.value === 'minimal');
const rich = computed(() => homeMotion.value === 'rich');
watch(homeMotion, level => {
  if (level) document.documentElement.dataset.motion = level;
}, { immediate: true });

function validBirthDate() {
  if (birth.value && birth.value >= '1900-01-01' && birth.value <= '2100-12-31') {
    return new Date(birth.value + 'T12:00:00');
  }
  return new Date();
}
watch([birth,time], () => { selectedTerm.value = null; });
function chooseTerm(n) {
  if (!n) return;
  let next = term.value;
  for (let j = 0; j < Math.abs(n); j++) {
    const dt = new Date((n > 0 ? next.next_term_date : next.current_term_date) + 'T12:00:00');
    if (!Number.isFinite(dt.getTime())) return;
    dt.setDate(dt.getDate() + Math.sign(n));
    next = calcLocalSolarTerm(dt);
  }
  selectedTerm.value = next;
}
function toggleNight() {
  night.value = !night.value;
  const theme = night.value ? 'dark' : 'light';
  writeSetting('suanmin_theme_v1',theme);
  if (storePromise) storePromise.then(store => { store.theme = theme; }).catch(()=>{});
}
function move(e) {
  if (quiet.value || e.pointerType === 'touch') return;
  const el = e.currentTarget;
  const rect = el.getBoundingClientRect();
  const x = (e.clientX - rect.left) / rect.width;
  const y = (e.clientY - rect.top) / rect.height;
  el.style.setProperty('--sun-x', (100*x).toFixed(1) + '%');
  el.style.setProperty('--sun-y', (100*y).toFixed(1) + '%');
  el.style.setProperty('--pull-x', (6*x-3).toFixed(1) + 'px');
  el.style.setProperty('--pull-y', (5*y-2.5).toFixed(1) + 'px');
}
function release(e) {
  for (const k of ['--pull-x','--pull-y']) e.currentTarget.style.removeProperty(k);
}
const names = ['year','month','day','time'];
const labels = [['年柱','月柱','日柱','时柱'],['年柱','月柱','日柱','時柱'],['Year','Month','Day','Hour']];
const objective = computed(() => result.value?.chart.day_master.wuxing || shared.value?.element);
const en = computed(() => elementNames[elements.indexOf(objective.value)]);
const termNames = {惊蛰:'驚蟄',谷雨:'穀雨',处暑:'處暑',小满:'小滿',芒种:'芒種'};
const displayTerm = computed(() => i.value===1 ? termNames[term.value.current_term] || term.value.current_term : term.value.current_term);

const evidenceOpen = ref(false);
const isLocal = deviceOnly();
const deviceError = () => t('加载失败，请检查网络后重试。','載入失敗，請檢查網絡後重試。','Could not load. Check your connection and retry.');
watch([code,inStudio,night], () => {
  writeSetting('suanmin_language', code.value);
  document.documentElement.lang = code.value;
  document.documentElement.dataset.theme = night.value ? 'dark':'light';
}, {immediate:true});
let storePromise;
async function getStudio() {
  if (!storePromise) storePromise = import('./stores/agent.js').then(async ({useAgentStore}) => {
    const store = useAgentStore();
    store.theme = night.value ? 'dark':'light';
    document.documentElement.dataset.theme = store.theme;
    await store.init();
    store.initialized = true;
    return store;
  }).catch(e => { storePromise = null; throw e; });
  return storePromise;
}
async function launch(key) {
  if (!routes.includes(key)) return;
  busy.value = true;
  error.value = '';
  try {
    const mod = await import('./App.vue');
    if (key !== location.hash.slice(1)) return;
    const { useAgentStore } = await import('./stores/agent.js');
    const store = useAgentStore();
    if (key !== location.hash.slice(1)) return;
    store.activeView = key;
    app.value = mod.default;
    inStudio.value = true;
    if (!store.initialized) getStudio().catch(() => {store.storageNotice = '应用服务启动失败。';});
  } catch { error.value = deviceError(); }
  finally { busy.value = false; }
}
let routeToken = 0;
async function route() {
  const token = ++routeToken;
  const key = location.hash.slice(1);
  if (routes.includes(key)) { await launch(key); return; }
  if (inStudio.value) { night.value = document.documentElement.dataset.theme === 'dark'; result.value = null; saved.value = ''; }
  inStudio.value = false;
  shared.value = null;
  error.value = '';
  const card = /^card\/([0-4])\/(day|study)$/.exec(key);
  if (card) shared.value = {element:elements[Number(card[1])],topic:card[2]};
  if (/^share\/[a-zA-Z0-9_-]+$/.test(key)) {
    try {
      const response = await fetch('/api/shares/' + key.slice(6), {cache:'no-store', signal:AbortSignal.timeout(9000)});
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (!elements.includes(data.element)) throw new Error();
      if (token === routeToken) shared.value = data;
    } catch {
      if (token === routeToken) error.value = t('链接已失效或服务暂不可用。','連結已失效或服務暫不可用。','Link unavailable or expired.');
    }
  }
  if (shared.value) result.value = null;
}
onMounted(() => {
  countEvent('visit');
  if (new URLSearchParams(location.search).get('admin') === '1' && !location.hash) history.replaceState(null,'','#admin');
  route();
  window.addEventListener('hashchange', route);
});
onUnmounted(() => window.removeEventListener('hashchange', route));
async function follow() {
  const current = result.value;
  const element = objective.value;
  if (!current && !element) return;
  busy.value = true;
  try {
    const store = await getStudio();
    store.createNewChat({ reuseProfile: false });
    const stem = current?.chart.day_master.gan;
    store.pendingDraft = stem
      ? t('我的日主是' + stem + '，怎么理解它与五行的关系？','我的日主是' + stem + '，怎麼理解它與五行的關係？','How does the day master ' + stem + ' relate to the five elements (五行)?')
      : t('五行中的「' + element + '」对应哪些天干？','五行中的「' + element + '」對應哪些天干？','Which heavenly stems (天干) correspond to ' + element + ' in the five elements (五行)?');
    location.hash = 'chat';
  } catch { error.value = deviceError(); }
  finally { busy.value = false; }
}
function reset() {
  result.value = null;
  shared.value = null;
  saved.value = '';
  error.value = '';

  if (location.hash !== '#start') location.hash = 'start';
  nextTick(() => document.getElementById('birth')?.focus());
}
function calculate(sample = false) {
  error.value = '';
  saved.value = '';
  evidenceOpen.value = false;
  const data = {
    birth_date: sample ? '2000-01-01' : birth.value,
    birth_time: sample ? '12:00' : time.value || null,
    gender: sample ? null : gender.value,
    calendar: 'solar',
  };
  try {
    result.value = {data, sample, chart:calcLocalBaziQuick(data)};
    countEvent(sample ? 'sample':'calculate');
    nextTick(() => { slot.value?.focus({preventScroll:true}); slot.value?.scrollIntoView({block:'nearest'}); });
  } catch {
    error.value = t('请核对日期和时间。','請核對日期和時間。','Check your date and time.');
  }
}
async function viewSources() {
  evidenceOpen.value = !evidenceOpen.value;
  if (!evidenceOpen.value || sources.value.length) return;
  const response = await searchLocalKb({system:'bazi_classics',query:'日主 天干 五行',top_k:2});
  sources.value = response?.chunks || [];
  if (!sources.value.length) error.value = deviceError();
  countEvent('source');
}
async function save() {
  if (busy.value || saved.value) return;
  busy.value = true;
  try {
    const store = await getStudio();
    const data = result.value.data;
    const found = store.appProfiles.find(p => p.calendar === 'solar' && p.birth_date === data.birth_date &&
      (p.birth_time || null) === data.birth_time && (p.gender || null) === data.gender && !p.birth_place);
    const profile = found || await store.saveAppProfile({...data,relation_tag:'自己',
      name: result.value.sample?'示例命盘':t('我的命盘','我的命盤','My chart'),is_primary:store.appProfiles.length===0});
    await store.activateAppProfile(profile.id);
    saved.value = profile.id;
  } catch { error.value = t('未能完成保存，请检查存储空间与服务连接。','未能完成儲存，請檢查空間與服務連線。','Could not save. Check storage and connection.'); }
  finally { busy.value = false; document.documentElement.dataset.theme = night.value ? 'dark':'light'; }
}
</script>
<template>
  <component :is="app" v-if="inStudio && app" />
  <div v-else class="start-page" :class="{ night, quiet }">
    <header class="mast">
      <a class="home" href="#start" @click="reset"><SealMark class="mark" />{{ t('天枢阁','天樞閣','Tianshu Pavilion') }}</a>
      <nav>
        <button class="night-switch" :aria-label="night?t('切换日间模式','切換日間模式','Light mode'):t('切换夜间模式','切換夜間模式','Dark mode')" :aria-pressed="night" @click="changeAppearance($event,toggleNight)">
          <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <g v-if="night"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></g>
            <path v-else d="M20.5 14.6a9 9 0 0 1-11-11.2A9 9 0 1 0 20.5 14.6Z"/>
          </svg>
        </button>
        <select v-model="code" aria-label="Language"><option value="zh-CN">简体</option><option value="zh-Hant">繁體</option><option value="en">English</option></select>
        <a href="#profile">{{ t('我的档案','我的檔案','Records') }}</a>
        <a href="#daily" class="workspace">{{ t('进入工作台','進入工作台','Studios') }} <svg width="15" height="15" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M4 16 16 4M5 4h11v11"/></svg></a>
      </nav>
    </header>
    <main :aria-busy="busy">
      <div class="plate portrait" v-if="!result && !shared" @pointermove="move" @pointerleave="release" @pointercancel="release">
        <CelestialMotion v-if="rich" class="cover-sky" />
        <div class="firmament" aria-hidden="true"><i v-for="n in 13" :key="n" :style="{'--x': (n*37%94+3)+'%','--y': (n*n*11%41+3)+'%', '--wait': -(n%5)*.55+'s'}"/></div>
        <SolarDial class="dial" :term="term.current_term" :night="night" :time="time" :traditional="i===1" :english="i===2" @step="chooseTerm" />
        <div class="term">
          <button @click="chooseTerm(-1)" :aria-label="t('上一个节气','上一個節氣','Previous solar term')"><svg viewBox="0 0 20 20"><path d="M13 4 7 10l6 6"/></svg></button>
          <div :key="term.current_term_date" aria-live="polite"><b>{{ displayTerm }}</b><span>{{ term.current_term_date.slice(5).replace('-',' / ') }}</span></div>
          <button @click="chooseTerm(1)" :aria-label="t('下一个节气','下一個節氣','Next solar term')"><svg viewBox="0 0 20 20"><path d="m7 4 6 6-6 6"/></svg></button>
        </div>
      </div>
      <div v-else class="plate fact" :data-element="objective">
        <CelestialMotion v-if="rich" class="cover-sky" />
        <template v-if="result">
          <div class="stamp">
            <span>{{ result.sample?t('示例','示例','Example'):t('公历','公曆','Gregorian') }} &nbsp; {{ result.chart.solar }} {{ result.data.birth_time }}</span>
            <span v-if="result.data.gender" class="stamp-gender">{{ genderOptions.find(option => option.value === result.data.gender)?.label }}</span>
          </div>
          <div class="pillars">
            <section v-for="(k,n) in names" :key="k" :style="{'--delay':n*55+'ms'}" :class="{focus:n===2}">
              <small>{{ labels[i][n] }}</small>
              <b>{{ result.chart.bazi[k]?.[0] || '—' }}</b><b>{{ result.chart.bazi[k]?.[1] || '—' }}</b>
            </section>
          </div>
          <span>{{ i===2 ? 'Lunar calendar' : t('农历','農曆') }} · {{ result.chart.lunar }}</span>
        </template>
        <template v-else><b class="shared-element">{{ objective }}</b><span>{{ meanings[objective][i] }}</span></template>
      </div>
      <div class="desk entry" v-if="!result && !shared">
        <h1 v-if="i!==2"><em>四柱</em>{{ t('排盘','排盤') }}</h1>
        <h1 v-else>Four <em>Pillars</em></h1>
        <form @submit.prevent="calculate()">
          <div class="fields">
            <div>
              <label for="birth">{{ t('出生日期','出生日期','Birth date') }}</label>
              <MomentField id="birth" v-model="birth" :label="t('出生日期','出生日期','Birth date')" :language="code" required />
            </div>
            <div>
              <label for="birthTime">{{ t('出生时间','出生時間','Time') }} <small>{{ t('选填','選填','Optional') }}</small></label>
              <MomentField id="birthTime" v-model="time" time :label="t('出生时间','出生時間','Time')" :language="code" :zone="t('北京时间','北京時間','UTC+8')" />
            </div>
            <div class="gender-field" role="group" aria-labelledby="gender-label">
              <div class="gender-caption">
                <span id="gender-label">{{ t('性别','性別','Gender') }}</span>
                <small>{{ t('选填','選填','Optional') }}</small>
              </div>
              <div class="gender-options">
                <button v-for="option in genderOptions" :key="option.value" type="button"
                  :aria-pressed="gender === option.value"
                  @click="gender = gender === option.value ? null : option.value">
                  <svg aria-hidden="true" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="m3 8 3.5 3.5L13 5"/></svg>
                  {{ option.label }}
                </button>
              </div>
            </div>
          </div>
          <button class="primary calculate" @pointermove="move" @pointerleave="release" @pointercancel="release" type="submit">
            <span>{{ t('开始排盘','開始排盤','Calculate') }}</span>
            <span class="arrow" aria-hidden="true">
              <svg v-for="n in 2" :key="n" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>
            </span>
          </button>
          <button type="button" class="example" @click="calculate(true)"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 5h14v14H5zM9 5v14m6-14v14m-3-9v4"/></svg>{{ t('先看示例','先看示例','Try an example') }}</button>
        </form>
        <div class="links">
          <a href="#natal"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M19 16A9 9 0 0 1 8 4a9 9 0 1 0 11 12ZM17 3v6m-3-3h6"/></svg>{{ t('农历排盘','農曆排盤','Lunar chart') }}</a>
          <a href="#knowledge"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 6c-3-2-6-2-10-1v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/></svg>{{ t('查典籍','查典籍','Sources') }}</a>
          <a href="#chat"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 17a8 8 0 0 1-2-5.5C2 7 6 3 12 3s10 4 10 8.5S18 20 12 20a12 12 0 0 1-4-.6L3 21ZM8 10h8m-8 4h4"/></svg>{{ t('直接提问','直接提問','Ask') }}</a>
        </div>
      </div>
      <div v-else ref="slot" tabindex="-1" class="desk reading">
        <h1>{{ result?t('日主为','日主為','Day master · ') + result.chart.day_master.gan + ' ' + (i===2?en:objective):meanings[objective][i] }}</h1>
        <p v-if="result">{{ t('日主是日柱的天干。','日主是日柱的天干。','The day master is the first character of the day pillar.') }}</p>
        <p v-if="result && !result.chart.has_time" class="hint">{{ t('未提供时辰。节气交接日的年柱、月柱以中午为参考。','未提供時辰。節氣交接日的年柱、月柱以中午為參考。','Time unknown. Near a solar term, the year and month are estimated at noon.') }}</p>
        <blockquote>{{ readingText(objective,shared?.topic || 'day',i) }}</blockquote>
        <template v-if="result">
          <button type="button" class="source-link" :aria-expanded="evidenceOpen" @click="viewSources">{{ t('查阅依据','查閱依據','View sources') }} {{ evidenceOpen?'−':'+' }}</button>
          <section v-if="evidenceOpen" class="sources">
            <p>{{ t('北京时间，按节气分月，晚子时按当日计算。','北京時間，按節氣分月，晚子時按當日計算。','China Standard Time. Months follow solar terms. The day changes at midnight.') }}</p>
            <details v-for="c of sources" :key="c.chunk_id"><summary>{{ c.book }} · {{ c.chapter }}</summary><p>{{ c.excerpt }}</p><code>{{ c.source_file }}</code></details>
          </section>
          <div class="actions">
            <button class="primary" @pointermove="move" @pointerleave="release" :disabled="busy || Boolean(saved)" @click="save">{{ saved?t('已存档','已存檔','Saved'):isLocal?t('保存到本机','儲存至本機','Save locally'):t('保存到应用服务','儲存到應用服務','Save to server') }}</button>
            <Share :element="objective" :language="code" />
            <button class="example" @click="reset" :disabled="busy">{{ t('重排','重排','Reset') }}</button>
          </div>
          <div class="links"><a v-if="saved" href="#profile">{{ t('查看档案','查看檔案','Records') }}</a><button type="button" class="source-link" :disabled="busy" @click="follow">{{ t('继续提问','繼續提問','Ask a question') }} ›</button></div>
        </template>
        <div v-else class="actions">
          <button class="primary" :disabled="busy" @click="reset">{{ t('排我的四柱','排我的四柱','Calculate my chart') }} →</button>
          <button class="source-link" :disabled="busy" @click="follow">{{ t('继续提问','繼續提問','Ask a question') }} ›</button>
        </div>
      </div>
      <div v-if="busy || error" role="status" class="notice">{{ error || t('正在加载…','正在載入…','Loading…') }}</div>
    </main>
    <footer>
      <span>{{ t('仅供文化学习与自我反思','僅供文化學習與自我反思','For cultural study and reflection') }}</span>
      <a :href="privacy">{{ t('数据与隐私','資料與隱私','Privacy') }}</a>
      <a href="./guides/">{{ t('使用指南','使用指南','Guides') }}</a>
      <a href="https://github.com/lamchingkwun/guoxue" target="_blank" rel="noopener">GitHub ↗</a>
    </footer>
  </div>
</template>
<style scoped src="./styles/start.css"></style>
