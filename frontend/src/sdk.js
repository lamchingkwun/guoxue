// Source entry for Node ESM and browser bundlers. No Vue, storage or network initialization.
import { calcLocalAlmanac, calcLocalBaziQuick } from './engine/localBaziEngine.js';
export { resolveLines as liuyao } from './engine/liuyao.js';
export { createSearch } from './engine/localKbEngine.js';

function validate(date, time, lunar) {
  if (typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(date))
    throw new RangeError('Expected YYYY-MM-DD.');
  const [y,m,d]=date.split('-').map(Number);
  if (y<1900 || y>2100 || m<1 || m>12 || d<1 || d>(lunar?30:new Date(Date.UTC(y,m,0)).getUTCDate()))
    throw new RangeError('Invalid date or year outside 1900–2100.');
  if (time!=null && (typeof time!=='string' || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)))
    throw new RangeError('Expected HH:MM.');
}

export function bazi(date, time=null, {calendar='solar', leap=false, late_zi='same_day'}={}) {
  if (!['solar','lunar'].includes(calendar) || !['next_day','same_day'].includes(late_zi) ||
      typeof leap!=='boolean' || (calendar==='solar' && leap))
    throw new RangeError('Invalid calendar, leap flag or late_zi mode.');
  validate(date,time,calendar==='lunar');
  return calcLocalBaziQuick({birth_date:date,birth_time:time,calendar,is_leap_month:leap,late_zi_mode:late_zi,gender:null});
}

export function almanac(date, time=null) {
  validate(date,time,false);
  return calcLocalAlmanac({target_date:date,target_time:time}).almanac;
}
