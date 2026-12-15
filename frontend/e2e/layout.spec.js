import {test, expect} from '@playwright/test';

const capture=async (page,selector,name)=>{
  if(!process.env.CAPTURE_LAYOUT) return;
  await page.evaluate(()=>document.fonts.ready);
  const target=page.locator(selector).first();
  await target.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
  await target.screenshot({path:'../.preview/'+name+'.png',animations:'disabled'});
};

test.beforeEach(async ({page})=>{
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_motion_level_v1','rich');
    localStorage.setItem('suanmin_theme_v1','dark');
  });
});

test('aligned chart rows, all twelve palaces, and a calendar with the notes underneath',async({page})=>{
  await page.setViewportSize({width:1730,height:1030});
  await page.goto('/#natal');
  await page.getByRole('button',{name:'立即排盘',exact:true}).click();
  const grid=page.locator('.zw-grid');
  await expect(grid).toBeVisible();
  await expect(page.locator('.planet-list tbody tr')).toHaveCount(10);
  await expect(page.locator('.aspect-row').first()).toBeVisible();
  await expect(page.locator('.zw-cell')).toHaveCount(12);
  const gap=()=>page.evaluate(()=>{
    const rect=s=>document.querySelector(s).getBoundingClientRect();
    const a=rect('.bazi-panel'),b=rect('.astro-panel'),c=rect('.astro-details');
    return Math.max(Math.abs(a.bottom-b.bottom),Math.abs(a.top-b.top),c.top-a.bottom,
      a.bottom-rect('.bazi-panel .tag-strip').bottom,b.bottom-rect('.wheel-caption').bottom);
  });
  await expect.poll(gap).toBeLessThan(110);
  await capture(page,'.zw-wrap','palaces');
  for(let i=0;i<12;i++){
    const cell=grid.locator('[data-branch="'+i+'"]');
    await cell.click();
    await expect(cell).toHaveAttribute('aria-pressed','true');
    await expect(grid.locator('.zw-cell.opposite')).toHaveAttribute('data-branch',String((i+6)%12));
    await expect(grid.locator('.zw-map .zw-link line')).toHaveCount(3);
    await expect(grid.locator('.zw-map .linked')).toHaveCount(4);
    await expect(grid.locator('.zc-inspector strong').first()).toContainText(await cell.locator('.palace-lbl').innerText());
    const geometry=await grid.evaluate(e=>{
      const a=e.querySelector('.zw-map').getBoundingClientRect();
      const b=e.querySelector('.zc-inspector').getBoundingClientRect();
      return Math.abs(a.width-a.height)<1 && (a.right<=b.left||a.bottom<=b.top);
    });
    expect(geometry).toBe(true);
  }
  await grid.locator('.zc-relations .opposite').click();
  await expect(grid.locator('.zw-cell.selected')).toHaveAttribute('data-branch','5');
  await page.setViewportSize({width:390,height:844});
  await expect.poll(()=>grid.evaluate(e=>e.scrollWidth-e.clientWidth)).toBeLessThanOrEqual(1);
  await page.setViewportSize({width:1730,height:1030});
  await capture(page,'.astro-details','planets');
  await page.getByText('继续推演大运与行运',{exact:true}).click();
  const layout=page.locator('.liuri-layout');
  await expect(layout.locator('.day-detail-card')).toBeVisible();
  for(const index of [1,13,21]){
    await layout.locator('.cal-cell').nth(index).click();
    await expect(layout.locator('.cal-cell').nth(index)).toHaveAttribute('aria-pressed','true');
    const valid=await layout.evaluate(el=>{
      const rect=s=>el.querySelector(s).getBoundingClientRect();
      const cal=rect('.cal-wrap'), reading=rect('.day-detail-card'), notes=rect('.day-supplement');
      return Math.abs(cal.bottom-reading.bottom)<2 && notes.top>=cal.bottom && notes.top-cal.bottom<24 &&
        notes.width>cal.width+reading.width-3 && rect('.cal-grid').bottom>cal.bottom-20;
    });
    expect(valid).toBeTruthy();
  }
  await capture(page,'.liuri-layout','calendar-new');
  await page.setViewportSize({width:390,height:844});
  await expect.poll(()=>layout.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
});

test('wide daily page uses both columns and collapses when available space changes',async({page})=>{
  await page.setViewportSize({width:1707,height:900});
  await page.goto('/#daily');
  const spread=page.locator('.daily-spread');
  await expect(spread.locator('.mood-card')).toBeVisible();
  await page.getByRole('button',{name:'黄历宜忌',exact:true}).click();
  await expect(page.locator('.alm-banner')).toBeVisible();
  for(const [width,height] of [[1920,940],[1707,824],[1440,900],[1366,890],[1100,850],[619,615],[390,844]]){
    await page.setViewportSize({width,height});
    const result=await spread.evaluate(el=>{
      const rect=s=>el.querySelector(s).getBoundingClientRect();
      const a=rect('.daily-reading'),b=rect('.daily-margin'),c=el.getBoundingClientRect();
      const frame=el.closest('.daily-page');
      return {width:c.width/frame.clientWidth,overflow:frame.scrollWidth-frame.clientWidth,
        aligned:a.right<=b.left && Math.abs(a.top-b.top)<1,stacked:a.bottom<=b.top+1};
    });
    expect(result.overflow,'width '+width).toBeLessThanOrEqual(1);
    expect(result.width).toBeGreaterThan(.90);
    expect(width>=1440?result.aligned:width<=1100?result.stacked:result.aligned||result.stacked).toBeTruthy();
  }
  const score=page.locator('.gauge-btn');
  await score.click();
  await expect(score).toHaveAttribute('aria-expanded','true');
  await page.getByRole('button',{name:'五行图',exact:true}).click();
  await expect(page.locator('.sanctuary-orb-col')).toBeVisible();
  await expect(page.locator('.score-orrery')).toHaveCount(0);
});

test('report emblem follows the element palette with legible text in both themes',async({page})=>{
  await page.setViewportSize({width:619,height:615});
  await page.goto('/#report');
  await page.locator('.rep-quick-bar .mag-btn').click();
  const mark=page.locator('.tf-crest');
  await expect(mark).toBeVisible();
  await expect(mark).toHaveAttribute('data-element','土');
  const colors=[];
  for(const theme of ['dark','light']){
    await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
    const pair=await mark.evaluate(el=>{
      const ink=getComputedStyle(el.querySelector('text')).fill, bg=getComputedStyle(el).backgroundColor;
      function luminance(color){
        return color.match(/[0-9.]+/g).slice(0,3).map(n=>n/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4)
          .reduce((total,x,i)=>total+x*[.2126,.7152,.0722][i],0);
      }
      const a=luminance(ink),b=luminance(bg);
      return {ink,bg,contrast:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
    });
    expect(pair.contrast).toBeGreaterThanOrEqual(4.5);
    colors.push(pair.ink);
    await capture(page,'.totem-front','report-'+theme);
    if(theme==='dark')await page.getByRole('button',{name:'切换为日间宣纸模式'}).click();
  }
  expect(colors[0]).not.toBe(colors[1]);
});

test('motion settings change the rendered scene, persist and respect reduced motion',async({page})=>{
  await page.setViewportSize({width:1707,height:900});
  await page.goto('/#daily');
  const hero=page.locator('.sanctuary-hero');
  const field=hero.locator('.sky-field');
  await expect(field).toBeVisible();
  await expect(hero.locator('.score-orrery')).toBeVisible();
  const panel=page.locator('.pref-modal');
  await page.getByRole('button',{name:'偏好与模型',exact:true}).click();
  const rows=panel.locator('.pref-motion-btn');
  await expect(rows).toHaveCount(3);
  for(const [i,mode] of [[1,'balanced'],[2,'minimal'],[0,'rich']]) {
    await rows.nth(i).click();
    await expect(page.locator('html')).toHaveAttribute('data-motion',mode);
    await expect(rows.nth(i)).toHaveAttribute('aria-pressed','true');
    await expect(field).toHaveCount(i===0?1:0);
    await expect(panel.locator('.sky-field')).toHaveCount(i===0?1:0);
  }
  await capture(page,'.pref-motion-row','modes');
  await panel.locator('.close-btn').click();
  await page.reload();
  await expect(field).toBeVisible();
  await hero.hover({position:{x:72,y:86}});
  await expect.poll(()=>field.evaluate(el=>el.style.getPropertyValue('--sky-x'))).toMatch(/^-\d+px/);
  await expect.poll(()=>field.evaluate(el=>el.getAnimations({subtree:true}).filter(a=>a.playState==='running').length)).toBeGreaterThan(2);
  await page.emulateMedia({reducedMotion:'reduce'});
  await expect(field).toBeHidden();
  await expect(hero.locator('.score-orrery')).toBeHidden();
});
