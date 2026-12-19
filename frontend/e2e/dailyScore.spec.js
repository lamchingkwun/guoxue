import { test, expect } from '@playwright/test';

for (const device of [false, true]) {
  test('daily score explains its total · ' + (device ? 'device' : 'service'), async ({page}) => {
    await page.clock.setFixedTime(new Date('2026-12-19T12:00:00+08:00'));
    await page.addInitScript(local => {
      localStorage.setItem('suanmin_skip_seal_v1', '1');
      localStorage.setItem('suanmin_motion_level_v1', 'rich');
      if (local) localStorage.setItem('suanmin_device_only', '1');
    }, device);
    const requests = [];
    page.on('request', r => { if (r.url().includes('/api/chat/')) requests.push(r.url()); });
    await page.setViewportSize(device ? {width:375,height:812} : {width:1707,height:900});
    await page.goto('/#daily');
    const ring = page.locator('.gauge-btn');
    const detail = page.getByRole('region', {name:'评分依据'});
    await expect(ring).toHaveAccessibleName(new RegExp((device ? 79 : 84) + ' 分'));
    await ring.locator('.gauge-unit').click();
    await expect(ring).toHaveAttribute('aria-expanded','true');
    await expect(detail).toBeVisible();
    await expect(detail).toContainText('基础分');
    await expect(detail).toContainText('玉堂');
    await expect(detail).toContainText(device ? '76 + 3 = 79' : '68 + 9 + 7 = 84');
    if (!device) await expect(detail).toContainText('半合');
    await expect(detail).toBeInViewport();
    if (process.env.CAPTURE_SCORE) await page.locator('.sanctuary-hero').screenshot({
      path:'../.preview/score-' + (device ? 'mobile' : 'desktop') + '.png', animations:'disabled',
    });
    await ring.press('Escape');
    await expect(detail).toBeHidden();
    await ring.press('Enter');
    await expect(detail).toBeVisible();
    await ring.click();
    await expect(detail).toBeHidden();
    await ring.press('Space');
    await expect(detail).toBeVisible();
    await expect(page.locator('.gauge-btn')).toHaveAttribute('aria-controls', await detail.getAttribute('id'));
    await page.locator('.ribbon-pill:not(.active)').first().click();
    await expect(ring).toHaveAttribute('aria-expanded','false');
    await expect(detail).toBeHidden();
    expect(requests).toEqual([]);
  });
}

test('daily score distinguishes no adjustments from a capped total', async ({page}) => {
  await page.addInitScript(() => {
    localStorage.setItem('suanmin_device_only','1');
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem('suanmin_skip_seal_v1','1');
  });
  await page.setViewportSize({width: 320, height: 640});
  for (const [date, expected] of [['2026-12-21','无加减分'], ['2027-01-03','上限']]) {
    await page.clock.setFixedTime(new Date(date + 'T12:00:00+08:00'));
    await page.goto('/?day=' + date + '#daily');
    await page.locator('.gauge-btn').click();
    const panel = page.getByRole('region', {name:'评分依据'});
    await expect(panel).toContainText(expected);
    if (date === '2027-01-03') {
      await expect(panel).toContainText('100');
      await expect(panel).toContainText('96');
    }
    expect(await panel.evaluate(el => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    await panel.getByRole('button',{name:'收起评分依据'}).click();
    await expect(page.locator('.gauge-btn')).toBeFocused();
  }
});
