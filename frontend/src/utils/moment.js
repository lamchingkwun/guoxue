const pad=n=>String(n).padStart(2,'0');
export const isoDay=(year,month,day)=>year+'-'+pad(month)+'-'+pad(day);
export const monthLength=(year,month)=>new Date(Date.UTC(year,month,0)).getUTCDate();

// Validate the civil date as entered, without applying the host timezone.
export function formatMoment(value,time,min='1900-01-01',max='2100-12-31') {
  const text=String(value || '').normalize('NFKC').trim();
  if(!text) return '';
  if(time) {
    const parts=text.match(/^(\d{1,2}):?(\d{2})$/);
    if(!parts || +parts[1]>23 || +parts[2]>59) return null;
    return pad(parts[1])+':'+parts[2];
  }
  const parts=text.match(/^(\d{4})(\d{2})(\d{2})$/) || text.match(/^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?$/);
  if(!parts) return null;
  const [,y,m,d]=parts.map(Number);
  if(m<1 || m>12 || d<1 || d>monthLength(y,m)) return null;
  const date=isoDay(y,m,d);
  return date<min || date>max ? null : date;
}
