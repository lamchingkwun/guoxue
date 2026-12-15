import { test,expect } from '@playwright/test';

test('the dial follows a solar term boundary and the selected theme survives navigation',async({page})=>{
  await page.goto('/');
  await page.locator('#birth').fill('2024-02-04');
  const dial=page.getByRole('slider',{name:'二十四节气'});
  await page.locator('#birthTime').fill('16:27');
  await expect(dial).toHaveAttribute('aria-valuetext','大寒');
  await page.locator('#birthTime').fill('16:28');
  await expect(dial).toHaveAttribute('aria-valuetext','立春');
  await page.locator('.night-switch').click();
  await expect(page.locator('.moon-shadow')).toHaveClass(/visible/);
  await page.locator('.workspace').click();
  await expect(page.locator('.daily-page')).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
  await page.locator('.home-link').click();
  await expect(page.locator('.start-page')).toHaveClass(/night/);
});

test('619px browser annotation positions, real clicks, validation and immediate chart',async({page})=>{
  await page.setViewportSize({width:619,height:615});
  await page.goto('/');
  await page.locator('#birth').waitFor();
  await page.evaluate(()=>document.fonts.ready);
  await expect(page.locator('.entry p')).toHaveCount(0);
  if(process.env.CAPTURE_DEMO) await page.screenshot({path:'../docs/media/home-619.png',animations:'disabled'});
  const dialog=page.locator('.moment-sheet');
  const date=page.locator('#birth'), time=page.locator('#birthTime');
  await page.mouse.click(239,368);
  await expect(dialog).toBeVisible();
  await expect(dialog).toHaveAccessibleName('出生日期');
  if(process.env.CAPTURE_DEMO) await page.screenshot({path:'../docs/media/date-619.png',animations:'disabled'});
  await dialog.locator('input').fill('2001-02-29');
  await dialog.locator('.apply').click();
  await expect(dialog.getByRole('alert')).toContainText('核对日期');
  await dialog.locator('input').fill('20000228');
  await dialog.getByRole('button',{name:'2000-02-29'}).click();
  await expect(date).toHaveValue('2000-02-29');
  await expect(date).toBeFocused();
  await page.mouse.click(454,368);
  await expect(dialog).toHaveAccessibleName('出生时间');
  await dialog.locator('input').fill('0830');
  await expect(dialog.getByRole('spinbutton',{name:'小时'})).toHaveAttribute('aria-valuenow','8');
  if(process.env.CAPTURE_DEMO) await page.screenshot({path:'../docs/media/time-619.png',animations:'disabled'});
  await dialog.getByRole('spinbutton',{name:'分钟'}).press('ArrowDown');
  await dialog.locator('.apply').click();
  await expect(time).toHaveValue('08:31');
  await time.click();
  await dialog.locator('input').fill('1740');
  await page.keyboard.press('Escape');
  await expect(time).toHaveValue('08:31');
  await time.click();
  await dialog.getByRole('button',{name:'时间不详'}).click();
  await expect(time).toHaveValue('');
  await date.click();
  await dialog.locator('.year-btn').click();
  await dialog.getByRole('button',{name:'2001',exact:true}).click();
  await dialog.getByRole('button',{name:'2月',exact:true}).click();
  await expect(dialog.locator('.day')).toHaveCount(28);
  await dialog.locator('.day').last().press('ArrowRight');
  await page.keyboard.press('Enter');
  await expect(date).toHaveValue('2001-03-01');
  await page.locator('.calculate').click();
  await expect(page.locator('.pillars section').last()).toContainText('—');
});

test('picker taps on a phone, wheel selection, dismissal and theme continuity',async({browser,baseURL})=>{
  const page=await browser.newPage({baseURL,viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:'zh-CN',serviceWorkers:'block'});
  try{
    await page.goto('/');
    for(const id of ['birth','birthTime']) {
      const field=page.locator('#'+id);
      const box=await field.boundingBox();
      for(const pos of [.08,.5,.93]) {
        await page.touchscreen.tap(box.x+pos*box.width,box.y+box.height/2);
        const sheet=page.locator('.moment-sheet');
        await expect(sheet).toBeVisible();
        await expect(sheet.locator('input')).not.toBeFocused();
        const bounds=await sheet.boundingBox();
        expect(bounds.x).toBeGreaterThanOrEqual(0);
        expect(bounds.y+bounds.height).toBeLessThanOrEqual(845);
        await page.touchscreen.tap(12,12);
        await expect(sheet).toHaveCount(0);
      }
    }
    await page.locator('#birthTime').tap();
    const wheels=page.getByRole('spinbutton');
    await wheels.first().getByText('13',{exact:true}).tap();
    await wheels.last().getByText('01',{exact:true}).tap();
    await page.locator('.apply').tap();
    await expect(page.locator('#birthTime')).toHaveValue('13:01');
    await page.locator('.workspace').tap();
    await expect(page.locator('.app-shell')).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('data-theme','light');
    await page.getByRole('button',{name:/切换为玄夜/}).tap();
    await expect(page.locator('html')).toHaveAttribute('data-theme','dark');
    await page.locator('.home-link').tap();
    await expect(page.locator('.start-page')).toHaveClass(/night/);
    await page.reload();
    await expect(page.locator('.start-page')).toHaveClass(/night/);
  }finally{await page.close()}
});

test('almanac and both people in comparison use the same working pickers',async({page})=>{
  await page.goto('/#almanac');
  for(const id of ['almanac-date','almanac-time','personA-birth_date','personA-birth_time','personB-birth_date','personB-birth_time']){
    if(id==='personA-birth_date')await page.goto('/#synastry');
    await page.locator('#'+id).click();
    const value=id.endsWith('time')?'00:00':'1995-03-06';
    await page.locator('.moment-entry input').fill(value);
    await page.locator('.moment-entry input').press('Enter');
    await expect(page.locator('#'+id)).toHaveValue(value);
  }
  await page.locator('#personB-birth_date').click();
  await page.locator('.moment-entry input').fill('2099-01-01');
  await page.locator('.apply').click();
  await expect(page.getByRole('alert')).toContainText('2098');
  await page.keyboard.press('Escape');
});
