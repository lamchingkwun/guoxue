import {test, expect} from '@playwright/test';

const stockQuestion = '示例股票适不适合现在入场';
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

test('a follow-up in chat keeps the original reading and leaves tools alone', async ({page}) => {
  await page.goto('/#divination');
  await page.getByRole('button',{name:'典籍抽签',exact:true}).click();
  await page.locator('.oracle-input').fill('模拟机器人比赛的项目答辩怎么准备');
  await page.getByRole('button',{name:'直接抽签',exact:true}).click();
  await page.getByRole('button',{name:'解读这支签'}).click();
  await expect(page.locator('.answer-prose').last()).toContainText('评委');
  await exchange(page, '用一句话说', /答辩/);
  await exchange(page, '举个例子', /开场/);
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
  await exchange(page, '为什么', /股价/);
  await expect(result).toContainText('不构成投资建议');
});
