<script setup>
import { computed, nextTick, onDeactivated, ref, watch } from 'vue';
import { localDate } from '../../utils/preferences.js';
import { formatMoment, isoDay, monthLength } from '../../utils/moment.js';

const props = defineProps({
  id: {type:String, required:true},
  modelValue: String,
  label: {type:String, required:true},
  time: Boolean,
  required: Boolean,
  min: {type:String, default:'1900-01-01'},
  max: {type:String, default:'2100-12-31'},
  language: String,
  zone: String,
});
const emit=defineEmits(['update:modelValue']);
const lang=computed(()=>props.language || document.documentElement.lang);
const t=(cn,tw,en)=>lang.value==='en'?en:lang.value==='zh-Hant'?tw:cn;
const field=ref(null);
const sheet=ref(null);
const editor=ref(null);
const hours=ref(null);
const minutes=ref(null);
const expanded=ref(false);
const typed=ref(props.modelValue || '');
const draft=ref('');
const warning=ref('');
const today=ref('');
const view=ref('day');
const year=ref(2000);
const month=ref(1);
const cursor=ref(1);
const hour=ref(12);
const minute=ref(0);
const pad=n=>String(n).padStart(2,'0');
const format=value=>formatMoment(value,props.time,props.min,props.max);
const timeText=computed(()=>pad(hour.value)+':'+pad(minute.value));
const days=computed(()=>monthLength(year.value,month.value));
const start=computed(()=>(new Date(Date.UTC(year.value,month.value-1,1)).getUTCDay()+6)%7);
const yearBase=ref(0);
const firstYear=computed(()=>Number(props.min.slice(0,4)));
const lastYear=computed(()=>Number(props.max.slice(0,4)));
const dayName=d=>isoDay(year.value,month.value,d);
const monthName=n=>lang.value==='en' ? 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[n-1] : n+'月';
const week=computed(()=>lang.value==='en'?['Mo','Tu','We','Th','Fr','Sa','Su']:[...'一二三四五六日']);
const dayLabel=computed(()=>t('年月日','年月日','YYYY-MM-DD'));
const allowPrevious=computed(()=>view.value==='year' ? yearBase.value>firstYear.value : year.value>firstYear.value || (view.value==='day' && month.value>1));
const allowNext=computed(()=>view.value==='year' ? yearBase.value+15<lastYear.value : year.value<lastYear.value || (view.value==='day' && month.value<12));
const invalidText=()=>props.time?t('请填写有效时间','請填寫有效時間','Use HH:MM'):t('请核对日期','請核對日期','Check the date')+' · '+firstYear.value+'–'+lastYear.value;

