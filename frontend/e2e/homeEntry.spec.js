import { test, expect } from '@playwright/test';

const button = (page, name) => page.getByRole('button',{name, exact:true});
const capture = async (page, name) => {
  if (!process.env.CAPTURE_ENTRY) return;
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({path:'../.preview/entry-'+name+'.png',animations:'disabled'});
};

test.beforeEach(async ({page}) => {
  await page.addInitScript(() => {
    localStorage.setItem('suanmin_skip_seal_v1','1');
  });
});

for (const device of [true, false]) {
  test('home gender is optional and part of profile identity · ' + (device ? 'device' : 'service'), async ({page}) => {
    if (device) await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
    await page.goto('/');
    const group = page.getByRole('group',{name:'性别',exact:true});
    const male = group.getByRole('button',{name:'男',exact:true});
    const female = group.getByRole('button',{name:'女',exact:true});
    await expect(group).toBeVisible();
    await expect(male).toHaveAttribute('aria-pressed','false');
    await expect(female).toHaveAttribute('aria-pressed','false');
    await page.locator('#birth').fill('1999-06-06');
    await male.click();
    await male.click();
    await expect(male).toHaveAttribute('aria-pressed','false');
    await female.press('Space');
    await expect(female).toHaveAttribute('aria-pressed','true');
    await expect(male).toHaveAttribute('aria-pressed','false');
    await button(page,'先看示例').click();
    await expect(page.locator('.stamp')).not.toContainText('女');
    await button(page,'重排').click();
    await expect(female).toHaveAttribute('aria-pressed','true');
    for (const gender of ['女','男','女']) {
      const selected = gender === '女' ? female : male;
      if (await selected.getAttribute('aria-pressed') !== 'true') await selected.click();
      await page.locator('.calculate').click();
      await expect(page.locator('.stamp')).toContainText(gender);
      await button(page,device?'保存到本机':'保存到应用服务').click();
      await expect(button(page,'已存档')).toBeVisible();
      await button(page,'重排').click();
    }
    await page.goto('/#profile');
    await expect(page.locator('.prof-card')).toHaveCount(2);
    for (const gender of ['女','男']) await expect(page.locator('.pf-meta').getByText(gender,{exact:true})).toHaveCount(1);
    await page.goto('/#fortune');
    await expect(page.locator('.chat-stage')).toContainText('女');
    await expect(page.locator('.chat-stage')).not.toContainText('请在档案中补充');
  });
}

