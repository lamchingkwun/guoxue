import {test,expect} from '@playwright/test';

test('a shared element creates an editable question without exposing a chart',async({page})=>{
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/#card/2/study');
  await page.getByRole('button',{name:/继续提问/}).click();
  await expect(page.getByLabel('问题',{exact:true})).toHaveValue('五行中的「土」对应哪些天干？');
  await expect(page.locator('.user-bubble')).toHaveCount(0);
});

test('all public guide routes render offline-friendly headings and metadata',async({page})=>{
  await page.goto('/guides/');
  const items=page.locator('main h2 a');
  await expect(items).toHaveCount(8);
  const links=await items.evaluateAll(nodes=>nodes.map(node=>[node.href,node.textContent]));
  for (const [href,title] of links) {
    await page.goto(href);
    await expect(page.locator('h1')).toHaveText(title);
    await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href',new RegExp(new URL(href).pathname+'$'));
    await expect(page.locator('meta[property="og:title"]')).toHaveCount(1);
    await expect(page.locator('a.action')).toHaveAttribute('href',/^\/#/);
  }
});

test('keyboard entry, edit before sending, safe reset and no auto-submission', async ({page}) => {
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/');
  await page.locator('#birth').fill('2000-01-01');
  await page.locator('#birthTime').fill('12:00');
  await page.locator('#birthTime').press('Enter');
  await expect(page.locator('.focus')).toContainText('戊');
  await page.getByRole('button',{name:/继续提问/}).click();
  await expect(page.getByLabel('问题',{exact:true})).toHaveValue(/戊/);
  await expect(page.locator('.user-bubble')).toHaveCount(0);
  await page.getByLabel('问题',{exact:true}).press('Enter');
  await expect(page.locator('.answer-prose')).toContainText('相关段落');
  await page.getByRole('button',{name:'收藏',exact:true}).first().click();
  await page.reload();
  await expect(page.getByText('已收藏',{exact:true}).first()).toBeVisible();
});

test('service erasure requires confirmation and clears profiles', async ({page}) => {
  await page.goto('/');
  await page.getByText('先看示例').click();
  await page.getByText('保存到应用服务').click();
  await page.getByText('查看档案',{exact:true}).click();
  await page.getByText('备份与隐私').click();
  const erase=page.getByText('删除当前服务中的个人记录',{exact:true});
  page.once('dialog',d=>d.dismiss());
  await erase.click();
  await page.reload();
  await expect(page.locator('.prof-card')).toHaveCount(1);
  await page.getByText('备份与隐私').click();
  page.once('dialog',d=>d.accept());
  await erase.click();
  await expect(page.locator('#birth')).toBeVisible();
  await page.goto('/#profile');
  await expect(page.locator('.empty-box').first()).toBeVisible();
  await expect(page.locator('.prof-card')).toHaveCount(0);
});

test('workbench layout across small screens and reduced motion',async({page})=>{
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.setViewportSize({width:375,height:812});
  await page.goto('/#natal');
  await page.getByText('立即排盘',{exact:true}).click();
  await expect(page.locator('.result-stack')).toBeVisible();
  await page.getByText('继续推演大运与行运',{exact:true}).click();
  await expect(page.locator('.cascade-card')).toBeVisible();
  for (const [key,el] of [['daily','.daily-page'],['natal','.studio-page'],['report','.rep-page'],['profile','.pc-page'],['knowledge','.kb-studio'],['chat','.chat-view-col']]){
    await page.goto('/#'+key);
    await expect(page.locator(el).first()).toBeVisible();
    const layout=await page.locator(el).first().evaluate(e=>{
      const box = e.getBoundingClientRect();
      return {overflow:e.scrollWidth-e.clientWidth,right:box.right-window.innerWidth,width:box.width};
    });
    expect(layout.overflow,key).toBeLessThanOrEqual(1);
    expect(layout.right,key).toBeLessThanOrEqual(1);
    expect(layout.width,key).toBeGreaterThan(300);
  }
});

test('offline subset does not show a successful model verification badge',async({page})=>{
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/#chat');
  const question = page.getByLabel('问题',{exact:true});
  await question.fill('帮我推荐股票买入日期');
  await question.press('Enter');
  await expect(page.locator('.answer-prose').last()).toContainText('估值');
  await expect(page.locator('.answer-prose').last()).toContainText('不构成投资建议');
  await expect(page.locator('.workflow-box')).toHaveCount(0);
});
