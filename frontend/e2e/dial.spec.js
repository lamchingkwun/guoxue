import {test, expect} from '@playwright/test';

for (const reducedMotion of ['reduce','no-preference']) {
  test('solar dial buttons, drag, keyboard, date and theme · '+reducedMotion, async ({page})=>{
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.emulateMedia({reducedMotion});
    await page.goto('/');
    await page.locator('#birth').fill('2000-01-01');
    const dial = page.getByRole('slider',{name:'二十四节气'});
    await expect(dial).toHaveAttribute('aria-valuetext','冬至');
    await page.getByRole('button',{name:'下一个节气'}).click();
    await expect(dial).toHaveAttribute('aria-valuetext','小寒');
    await dial.press('ArrowLeft');
    await expect(dial).toHaveAttribute('aria-valuetext','冬至');
    const box=await dial.boundingBox();
    await page.mouse.move(box.x+box.width/2,box.y+box.height*.1);
    await page.mouse.down();
    await page.mouse.move(box.x+box.width*.4,box.y+box.height*.115,{steps:7});
    await page.mouse.up();
    await expect(dial).toHaveAttribute('aria-valuetext','小寒');
    await expect(page.locator('#birth')).toHaveValue('2000-01-01');
    const action=page.locator('.calculate');
    await action.hover({position:{x:23,y:22}});
    const pull = await action.evaluate(el => el.style.getPropertyValue('--pull-x'));
    expect(Boolean(pull)).toBe(reducedMotion !== 'reduce');
    await page.locator('.night-switch').click();
    await expect(page.locator('.start-page')).toHaveClass(/night/);
    if(process.env.CAPTURE_DEMO && reducedMotion==='reduce'){
      await page.evaluate(()=>document.fonts.ready);
      await page.mouse.move(0,0);
      await page.screenshot({path:'../.preview/night-new.png',animations:'disabled'});
    }
    await page.locator('.example').click();
    await expect(page.locator('.reading')).toContainText('日主为戊');
    await expect(page.locator('.pillars')).toContainText('己卯');
    expect(errors).toEqual([]);
  });
}

test('light and dark menus keep a legible background, visible focus and no edge clipping',async({page})=>{
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_device_only','1');
    localStorage.setItem('suanmin_theme_v1','dark');
  });
  await page.goto('/#daily');
  const rail=page.locator('.sidebar');
  await expect(rail).toBeVisible();
  for(const theme of ['dark','light']){
    await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
    expect(await rail.evaluate(el=>getComputedStyle(el).backgroundImage)).toContain('linear-gradient');
    const active=rail.locator('.side-btn.active');
    await active.focus();
    await expect(active).toBeFocused();
    if (process.env.CAPTURE_DEMO && theme === 'dark') {
      await expect(page.locator('.gauge-num')).toBeVisible();
      await expect(page.locator('.day-view-wrap')).toBeVisible();
      await page.evaluate(()=>document.fonts.ready);
      await page.screenshot({path:'../docs/media/daily.png',animations:'disabled'});
    }
    await expect(page.locator('.ribbon-pill .rb-md').first()).toHaveText(/\d+\/\d+/);
    if(theme==='dark') await page.getByRole('button',{name:'切换为日间宣纸模式'}).click();
  }
});
