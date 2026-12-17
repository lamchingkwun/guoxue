import { test, expect } from '@playwright/test';

const button = (page, name) => page.getByRole('button', {name, exact: typeof name === 'string'});
const answer = page => page.locator('.answer-prose').last();

test.beforeEach(async ({page}) => {
  await page.addInitScript(() => {
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem('suanmin_skip_seal_v1','1');
  });
});

for (const local of [true, false]) {
  test('three-card draw to chat ' + (local ? 'on device' : 'with service'), async ({page}) => {
    if (local) await page.addInitScript(() => localStorage.setItem('suanmin_device_only', '1'));
    const requests = [];
    page.on('request', r => { if (r.url().includes('/api/chat/')) requests.push(r.url()); });
    await page.goto('/#divination');
    await page.locator('#tarot-q-input').fill('下周的答辩比赛结果如何');
    await button(page,/开始抽牌/).click();
    for (const n of [1,2,3]) {
      // Use the keyboard: physical cards in the fan partially overlap.
      await button(page,'第 ' + n + ' 张，背面，点击抽取').press('Enter');
      await button(page,/确定揭晓/).click();
      await expect(page.locator('.mini-zh')).toHaveCount(n);
    }
    const cards = await page.locator('.ir-top strong').allTextContents();
    expect(cards).toHaveLength(3);
    await button(page,'解读这组牌').click();
    await expect(answer(page)).toContainText('评委');
    for (const name of cards) await expect(answer(page)).toContainText(name);
    await expect(answer(page)).not.toContainText(/seed|资料不足|请补充/);
    expect(requests.length).toBe(local ? 0 : 1);
  });
}

test('the oracle answer refers to the very same lot and original question', async ({page}) => {
  await page.goto('/#divination');
  await button(page,'典籍抽签').click();
  await page.locator('.oracle-input').fill('接下来的面试该怎么准备');
  await button(page,'直接抽签').click();
  await expect(page.locator('.oc-source')).toBeVisible();
  const source = (await page.locator('.oc-source').innerText()).replace('——','').trim();
  await button(page,'解读这支签').click();
  await expect(answer(page)).toContainText('岗位');
  await expect(answer(page)).toContainText(source);
});

test('the cast carries all three hexagrams into the answer', async ({page}) => {
  await page.goto('/#divination');
  await button(page,'梅花易数').click();
  await page.locator('#mh-question').fill('我下周的面试该怎么准备');
  await button(page,'诚心起卦').click();
  await expect(page.locator('.hex-name')).toHaveCount(3);
  const names = await page.locator('.hex-name').allTextContents();
  await button(page,'解读这一卦').click();
  await expect(answer(page)).toContainText('岗位');
  for (const name of names) await expect(answer(page)).toContainText(name);
});

test('a timeout after drawing keeps the same lot and question on screen', async ({page}) => {
  await page.goto('/#divination');
  await button(page,'典籍抽签').click();
  await page.locator('.oracle-input').fill('下周的面试怎么准备');
  await button(page,'直接抽签').click();
  const source = (await page.locator('.oc-source').innerText()).replace('——','').trim();
  await page.route('**/api/chat/stream', route => route.fulfill({
    contentType:'text/event-stream', body:'data: {"type":"turn_complete","response":{"timed_out":true}}\n\n',
  }));
  await button(page,'解读这支签').click();
  await expect(answer(page)).toContainText('本机解读');
  await expect(answer(page)).toContainText('岗位');
  await expect(answer(page)).toContainText(source);
});
