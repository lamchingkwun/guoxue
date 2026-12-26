import {test, expect} from '@playwright/test';

const stockQuestion = '示例股票适不适合现在入场';
const button = (page,name) => page.getByRole('button',{name,exact:typeof name==='string'});
const question = page => page.getByLabel('问题', {exact:true});
async function exchange(page, text, expected) {
  const before = await page.locator('.assistant-msg').count();
  await question(page).fill(text);
  await question(page).press('Enter');
  const reply = page.locator('.assistant-msg').nth(before);
  await expect(reply.locator('.answer-prose')).toContainText(expected);
  await expect(reply.locator('.workflow-box')).toHaveCount(0);
  await expect(reply).not.toContainText(/资料不足|八字典籍检索|大运与流年走势|交互工作台联动|11 月 28 日/);
}

for (const local of [true, false]) {
  test('capabilities, investing, why and switching topics · ' + (local ? 'device' : 'service'), async ({page}) => {
    await page.addInitScript(onlyDevice => {
      localStorage.setItem('suanmin_motion_level_v1','minimal');
      localStorage.setItem('suanmin_skip_seal_v1','1');
      if (onlyDevice) localStorage.setItem('suanmin_device_only','1');
    }, local);
    const sent = [];
    page.on('request', r => {if (r.url().includes('/api/chat/')) sent.push(r.postData());});
    await page.setViewportSize({width:619, height:615});
    await page.goto('/#chat');
    await exchange(page, '你能算命吗', /八字.*出生/);
    await exchange(page, stockQuestion, /估值/);
    await exchange(page, '为什么', /股价|估值/);
    await expect(page.locator('.answer-prose').last()).toContainText('不构成投资建议');
    await exchange(page, '明天要答辩，有点紧张', /评委|上台/);
    await expect(page.locator('.answer-prose').last()).not.toContainText('免责声明');
    await exchange(page, '我怕忘词', /第一句/);
    await exchange(page, '谢谢你', '不客气');
    expect(sent.some(body => body.includes('示例股票'))).toBe(!local);
    if (local) expect(sent).toHaveLength(0);
    await expect(page.locator('.stop-btn')).toHaveCount(0);
  });
}

async function askReading(page, text, expected) {
  const panel = page.getByRole('dialog');
  const before = await panel.locator('article').count();
  const field = panel.getByLabel('追问');
  await field.fill(text);
  await field.press('Enter');
  const reply = panel.locator('article').nth(before).locator('.answer-prose');
  await expect(reply).toContainText(expected);
  return reply;
}

test('a reading follow-up keeps the original lot and leaves normal chat independent', async ({page}) => {
  await page.goto('/#divination');
  await page.getByRole('button',{name:'典籍抽签',exact:true}).click();
  await page.locator('.oracle-input').fill('模拟机器人比赛的项目答辩怎么准备');
  await page.getByRole('button',{name:'直接抽签',exact:true}).click();
  await page.getByRole('button',{name:'解读这支签'}).click();
  await expect(page.locator('.answer-prose').last()).toContainText('评委');
  await askReading(page, '用一句话说', /答辩/);
  await askReading(page, '举个例子', /开场/);
  await page.getByRole('button',{name:'关闭解读'}).click();
  await page.goto('/#chat');
  await expect(page.locator('.assistant-msg')).toHaveCount(0);
  await question(page).fill('甲木生于酉月怎么调候');
  await question(page).press('Enter');
  await expect(page.locator('.assistant-msg').last().locator('.source-chip').first()).toBeVisible();
});

test('a stock question keeps the real lot, then follows up with just one notice', async ({page}) => {
  await page.goto('/#divination');
  await page.getByRole('button',{name:'典籍抽签',exact:true}).click();
  await page.locator('.oracle-input').fill(stockQuestion);
  await page.getByRole('button',{name:'直接抽签',exact:true}).click();
  const source = (await page.locator('.oc-source').innerText()).replace('——','').trim();
  await page.getByRole('button',{name:'解读这支签'}).click();
  const result = page.locator('.answer-prose').last();
  await expect(result).toContainText(source);
  await expect(result).toContainText('估值');
  expect((await result.innerText()).split('免责声明')).toHaveLength(2);
  const next = await askReading(page, '为什么', /股价/);
  await expect(next).toContainText('不构成投资建议');
  expect((await next.innerText()).split('免责声明')).toHaveLength(2);
});


