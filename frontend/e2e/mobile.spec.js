import {test,expect} from '@playwright/test';

for (const [width,height] of [[375,812],[390,844],[412,915]]) {
  test('mobile reader rows, score and segmented controls at ' + width, async ({page})=>{
    await page.setViewportSize({width,height});
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.addInitScript(()=>{
      localStorage.setItem('suanmin_device_only','1');
      localStorage.setItem('suanmin_skip_seal_v1','1');
      localStorage.setItem('suanmin_theme_v1','dark');
    });
    await page.goto('/#knowledge');
    for (const tab of await page.locator('.sys-card').all()) {
      await tab.click();
      await expect(tab).toHaveAttribute('aria-pressed','true');
      await expect(page.locator('.doc-item').first()).toBeVisible();
      await expect(page.locator('.detail-filename')).toBeVisible();
      await page.evaluate(()=>document.fonts.ready);
      const issues=await page.locator('.doc-item').evaluateAll(rows=>rows.filter(row=>{
        const box=row.getBoundingClientRect();
        return box.height < 44 || [...row.children].some(child=>{
          const r=child.getBoundingClientRect();
          return r.top<box.top || r.bottom>box.bottom || r.left<box.left || r.right>box.right;
        });
      }).map(row=>row.innerText));
      expect(issues).toEqual([]);
      const last=page.locator('.doc-item').last();
      const title=await last.locator('.doc-item-title').textContent();
      await last.click();
      await expect(page.locator('.detail-filename')).toHaveText(title);
    }
    await page.goto('/#daily');
    const ring=page.locator('.gauge-btn');
    await expect(ring).toBeVisible();
    await expect.poll(()=>ring.evaluate(el=>{
      const circle=el.getBoundingClientRect();
      const mid=circle.y+circle.height/2;
      const num=el.querySelector('.gauge-num').getBoundingClientRect();
      const unit=el.querySelector('.gauge-unit').getBoundingClientRect();
      return unit.top>=num.bottom-1 && unit.bottom-mid<circle.height*.3 &&
        Math.abs((num.top+unit.bottom)/2-mid)<2;
    })).toBe(true);
    const actions=page.locator('.sanctuary-hero .hero-actions button');
    await expect(actions).toHaveCount(3);
    expect(await actions.evaluateAll(items=>items.every(el=>
      el.offsetHeight>=44 && el.offsetTop===items[0].offsetTop && el.scrollWidth<=el.clientWidth+1
    ))).toBe(true);
    await page.goto('/#natal');
    await page.locator('.shichen-btn').click();
    await page.locator('.sc-pill').nth(1).click();
    await page.locator('.seg-group button').last().click();
    await page.locator('.shichen-btn[aria-expanded=false]').click();
    for (const theme of ['dark','light']) {
      await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
      const controls=page.locator('.seg-group .active, .cal-mini-seg .active, .sc-pill.active');
      await expect(controls).toHaveCount(3);
      const contrast=await controls.evaluateAll(items=>{
        function luminance(color) {
          const values=color.match(/\d+/g).slice(0,3).map(n=>n/255)
            .map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
          return .2126*values[0]+.7152*values[1]+.0722*values[2];
        }
        return items.map(el=>{
          const s=getComputedStyle(el);
          const fg=luminance(s.color), bg=luminance(s.backgroundColor);
          return (Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05);
        });
      });
      expect(Math.min(...contrast)).toBeGreaterThanOrEqual(4.5);
      if(theme==='dark') await page.getByRole('button',{name:'切换为日间宣纸模式'}).click();
    }
  });
}
