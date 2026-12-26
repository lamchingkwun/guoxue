import {test, expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';

const button = (p,name) => p.getByRole('button',{name,exact:typeof name==='string'});
const panel = page => page.getByRole('dialog');
const note = page => page.locator('.notebook article');
const journal = page => button(page,/命理手记/).click();

test.beforeEach(async ({page}) => {
  await page.addInitScript(() => {
    localStorage.setItem('suanmin_motion_level_v1','minimal');
    localStorage.setItem('suanmin_skip_seal_v1','1');
  });
});

async function draw(page, spread, count) {
  await page.goto('/#divination');
  await page.locator('#tarot-q-input').fill('准备面试需要注意什么？');
  await page.locator('.spread-card').filter({hasText:spread}).click();
  await button(page,/开始抽牌/).click();
  for (let n=1; n<=count; n++) {
    await button(page,'第 '+n+' 张，背面，点击抽取').press('Enter');
    await button(page,/确定揭晓/).click();
    await expect(page.locator('.mini-zh')).toHaveCount(n);
  }
  await expect(page.locator('.ir-item')).toHaveCount(count);
  return page.locator('.ir-top strong').allTextContents();
}

for (const [spread,count] of [['单张牌',1],['二选一',3],['十字牌阵',5],['凯尔特十字',10]]) {
  test(spread+' retains the original card positions through follow-up and reload', async ({page}) => {
    await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
    await page.setViewportSize({width:390,height:844});
    const sent = [];
    page.on('request',r=>{if(r.url().includes('/api/chat/')) sent.push(r.url());});
    const cards = await draw(page,spread,count);
    expect(new Set(cards).size).toEqual(count);
    await button(page,'解读这组牌').click();
    const dialog = panel(page);
    await expect(dialog.locator('article')).toHaveCount(1);
    await dialog.getByLabel('追问').fill('第'+count+'张是什么意思？');
    await button(dialog,'发送').click();
    await expect(dialog.locator('article').last().locator('.answer-prose')).toContainText(cards.at(-1));
    await dialog.locator('.proof summary').last().click();
    await expect(dialog.locator('.proof p').last()).toContainText('第'+count+'张');
    await button(dialog,'收藏').click();
    await button(page,'关闭解读').click();
    await journal(page);
    await expect(note(page)).toHaveCount(1);
    await note(page).locator('summary').click();
    await page.getByLabel('后记',{exact:true}).fill('模拟面试已完成');
    await button(page,'部分吻合').click();
    await page.reload();
    await journal(page);
    await button(page,'只看收藏').click();
    await page.getByLabel('搜索手记').fill('模拟面试');
    await expect(note(page)).toContainText('部分吻合');
    await button(page,'回看与追问').click();
    await expect(dialog.locator('article')).toHaveCount(2);
    await dialog.locator('details.original summary').click();
    for(const card of cards) await expect(dialog.locator('.original')).toContainText(card);
    expect(sent).toEqual([]);
    expect(await dialog.evaluate(d=>d.scrollWidth-d.clientWidth)).toBeLessThanOrEqual(1);
  });
}

test('manual six-line cast, encrypted backup, deletion, restore and continued reading', async ({page})=>{
  await page.addInitScript(()=>localStorage.setItem('suanmin_device_only','1'));
  page.on('dialog',d=>d.accept());
  await page.goto('/#divination');
  await button(page,'六爻').click();
  await page.getByText('手动录入',{exact:true}).click();
  await page.getByLabel('六爻数值').fill('677777');
  await button(page,'排卦').click();
  await expect(page.locator('.lines h3')).toHaveText('天风姤 → 乾为天');
  await button(page,'解读此卦').click();
  await expect(panel(page)).toContainText('第1爻动');
  await button(page,'关闭解读').click();
  await page.goto('/#profile');
  const backups = ()=>page.getByText('备份与隐私',{exact:true}).first().click();
  await backups();
  await page.getByLabel('备份口令').fill('test-password-123');
  const file = page.waitForEvent('download');
  await button(page,'导出加密备份').click();
  const path = await (await file).path();
  expect(await readFile(path,'utf8')).not.toContain('天风姤');
  await journal(page);
  await button(note(page),'删除').click();
  await expect(note(page)).toHaveCount(0);
  await backups();
  await page.getByLabel('备份口令').fill('test-password-123');
  await page.locator('.data-panel input[type=file]').setInputFiles({name:'notes.json',mimeType:'application/json',buffer:await readFile(path)});
  await expect(page.locator('.data-panel [role=status]')).toContainText('已恢复');
  await page.reload();
  await journal(page);
  await button(page,'回看与追问').click();
  await panel(page).getByLabel('追问').fill('初爻怎么看？');
  await button(panel(page),'发送').click();
  await expect(panel(page).locator('article').last()).toContainText('老阴');
});

test('old notes migrate once without inventing missing cards',async ({page})=>{
  await page.addInitScript(()=>{
    localStorage.setItem('suanmin_device_only','1');
    if(!sessionStorage.getItem('migrated')) {
      localStorage.setItem('suanmin_divination_journal_v1:device',JSON.stringify([{
        id:'div-legacy',kind:'tarot',title:'旧牌阵',question:'面试',summary:'过去 · 星星（正位）',
        dateStr:'2026-01-01',createdAt:1767225600000,verifiedAt:null,verifiedOutcome:null,
      }]));
      sessionStorage.setItem('migrated','1');
    }
  });
  await page.goto('/#divination');
  await journal(page);
  await expect(note(page)).toContainText('旧牌阵');
  await expect.poll(()=>page.evaluate(()=>localStorage.getItem('suanmin_divination_journal_v1:device'))).toBeNull();
  await page.reload();
  await journal(page);
  await expect(note(page)).toHaveCount(1);
  await button(page,'查看摘要').click();
  await expect(panel(page)).toContainText('过去 · 星星（正位）');
  await expect(panel(page).getByLabel('追问')).toHaveCount(0);
});

test('model receives only reading evidence and history, no private journal annotations',async ({page})=>{
  const inputs=[];
  await page.route('**/api/chat/reading',async route=>{
    inputs.push(route.request().postDataJSON());
    await route.fulfill({json:{reply:'这次记录的重点是醒来时的感受。[F2]'}});
  });
  await page.goto('/#divination');
  await button(page,'梦境').click();
  await page.getByLabel('梦境',{exact:true}).fill('梦见海边有一座桥');
  await page.getByLabel('醒来后的感受').fill('轻松');
  await button(page,'保存并解读').click();
  await expect(panel(page)).toContainText('AI 解读');
  await button(page,'关闭解读').click();
  await journal(page);
  await note(page).locator('summary').click();
  await page.getByLabel('后记',{exact:true}).fill('我的私密后记');
  await button(page,'回看与追问').click();
  await panel(page).getByLabel('追问').fill('为什么？');
  await button(panel(page),'发送').click();
  await expect(panel(page).locator('article')).toHaveCount(2);
  expect(inputs).toHaveLength(2);
  expect(inputs[1].history).toHaveLength(1);
  expect(inputs[1].evidence).toEqual(inputs[0].evidence);
  expect(JSON.stringify(inputs)).not.toMatch(/我的私密后记|snapshot|apiKey|baseUrl/);
});

test('surname and given name strokes are calculated before reading', async ({page})=>{
  await page.goto('/#divination');
  await button(page,'姓名').click();
  await page.getByLabel('姓名',{exact:true}).fill('王小明');
  await page.getByLabel('各字笔画').fill('4 3');
  await expect(button(page,'保存并解读')).toBeDisabled();
  await page.getByLabel('各字笔画').fill('4 3 8');
  await expect(page.locator('.reflect output')).toContainText('天格 5 人格 7 地格 11 外格 9 总格 15');
  await button(page,'保存并解读').click();
  await expect(panel(page)).toContainText('人格取姓末字');
});


for (const [view,action,expected] of [
  ['daily','日签依据',/民俗评分/],
  ['almanac','AI 典籍解读',/宜.*忌/],
  ['fortune',/向 AI 解读此大运/,/大运/],
  ['natal','对照解读',/日主/],
  ['report',/针对本节向 AI 追问/,/性格/],
  ['knowledge','解读此段',/典籍摘录/],
  ['synastry','AI 深度合盘解读',/甲方.*太阳/],
]) {
  test('evidence and local follow-up · '+view,async ({page})=>{
    const errors = [];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto('/#'+(view==='fortune'?'natal':view));
    if (view==='report') await button(page,'生成报告').click();
    if (view==='knowledge') await button(page,/分段阅读/).first().click();
    if (view==='fortune') {
      await button(page,'立即排盘').click();
      await button(page,'保存到个人中心').click();
      await expect(page.locator('.perm-ok-banner')).toContainText('已保存');
      await page.goto('/#fortune');
    }
    if (view==='natal') {
      await page.locator('.range summary').click();
      await button(page,'对照四柱').click();
      await expect(page.locator('.range tbody tr')).toHaveCount(2);
      await expect(page.locator('.range tbody')).toContainText('15:00–16:59');
      await button(page,'立即排盘').click();
      await expect(page.locator('.axes')).toContainText('命宫');
    }
    if (view==='synastry') {
      for(const [i,side] of ['A','B'].entries()) {
        for(const [key,value] of [['birth_date','199'+i+'-06-11'],['birth_time','08:00']]) {
          const field = page.locator('#person'+side+'-'+key);
          await field.fill(value);
          await field.blur();
        }
      }
      await button(page,'计算合盘').click();
    }
    await button(page,action).first().click();
    const dialog=panel(page);
    await expect(dialog.locator('article')).toHaveCount(1);
    const proofs=dialog.locator('.proof');
    await expect(proofs.first()).toBeVisible();
    await expect(proofs.filter({hasText:expected}).first()).toHaveCount(1);
    await proofs.first().locator('summary').click();
    await expect(proofs.first().locator('p').first()).toBeVisible();
    await expect(dialog).not.toContainText(/undefined|null|\[object Object\]|NaN/);
    await dialog.getByLabel('追问').fill('用一句话说');
    await button(dialog,'发送').click();
    await expect(dialog.locator('article').last().locator('.proof').first()).toBeVisible();
    await expect(dialog.locator('article')).toHaveCount(2);
    await button(dialog,'关闭解读').click();
    expect(errors).toEqual([]);
  });
}

test('deleting a pending entry prevents a late reply from restoring it',async ({page})=>{
  page.on('dialog',d=>d.accept());
  let release;
  const delayed = new Promise(resolve=>{release=resolve});
  await page.route('**/api/chat/reading',async route=>{
    await delayed;
    await route.fulfill({json:{reply:'稍后再回顾这段感受。[F1]'}}).catch(()=>{});
  });
  await page.goto('/#divination');
  await button(page,'梦境').click();
  await page.getByLabel('梦境',{exact:true}).fill('梦见一条蜿蜒的小路');
  const started=page.waitForRequest('**/api/chat/reading');
  await button(page,'保存并解读').click();
  await started;
  await button(page,'关闭解读').click();
  await journal(page);
  await button(note(page),'删除').click();
  await expect(note(page)).toHaveCount(0);
  release();
  await page.reload();
  await journal(page);
  await expect(page.locator('.notebook')).toContainText('可以在这里回看');
  await expect(note(page)).toHaveCount(0);
  await expect(page.locator('.finished')).toHaveCount(0);
});
