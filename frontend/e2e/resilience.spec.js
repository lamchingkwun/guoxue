import {test,expect} from '@playwright/test';
const mockBase = 'https://example.invalid/v1';
test('partial answer, retry, cancellation and no-key persistence', async ({page}) => {
  const errors=[];
  page.on('pageerror', e=>errors.push(e.message));
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_device_only','1');
    localStorage.setItem('suanmin_motion_level_v1','minimal');
  });
  await page.goto('/#chat');
  await page.getByRole('button',{name:'模型设置',exact:true}).click();
  const settings = page.getByRole('dialog',{name:'偏好与模型设置'});
  await settings.getByRole('button',{name:'配置自己的模型'}).click();
  await settings.getByRole('button',{name:'自定义',exact:true}).click();
  await page.getByLabel('模型地址').fill(mockBase);
  await page.getByLabel('API Key',{exact:true}).fill('fixture');
  await page.getByLabel('模型名称').fill('offline-test');
  await page.getByRole('button',{name:'保存并启用'}).click();
  await expect(page.getByText('已启用自己的模型')).toBeVisible();
  const useOwn = settings.getByRole('switch',{name:'使用自己的模型'});
  await expect(useOwn).toHaveAttribute('aria-checked','true');
  await useOwn.click();
  await expect(useOwn).toHaveAttribute('aria-checked','false');
  await useOwn.click();
  await expect(useOwn).toHaveAttribute('aria-checked','true');
  await page.getByRole('button',{name:'关闭设置'}).click();
  const chunk = text => 'data: '+JSON.stringify({choices:[{delta:{content:text}}]})+'\n\n';
  const send = async q=>{
    await page.getByLabel('问题',{exact:true}).fill(q);
    await page.getByLabel('问题',{exact:true}).press('Enter');
  };
  let count=0;
  let release;
  const stopped = new Promise(r=>release=r);
  await page.route(mockBase+'/chat/completions',async route=>{
    count++;
    if(count===3) await stopped;
    await route.fulfill({headers:{'Access-Control-Allow-Origin':'*'},contentType:'text/event-stream',
      body: count===1 ? chunk('部分内容') : chunk('已重新生成')+'data: [DONE]\n\n'}).catch(()=>{});
  });
  await send('解释十神');
  await expect(page.locator('.answer-prose').last()).toContainText('部分内容');
  await page.getByRole('button',{name:'重试',exact:true}).click();
  await expect(page.locator('.answer-prose').last()).toContainText('已重新生成');
  await send('举一个例子');
  await expect.poll(()=>count).toBe(3);
  await page.locator('.stop-btn').click();
  release();
  await expect(page.getByText('已手动停止')).toBeVisible();
  expect(await page.evaluate(()=>JSON.stringify(localStorage).includes('fixture'))).toBe(false);
  await page.getByRole('button',{name:'模型设置',exact:true}).click();
  await page.getByRole('button',{name:'清除配置与密钥'}).click();
  expect(await page.evaluate(()=>sessionStorage.getItem('suanmin_direct_llm_v1'))).toBeNull();
  expect(errors).toEqual([]);
});

test('device-only chat answers everyday outfit advice without a classical source', async ({page}) => {
  const requests=[];
  page.on('request', req=>{if(req.url().includes('/api/')) requests.push(req.url());});
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/#chat');
  const input=page.locator('textarea').last();
  await input.fill('我适合穿什么颜色的衣服');
  await input.press('Enter');
  const reply=page.locator('.answer-prose').last();
  await expect(reply).toContainText('藏青');
  await expect(reply).toContainText('肤色');
  await expect(reply).not.toContainText('资料不足');
  expect(requests).toEqual([]);
});