const invite = '下个星期想约以前的老师（现任科技公司员工）吃饭，在香港，约什么时候更好？想请他介绍实习，只要和 agent 相关就行。';

for (const device of [true,false]) {
test('attached chart stays out of a practical invitation and a follow-up · '+(device?'device':'service'), async ({page})=>{
  if (device) await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  await page.goto('/#profile');
  await button(page,/新增个人/).click();
  await page.getByLabel('档案称呼').fill('示例用户');
  await button(page,'保存档案').click();
  await expect(page.locator('.prof-card').filter({hasText:'示例用户'})).toBeVisible();
  await page.goto('/#chat');
  const requests=[];
  page.on('request', r=>{if(r.url().endsWith('/api/chat/stream'))requests.push(r.postDataJSON().message);});
  await question(page).fill('@');
  await page.locator('.mp-item').filter({hasText:'示例用户'}).first().click();
  await expect(page.locator('.attached-mentions-bar')).toBeVisible();
  await expect(question(page)).toHaveValue('@示例用户 ');
  await question(page).press('End');
  await page.keyboard.insertText(invite);
  await question(page).press('Enter');
  await expect(page.locator('.user-bubble').last()).toHaveText(invite);
  const reply = page.locator('.assistant-msg').last();
  await expect(reply).toContainText(/周三.*周六/);
  await expect(reply).toContainText('智能体方向的实习');
  await expect(reply.locator('.workflow-box')).toHaveCount(0);
  await expect(reply).not.toContainText(/四柱|排盘|典籍/);
  await expect(page.locator('.attached-mentions-bar')).toHaveCount(0);
  await exchange(page,'为什么？',/直接选/);
  expect(requests).toEqual(device?[]:[invite,'为什么？']);
});
}

test('a dropped connection keeps the invitation available for a local follow-up',async ({page})=>{
  await page.route('**/api/chat/stream',r=>r.abort());
  await page.goto('/#chat');
  await exchange(page,invite,/周三.*周六/);
  const reply = page.locator('.assistant-msg').last();
  await expect(reply.getByRole('status')).toContainText('离线参考');
  await expect(button(reply,'重试')).toBeVisible();
  await exchange(page,'为什么？',/直接选/);
});

test('a service quota response is actionable without exposing upstream details', async ({page})=>{
  await page.route('**/api/chat/stream',r=>r.fulfill({status:429,json:{detail:'private upstream detail'}}));
  await page.goto('/#chat');
  await exchange(page,'写一首关于月亮的诗',/请求过于频繁|请求较多/);
  const reply = page.locator('.assistant-msg').last();
  await expect(reply).not.toContainText('private upstream');
  await expect(button(reply,'重试')).toBeVisible();
});

test('a temporary model failure offers a retry that sends only the same question', async ({page})=>{
  const sent=[];
  await page.route('**/api/chat/stream',async route=>{
    sent.push(route.request().postDataJSON().message);
    const response = sent.length===1 ? {reply:'模型没有返回正文，请重试。',chat_fallback:'empty'} : {reply:'从第一段开始。'};
    await route.fulfill({contentType:'text/event-stream',body:'data: '+JSON.stringify({type:'turn_complete',response:{conversational:true,...response}})+'\n\n'});
  });
  await page.goto('/#chat');
  const stored = page.waitForResponse(r=>r.url().endsWith('/api/app/conversations') && r.request().method()==='POST');
  await exchange(page,'请帮我写一个科幻故事','没有返回正文');
  expect((await stored).ok()).toBe(true);
  await page.reload();
  await page.locator('.assistant-msg').last().getByRole('button',{name:'重试'}).click();
  await expect(page.locator('.assistant-msg').last()).toContainText('从第一段开始');
  expect(sent).toEqual(['请帮我写一个科幻故事','请帮我写一个科幻故事']);
});