watch(()=>props.modelValue,v=>{
  if(field.value===document.activeElement && format(typed.value)===v) return;
  typed.value=v || '';
  field.value?.setCustomValidity('');
});
function input(e) {
  typed.value=e.target.value;
  const value=format(typed.value);
  const valid=value!==null || !typed.value;
  field.value.setCustomValidity(valid?'':invalidText());
  if (valid && value!==props.modelValue) emit('update:modelValue',value || '');
}
function normalize() {
  const value=format(typed.value);
  if(value) typed.value=value;
}
function commit(value) {
  typed.value=value;
  field.value.setCustomValidity('');
  if (value!==props.modelValue) emit('update:modelValue',value);
  close();
}
function close() {
  sheet.value?.close();
  expanded.value=false;
}
onDeactivated(close);
function setCalendar(value) {
  [year.value,month.value,cursor.value]=value.split('-').map(Number);
  yearBase.value=Math.floor((year.value-firstYear.value)/16)*16+firstYear.value;
}
function syncWheels() {
  for(const [box,n] of [[hours.value,hour.value],[minutes.value,minute.value]]){
    if(box) box.scrollTop=n*box.firstElementChild.offsetHeight;
  }
}
async function open() {
  if(expanded.value || !field.value || field.value.form?.querySelector('[aria-expanded="true"].moment-input')) return;
  const current=format(typed.value);
  today.value=localDate();
  warning.value=typed.value && !current?invalidText():'';
  view.value='day';
  if(props.time) {
    [hour.value,minute.value]=(current || '12:00').split(':').map(Number);
  } else {
    const fallback=today.value<props.min?props.min:today.value>props.max?props.max:today.value;
    setCalendar(current || fallback);
  }
  draft.value=typed.value || (props.time?timeText.value:'');
  expanded.value=true;
  await nextTick();
  if(!expanded.value || !sheet.value?.isConnected) return;
  sheet.value.showModal();
  if(props.time) syncWheels();
  // Touch users should see the picker before a virtual keyboard.
  if(matchMedia('(pointer:fine)').matches) {
    editor.value.focus({preventScroll:true});
    editor.value.select();
  } else if(!props.time) focusDay();
  else hours.value.focus({preventScroll:true});
}
function editDraft(e) {
  draft.value=e.target.value;
  warning.value='';
  const val=format(draft.value);
  if(!val) return;
  if(props.time){
    [hour.value,minute.value]=val.split(':').map(Number);
    syncWheels();
  }else{
    setCalendar(val);
    view.value='day';
  }
}
function accept(){
  const value=format(draft.value);
  if(!value) { warning.value=invalidText();editor.value.focus();return; }
  commit(value);
}
function focusDay(){
  nextTick(()=>sheet.value?.querySelector('.day[tabindex="0"]')?.focus({preventScroll:true}));
}
function changePage(delta){
  if(delta<0?!allowPrevious.value:!allowNext.value) return;
  if(view.value==='year'){ yearBase.value+=delta*16; return; }
  if(view.value==='month') year.value+=delta;
  else {
    const dt=new Date(Date.UTC(year.value,month.value-1+delta,1));
    year.value=dt.getUTCFullYear();
    month.value=dt.getUTCMonth()+1;
  }
  cursor.value=Math.min(cursor.value,days.value);
  draft.value=dayName(cursor.value);
  warning.value='';
}
function keyboardDay(e){
  const offset={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[e.key];
  if(!offset && !['PageDown','PageUp','Home','End'].includes(e.key)) return;
  e.preventDefault();
  if(offset) {
    const dt=new Date(Date.UTC(year.value,month.value-1,cursor.value+offset)).toISOString().slice(0,10);
    if(dt>=props.min && dt<=props.max) setCalendar(dt);
  } else if (e.key==='Home') cursor.value=1;
  else if (e.key==='End') cursor.value=days.value;
  else changePage(e.key==='PageUp'?-1:1);
  focusDay();
}
function selectYear(n) {
  year.value=n;
  cursor.value=Math.min(cursor.value,days.value);
  draft.value=dayName(cursor.value);
  warning.value='';
  view.value='month';
}
function selectMonth(n) {
  month.value=n;
  cursor.value=Math.min(cursor.value,days.value);
  draft.value=dayName(cursor.value);
  warning.value='';
  view.value='day';
  focusDay();
}
function setWheel(isHour,n,scroll=true) {
  const target=isHour?hour:minute;
  const max=isHour?23:59;
  const next=Math.max(0,Math.min(max,n));
  if(!scroll && next===target.value) return;
  target.value=next;
  warning.value='';
  draft.value=timeText.value;
  if(scroll) syncWheels();
}
function onWheelScroll(e,isHour) {
  const el=e.currentTarget;
  if(el.firstElementChild.offsetHeight) setWheel(isHour,Math.round(el.scrollTop/el.firstElementChild.offsetHeight),false);
}
function wheelKeys(e,isHour) {
  if(e.key==='Enter') {e.preventDefault();accept();return;}
  const offset={ArrowUp:-1,ArrowDown:1,PageUp:-5,PageDown:5,Home:-60,End:60}[e.key];
  if(offset) { e.preventDefault();setWheel(isHour,(isHour?hour.value:minute.value)+offset); }
}
</script>

<template>
  <div class="moment-field" :class="{ 'is-time':time }">
    <input ref="field" :id="id" class="moment-input" type="text" autocomplete="off" inputmode="numeric"
      :value="typed" :placeholder="time?'-- : --':t('年 / 月 / 日','年 / 月 / 日','YYYY-MM-DD')"
      :required="required" :aria-label="label" aria-haspopup="dialog" :aria-expanded="expanded" :aria-controls="id+'-sheet'"
      @input="input" @blur="normalize" @click="open" @keydown.down.prevent="open" @keydown.space.prevent="open"
      @pointerdown="e=>{if(e.pointerType==='touch') e.preventDefault()}"
      @invalid.prevent="open" />
    <svg class="moment-glyph" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">
      <g v-if="time"><circle cx="12" cy="12" r="9"/><path d="M12 6.5V12l4 2.5"/></g>
      <g v-else><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7.5 3v4m9-4v4M3 10h18M8 15h2m4 0h2"/></g>
    </svg>
    <Teleport to="body">
      <dialog v-if="expanded" ref="sheet" :id="id+'-sheet'" class="moment-sheet" :aria-label="label"
        @cancel.prevent="close" @click.self="close">
        <div class="moment-body">
          <div class="moment-head">
            <strong>{{ label }}</strong>
            <span v-if="zone">{{ zone }}</span>
            <button class="moment-x" type="button" autofocus :aria-label="t('关闭','關閉','Close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="m5 5 10 10m0-10L5 15"/></svg>
            </button>
          </div>
          <div class="moment-entry">
            <input ref="editor" type="text" inputmode="numeric" :value="draft" autocomplete="off"
              :aria-label="time?'HH:MM':dayLabel" :aria-invalid="!!warning" :placeholder="time?'HH:MM':'YYYY-MM-DD'"
              @focus="$event.target.select()" @input="editDraft" @keydown.enter.prevent.stop="accept" />
            <button type="button" class="apply" @click="accept">{{ t('确定','確定','Done') }}
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m2 8 4 4 8-8"/></svg>
            </button>
          </div>
          <p v-if="warning" role="alert">{{ warning }}</p>
          <template v-if="!time">
            <div class="date-nav">
              <button type="button" class="arrow-btn" :disabled="!allowPrevious" :aria-label="t('上一页','上一頁','Previous')" @click="changePage(-1)">‹</button>
              <button v-if="view==='year'" type="button" class="period" @click="view='day'">{{ yearBase }} – {{ Math.min(lastYear,yearBase+15) }}</button>
              <div v-else>
                <button class="year-btn" type="button" :aria-label="t('选择年份','選擇年份','Choose year')+' '+year" @click="view='year'; yearBase=firstYear+16*Math.floor((year-firstYear)/16)">{{ year }}{{ t('年','年','') }}</button>
                <button class="month-btn" type="button" :aria-label="t('选择月份','選擇月份','Choose month')+' '+monthName(month)" @click="view=view==='month'?'day':'month'">{{ monthName(month) }}</button>
              </div>
              <button type="button" class="arrow-btn" :disabled="!allowNext" :aria-label="t('下一页','下一頁','Next')" @click="changePage(1)">›</button>
            </div>
            <div v-if="view==='year'" class="period-grid">
              <button v-for="y in 16" :key="y" type="button" :disabled="yearBase+y-1>lastYear" :aria-pressed="year===yearBase+y-1" @click="selectYear(yearBase+y-1)">{{ yearBase+y-1 }}</button>
            </div>
            <div v-else-if="view==='month'" class="period-grid">
              <button v-for="m in 12" :key="m" type="button" :aria-pressed="month===m" @click="selectMonth(m)">{{ monthName(m) }}</button>
            </div>
            <div v-else class="date-grid" @keydown="keyboardDay">
              <span v-for="name in week" :key="name">{{ name }}</span>
              <button v-for="d in days" :key="d" type="button" class="day" :style="d===1?{gridColumnStart:start+1}:null"
                :aria-label="dayName(d)" :disabled="dayName(d)<min || dayName(d)>max"
                :aria-pressed="format(draft)===dayName(d)" :aria-current="today===dayName(d)?'date':undefined"
                :tabindex="cursor===d?0:-1" @focus="cursor=d" @click="commit(dayName(d))">{{ d }}</button>
            </div>
          </template>
          <div v-else class="clock-body">
            <svg aria-hidden="true" viewBox="-80 -80 160 160" class="clock">
              <circle r="74" stroke="currentColor" opacity=".26" fill="none"/>
              <path v-for="n in 60" :key="n" :transform="'rotate('+6*n+')'" :d="n%5 ? 'M0 -71v3':'M0 -71v8'" stroke="currentColor" :stroke-width="n%5?1:2" :opacity="n%5?.45:1"/>
              <g text-anchor="middle" fill="currentColor" font-size="12"><text y="-47">12</text><text x="53" y="4">3</text><text y="56">6</text><text x="-53" y="4">9</text></g>
              <path :transform="'rotate('+(hour*30+minute/2)+')'" d="M0 5V-37" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>
              <path :transform="'rotate('+(minute*6)+')'" d="M0 8V-55" stroke="var(--seal)" stroke-width="2.5" stroke-linecap="round"/>
              <circle r="4" fill="var(--seal)"/>
            </svg>
            <div class="time-wheels">
              <div ref="hours" class="wheel" role="spinbutton" tabindex="0" :aria-label="t('小时','小時','Hour')" aria-valuemin="0" aria-valuemax="23" :aria-valuenow="hour"
                @scroll.passive="onWheelScroll($event,true)" @keydown="wheelKeys($event,true)">
                <span v-for="n in 24" :key="n" :class="{chosen:n-1===hour}" @click="setWheel(true,n-1)">{{ pad(n-1) }}</span>
              </div>
              <b aria-hidden="true">:</b>
              <div ref="minutes" class="wheel" role="spinbutton" tabindex="0" :aria-label="t('分钟','分鐘','Minute')" aria-valuemin="0" aria-valuemax="59" :aria-valuenow="minute"
                @scroll.passive="onWheelScroll($event,false)" @keydown="wheelKeys($event,false)">
                <span v-for="n in 60" :key="n" :class="{chosen:n-1===minute}" @click="setWheel(false,n-1)">{{ pad(n-1) }}</span>
              </div>
            </div>
          </div>
          <div class="moment-foot" v-if="!required || !time">
            <button v-if="!required" type="button" @click="commit('')">{{ time?t('时间不详','時間不詳','Unknown time'):t('清除','清除','Clear') }}</button>
            <button v-if="!time && today>=min && today<=max" type="button" @click="commit(today)">{{ t('今天','今天','Today') }}</button>
            <button v-if="!time && view!=='day'" class="back" type="button" @click="view='day'">{{ t('返回日历','返回日曆','Calendar') }}</button>
          </div>
        </div>
      </dialog>
    </Teleport>
  </div>
</template>
<style scoped src="./moment.css"></style>
