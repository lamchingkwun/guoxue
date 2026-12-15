import {test, expect} from '@playwright/test';

const errors = new WeakMap();
test.beforeEach(async ({page}) => {
  errors.set(page, []);
  page.on('pageerror', err => errors.get(page).push(err.message));
  await page.addInitScript(() => {
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem('suanmin_skip_seal_v1','1');
  });
  page.on('dialog', d => d.accept());
});
test.afterEach(async ({page}) => expect(errors.get(page)).toEqual([]));
const local = page => page.addInitScript(() => localStorage.setItem('suanmin_device_only','1'));
const go = (page, id) => page.evaluate(id => location.hash = id, id);
const button = (page, name) => page.getByRole('button',{name,exact:typeof name==='string'});
const screenshot = async (page,name) => {
  await page.evaluate(()=>document.fonts.ready);
  if (process.env.CAPTURE_DEMO) await page.screenshot({path:'../docs/media/'+name+'.png',animations:'disabled'});
};

for (const [width,height] of [[375,812],[390,844],[412,915],[1366,890]]) {
  test('first result and reading notes at '+ width, async ({page}) => {
    await local(page);
    await page.setViewportSize({width,height});
    const api = [];
    page.on('request', req => {if (req.url().includes('/api/')) api.push(req.url());});
    await page.goto('/');
    await expect(page.locator('#birth')).toBeVisible();
    if (width === 1366 || width === 390) await screenshot(page,'home-'+width);
    await button(page,'先看示例').click();
    await expect(page.locator('.focus')).toContainText('戊');
    await expect(page.locator('.pillars')).toContainText('己卯');
    if (width === 1366 || width === 390) await screenshot(page,'result-'+width);
    await page.getByRole('button',{name:/查阅依据/}).click();
    await expect(page.locator('.sources summary').first()).toBeVisible();
    await page.locator('.sources summary').first().click();
    await expect(page.locator('.sources code').first()).toBeVisible();
    if(width===1366) await screenshot(page,'evidence-1366');
    expect(await page.locator('.start-page').evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    await button(page,'分享卡片').click();
    await button(page,'生成链接和二维码').click();
    const link = await page.getByLabel('Share link').inputValue();
    expect(link).toMatch(/\/#card\/2\/day$/);
    await expect(page.getByAltText('QR')).toBeVisible();
    await button(page,'关闭').click();
    await page.goto(link);
    await expect(button(page,/排我的四柱/)).toBeVisible();
    expect(api).toEqual([]);
  });
}

for (const device of [true,false]) {
  test('save, reopen, backup, switch, delete · ' + (device?'device':'service'), async ({page}) => {
    if (device) await local(page);
    await page.goto('/');
    await button(page,'先看示例').click();
    await button(page,device?'保存到本机':'保存到应用服务').click();
    await expect(button(page,'已存档')).toBeVisible();
    await page.getByRole('link',{name:'查看档案'}).click();
    await expect(page.locator('.prof-card')).toHaveCount(1);
    await page.reload();
    await expect(page.locator('.prof-card')).toContainText('示例命盘');
    await page.locator('.prof-card').getByRole('button',{name:'生成报告'}).click();
    await expect(page.locator('.report-article')).toBeVisible();
    await page.reload();
    await expect(page.locator('.report-article')).toBeVisible();
    await go(page,'profile');
    await button(page,/全景报告库/).click();
    await button(page,'阅读报告').click();
    await expect(page.locator('.report-article')).toBeVisible();
    await go(page,'profile');
    await button(page,'备份与隐私').click();
    await page.getByLabel('备份口令').fill('test-only-password');
    const download = page.waitForEvent('download');
    await button(page,'导出加密备份').click();
    const path = await (await download).path();
    await page.locator('.data-panel input[type=file]').setInputFiles(path);
    await expect(page.locator('.data-panel [role=status]')).toContainText('已恢复');
    if (!device) {
      await page.locator('.data-panel summary').click();
      await button(page,'生成同步码').click();
      await button(page,'上传快照').click();
      await expect(page.locator('.data-panel [role=status]')).toContainText('已上传');
      await button(page,'下载并恢复').click();
      await expect(page.locator('.data-panel [role=status]')).toContainText('已恢复');
      await button(page,'删除远端快照').click();
      await expect(page.locator('.data-panel [role=status]')).toContainText('已删除');
    }
    await button(page,/全景报告库/).click();
    await button(page,'删除').click();
    await expect(button(page,'阅读报告')).toHaveCount(0);
    await page.reload();
    await expect(button(page,/全景报告库.*0/)).toBeVisible();
  });
}

test('server card has no birth fields and can be revoked',async ({page})=>{
  await page.goto('/');
  await button(page,'先看示例').click();
  await button(page,'分享卡片').click();
  const sent = page.waitForRequest(req=>req.url().endsWith('/api/shares'));
  await button(page,'生成链接和二维码').click();
  expect((await sent).postDataJSON()).toEqual({element:'土',topic:'day'});
  const link = await page.getByLabel('Share link').inputValue();
  const guest = await page.context().newPage();
  await guest.goto(link);
  await expect(guest.locator('.shared-element')).toHaveText('土');
  await button(page,'撤销链接').click();
  await expect(page.locator('dialog [role=status]')).toContainText('已撤销');
  await guest.reload();
  await expect(guest.getByRole('status')).toContainText('失效');
});

test('desktop and touch, local studios and grounded chat', async ({page})=>{
  await local(page);
  await page.goto('/#natal');
  await button(page,'立即排盘').click();
  await expect(page.locator('.result-stack')).toContainText('四柱八字命盘');
  await button(page,'保存到个人中心').click();
  await expect(page.locator('.perm-ok-banner')).toContainText('已保存');
  for (const [id,text] of [['fortune','流月'],['daily','今日'],['almanac','择日'],['knowledge','典籍'],['divination','塔罗'],['chat','本机资料检索']]) {
    await go(page,id);
    await expect(page.locator('main.chat-stage')).toContainText(text);
    await page.setViewportSize({width:390,height:844});
    await expect(page.locator('.mobile-bottom-bar')).toBeVisible();
    await page.setViewportSize({width:1366,height:890});
  }
  const input = page.locator('textarea').last();
  await input.fill('十神是什么意思');
  await input.press('Enter');
  await expect(page.locator('.answer-prose').last()).toContainText('本机资料');
  await page.locator('.source-chip').first().click();
  await expect(page.locator('.drawer-excerpt')).toBeVisible();
});

test('no time, locale switch and privacy', async ({page}) => {
  await page.goto('/');
  await page.getByLabel('Language').selectOption('en');
  await page.locator('#birth').fill('2000-01-01');
  await button(page,/Calculate/).click();
  await expect(page.locator('.pillars section').last()).toContainText('—');
  await page.getByLabel('Language').selectOption('zh-Hant');
  await expect(page.getByText(/節氣交接日/)).toBeVisible();
  await page.getByRole('link',{name:'資料與隱私'}).click();
  await expect(page.locator('h1')).toBeVisible();
});