test('a second device imports encrypted data without an automatic sync',async ({browser})=>{
  const a=await browser.newPage(), b=await browser.newPage();
  const events=[];
  for (const p of [a,b]) {
    p.on('request',r=>{if (r.url().includes('/api/sync/')) events.push(r.method());});
    p.on('dialog',d=>d.accept());
    await p.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
    await p.goto('/');
    if (p===a) {
      await p.getByText('先看示例').click();
      await p.getByText('保存到本机').click();
      await expect(p.getByText('已存档')).toBeVisible();
    }
    await p.getByText('我的档案',{exact:true}).click();
    await expect(p.locator('.prof-card')).toHaveCount(p===a?1:0);
    await p.getByText('备份与隐私',{exact:true}).click();
    await p.getByLabel('备份口令').fill('test-only-password');
    await p.locator('.data-panel summary').click();
  }
  expect(events).toEqual([]);
  await a.getByText('生成同步码',{exact:true}).click();
  const key=await a.getByLabel('同步码',{exact:true}).inputValue();
  await a.getByText('上传快照',{exact:true}).click();
  await expect(a.locator('.data-panel [role=status]')).toContainText('已上传');
  await b.getByLabel('同步码',{exact:true}).fill(key);
  await b.getByText('下载并恢复',{exact:true}).click();
  await expect(b.locator('.data-panel [role=status]')).toContainText('已恢复');
  await b.reload();
  await expect(b.locator('.prof-card')).toContainText('示例命盘');
  await a.getByText('删除远端快照',{exact:true}).click();
  await expect(a.locator('.data-panel [role=status]')).toContainText('已删除');
  expect(events).toEqual(['PUT','GET','DELETE']);
  await Promise.all([a.close(),b.close()]);
});

test('a reset service keeps the browser snapshot available after a new profile is saved', async ({page}) => {
  const key = 'suanmin_vault_v1';
  const profile = {id:'old-profile-fixture', name:'旧档案示例', birth_date:'2000-01-01', calendar:'solar', is_primary:true};
  await page.addInitScript(({key, profile}) => {
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem(key, JSON.stringify({
      schema:'suanmin_v2_backup', profiles:[profile], reports:[], conversations:[], moods:[],
    }));
  }, {key, profile});
  page.on('dialog', d => d.accept());
  await page.goto('/');
  await page.getByRole('button',{name:'先看示例',exact:true}).click();
  await page.getByRole('button',{name:'保存到应用服务',exact:true}).click();
  await page.getByRole('link',{name:'查看档案',exact:true}).click();
  await expect(page.locator('.prof-card')).toHaveCount(1);
  await expect(page.getByText('此浏览器有服务端未显示的记录。')).toBeVisible();
  await page.getByRole('button',{name:'查看备份',exact:true}).click();
  await page.getByRole('button',{name:'恢复浏览器快照',exact:true}).click();
  await expect(page.locator('.data-panel [role=status]')).toContainText('已恢复');
  await page.getByRole('button',{name:/^命盘 \(/}).click();
  await expect(page.locator('.prof-card')).toHaveCount(2);
  await expect(page.locator('.prof-card').filter({hasText:'示例命盘'})).toContainText('主档案');
  const old = page.locator('.prof-card').filter({hasText:'旧档案示例'});
  await old.getByRole('button',{name:'删除',exact:true}).click();
  await expect(old).toHaveCount(0);
  await expect.poll(() => page.evaluate(key => JSON.parse(localStorage.getItem(key)).profiles.some(p => p.id === 'old-profile-fixture'), key)).toBe(false);
});

test.describe('cached release',()=>{
  test.use({serviceWorkers:'allow'});
  test('precache and reopen the knowledge reader offline',async ({page,context})=>{
    await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
    await page.goto('/');
    await page.evaluate(()=>navigator.serviceWorker.ready.then(()=>true));
    await expect.poll(()=>page.evaluate(()=>!!navigator.serviceWorker.controller)).toBe(true);
    await context.setOffline(true);
    await page.reload();
    await page.getByText('先看示例').click();
    await page.getByText(/查阅依据/).click();
    await expect(page.locator('.sources summary').first()).toBeVisible();
    await page.goto('/#knowledge');
    await expect(page.locator('.kb-studio')).toContainText('典籍');
    await page.goto('/privacy/');
    await expect(page.getByRole('heading',{level:1})).toBeVisible();
  });
});
