import { test, expect } from '@playwright/test';

test('mobile navigation, term help, light theme, calendar and sources',async ({page})=>{
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  await page.setViewportSize({width:390,height:844});
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_device_only','1');
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem('suanmin_theme_v1','dark');
  });
  await page.goto('/#almanac');
  await page.getByRole('button',{name:'术语',exact:true}).click();
  await page.locator('.term-list summary').first().click();
  await expect(page.locator('.term-list details[open]')).toContainText('天干');
  await page.keyboard.press('Escape');
  await page.locator('.scan-trigger-btn').click();
  await expect(page.locator('.scan-tile')).toHaveCount(30);
  await page.locator('.scan-tile').nth(6).click();
  await page.getByRole('link',{name:'首页',exact:true}).click();
  await page.getByRole('link',{name:/查典籍/}).click();
  if(process.env.CAPTURE_DEMO){
    await expect(page.locator('.detail-filename')).toBeVisible();
    await page.evaluate(()=>document.fonts.ready);
    await page.screenshot({path:'../docs/media/reader-390.png',animations:'disabled'});
  }
  await page.getByRole('button',{name:'典籍检索',exact:true}).click();
  await page.locator('.search-input').fill('十神');
  await page.locator('.search-input').press('Enter');
  await page.locator('.hit-jump-btn').first().click();
  await expect(page.locator('.chunk-card').first()).toBeVisible();
  await expect(page.locator('.kb-studio textarea')).toHaveCount(0);
  await page.getByRole('button',{name:'切换为日间宣纸模式'}).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  expect(errors).toEqual([]);
});

test('profile switching on a cached chart and local deletion',async ({page})=>{
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_device_only','1');
    localStorage.setItem('suanmin_motion_level_v1','minimal');
  });
  await page.goto('/');
  await page.getByText('先看示例').click();
  await page.getByText('保存到本机').click();
  await expect(page.getByText('已存档')).toBeVisible();
  await page.goto('/#natal');
  await expect(page.locator('.result-stack')).toContainText('戊');
  await page.goto('/#profile');
  await page.getByRole('button',{name:/新增个人/}).click();
  await page.getByLabel('档案称呼').fill('另一份示例');
  await page.getByRole('button',{name:'保存档案',exact:true}).click();
  const other = page.locator('.prof-card').filter({hasText:'另一份示例'});
  await other.getByText('设为当前生效').click();
  await page.goto('/#natal');
  await expect(page.locator('.result-stack')).toContainText('己');
  await page.goto('/#profile');
  page.on('dialog',d=>d.accept());
  await other.getByText('删除').click();
  await page.reload();
  await expect(page.locator('.prof-card')).toHaveCount(1);
  await expect(page.locator('.prof-card')).toContainText('示例命盘');
});

test('the server can stream an offline answer without a model',async ({page})=>{
  await page.goto('/#chat');
  const field=page.locator('textarea').last();
  await field.fill('甲木生于酉月怎么调候');
  const received = page.waitForResponse(r=>r.url().endsWith('/api/chat/stream'));
  await field.press('Enter');
  expect((await received).status()).toBe(200);
  await expect(page.locator('.answer-prose').last()).toContainText('甲木');
  await expect(page.locator('.source-chip').first()).toBeVisible();
  await expect(page.locator('.stop-btn')).toHaveCount(0);
});

test('two local readings are not posted to the server', async ({page})=>{
  const requests=[];
  page.on('request',r=>{ if (r.url().includes('/api/')) requests.push(r.url()); });
  await page.goto('/');
  await page.locator('#birth').fill('2001-01-01');
  await page.getByRole('button',{name:/开始排盘/}).click();
  await expect(page.locator('.reading')).toContainText('未提供时辰');
  await page.getByText('重排',{exact:true}).click();
  await page.getByText('先看示例').click();
  await expect(page.locator('.focus')).toContainText('戊');
  expect(requests).toEqual([]);
  const metrics = await page.evaluate(()=>({
    navigation: Math.round(performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd),
    scripts: performance.getEntriesByType('resource').filter(r=>r.name.split('?')[0].endsWith('.js')).length,
  }));
  console.log('Local Chromium, warm repeat, DOMContentLoaded ms and script count',metrics);
});