test('home choices fit narrow screens, both themes and all interface languages',async ({page})=>{
  await page.goto('/');
  for (const [width,height] of [[1490,798],[619,615],[390,844],[320,640]]) {
    await page.setViewportSize({width,height});
    for (const [language,name] of [['zh-CN','女'],['zh-Hant','女'],['en','Female']]) {
      await page.getByLabel('Language').selectOption(language);
      const option = button(page,name);
      await expect(option).toBeVisible();
      if (await option.getAttribute('aria-pressed') !== 'true') await option.click();
      const size = await option.boundingBox();
      expect(size.height).toBeGreaterThanOrEqual(44);
      expect(await page.locator('.desk.entry').evaluate(el => el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
      if (language==='zh-CN') await capture(page,'home-'+width);
    }
    if (width===619) await page.locator('.night-switch').click();
  }
});

test('a brief service failure recovers without leaving an offline alert',async ({page})=>{
  let calls=0;
  await page.route('**/api/bootstrap', async route=>{
    if (++calls === 1) return route.fulfill({status:503});
    await route.continue();
  });
  let dailyCalls=0;
  await page.route('**/api/tools/daily', route=> ++dailyCalls === 1 ? route.fulfill({status:503}) : route.continue());
  await page.goto('/#daily');
  await expect.poll(()=>calls).toBe(2);
  await expect.poll(()=>dailyCalls).toBeGreaterThan(1);
  await expect(page.locator('.daily-error')).toHaveCount(0);
  await expect(page.locator('.pages-backend-banner')).toHaveCount(0);
  await expect(page.locator('.gauge-btn')).toBeVisible();
});

test('the connection notice recovers on network return and stays dismissed when closed',async ({page})=>{
  let down=true;
  await page.route('**/api/bootstrap', route=>down ? route.fulfill({status:503}) : route.continue());
  await page.goto('/#daily');
  const notice = page.locator('.pages-backend-banner');
  await expect(notice).toBeVisible();
  down=false;
  await page.evaluate(()=>window.dispatchEvent(new Event('online')));
  await expect(notice).toHaveCount(0);
  down=true;
  await page.reload();
  await button(notice,'关闭').click();
  await expect(notice).toHaveCount(0);
  await expect(page.locator('.gauge-btn')).toBeVisible();
});

test('offline controls stay grouped and reconnect without changing storage mode',async ({page})=>{
  let down=true;
  let calls=0;
  await page.route('**/api/bootstrap', route=>{
    calls++;
    return down ? route.fulfill({status:503}) : route.continue();
  });
  await page.setViewportSize({width:1688,height:840});
  await page.goto('/#daily');
  const notice=page.locator('.pages-backend-banner');
  await expect(notice).toBeVisible();
  await expect(notice).toContainText('服务暂未连接');
  await expect(notice.getByRole('button')).toHaveCount(3);
  expect((await notice.boundingBox()).width).toBeLessThan(520);
  await capture(page,'offline');
  await page.setViewportSize({width:375,height:812});
  await expect(notice).toBeInViewport();
  expect(await notice.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
  await capture(page,'offline-mobile');
  await button(notice,'设置').click();
  await expect(page.getByRole('dialog',{name:'偏好与模型设置'})).toBeVisible();
  await button(page,'关闭设置').click();
  const attempts=calls;
  down=false;
  await button(notice,'重试').click();
  await expect(notice).toHaveCount(0);
  expect(calls).toBe(attempts+1);
  expect(await page.evaluate(()=>localStorage.getItem('suanmin_device_only'))).not.toBe('1');
});

test('rich motion is the default on the homepage and the workbench, explicit preferences persist',async ({page})=>{
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.goto('/');
  await expect(page.locator('.cover-sky')).toBeVisible();
  await page.goto('/#chat');
  await button(page,'模型设置').click();
  const dialog = page.getByRole('dialog',{name:'偏好与模型设置'});
  await expect(dialog.locator('.pref-motion-btn').first()).toHaveAttribute('aria-pressed','true');
  await expect(page.locator('html')).toHaveAttribute('data-motion','rich');
  await dialog.locator('.pref-motion-btn').nth(1).click();
  await button(dialog,'关闭设置').click();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-motion','balanced');
  await page.goto('/#start');
  await expect(page.locator('.entry')).toBeVisible();
  await expect(page.locator('.cover-sky')).toHaveCount(0);
});

test('old automatic standard becomes rich, reduced motion still wins',async ({page})=>{
  await page.addInitScript(()=>localStorage.setItem('suanmin_motion_level_v1','balanced'));
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.goto('/');
  await expect(page.locator('.cover-sky')).toBeVisible();
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-motion','minimal');
  await expect(page.locator('.cover-sky')).toHaveCount(0);
});

test('built-in model shows its name without sharing settings with the personal editor',async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.route('**/api/bootstrap', async route=>{
    const response = await route.fetch();
    const data = await response.json();
    data.providers = [{id:'env-default', model:'fixture-model'}];
    data.health.model = 'fixture-model';
    await route.fulfill({response, json:data});
  });
  await page.goto('/#chat');
  await button(page,'模型设置').click();
  const dialog=page.getByRole('dialog',{name:'偏好与模型设置'});
  const model=dialog.getByText('fixture-model',{exact:true});
  await expect(model).toBeInViewport();
  await expect(dialog.getByLabel('模型地址')).toHaveCount(0);
  await expect(dialog.getByLabel('API Key',{exact:true})).toHaveCount(0);
  await button(dialog,'配置自己的模型').click();
  await expect(dialog.getByLabel('模型名称')).not.toHaveValue('fixture-model');
  await expect(dialog.getByLabel('API Key',{exact:true})).toHaveValue('');
  await button(dialog,'配置自己的模型').click();
  await expect(model).toBeVisible();
});

test('private model editor exposes fields and keeps draft settings separate until save',async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/#chat');
  await button(page,'模型设置').click();
  const dialog=page.getByRole('dialog',{name:'偏好与模型设置'});
  await expect(button(dialog,'清除配置与密钥')).toHaveCount(0);
  await button(dialog,'配置自己的模型').click();
  await expect(dialog.getByLabel('模型地址')).toBeVisible();
  await button(dialog,'自定义').click();
  await expect(dialog.getByLabel('模型名称')).toHaveValue('');
  await dialog.getByLabel('模型地址').fill('https://example.invalid/v1');
  await dialog.getByLabel('模型名称').fill('example-model');
  await dialog.getByLabel('API Key',{exact:true}).fill('test-only');
  await dialog.getByLabel('模型地址').fill('https://example.invalid/v2');
  await expect(dialog.getByLabel('API Key',{exact:true})).toHaveValue('');
  await expect(button(dialog,'保存并启用')).toBeInViewport();
  expect(await dialog.evaluate(el => {
    const r = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(r.x + r.width/2,r.bottom-5));
  })).toBe(true);
  await capture(page,'model-mobile');
  await button(dialog,'关闭设置').click();
  await button(page,'模型设置').click();
  await expect(dialog.getByLabel('模型地址')).toHaveCount(0);
  expect(await page.evaluate(()=>localStorage.getItem('suanmin_direct_llm_v1'))).toBeNull();
});
