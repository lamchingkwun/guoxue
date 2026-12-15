export const elements = ['木', '火', '土', '金', '水'];
export const languageCodes = ['zh-CN', 'zh-Hant', 'en'];
export const routes = ['daily','natal','fortune','synastry','almanac','divination','profile','knowledge','report','chat','admin'];
export const meanings = {
  木: ['生长', '生長', 'Growth', '选一件想慢慢做好的小事，今天能从哪一步开始？', '選一件想慢慢做好的小事，今天能從哪一步開始？', 'What is one small step you can take toward something you want to grow?'],
  火: ['表达', '表達', 'Expression', '今天有哪句话，值得直接而温和地说出来？', '今天有哪句話，值得直接而溫和地說出來？', 'What could you say more openly and kindly today?'],
  土: ['安定', '安定', 'Grounding', '今天如果只完成一件事，哪一件能让你更踏实？', '今天如果只完成一件事，哪一件能讓你更踏實？', 'Which one task would leave you feeling more grounded today?'],
  金: ['取舍', '取捨', 'Clarity', '哪件事可以先放下，为重要的安排留出时间？', '哪件事可以先放下，為重要的安排留出時間？', 'What could you set aside to make room for something important?'],
  水: ['变通', '變通', 'Adaptability', '换一种做法之前，你还想听听谁的意见？', '換一種做法之前，你還想聽聽誰的意見？', 'Whose perspective would help you try a different approach?'],
};
export const elementNames = ['Wood', 'Fire', 'Earth', 'Metal', 'Water'];
export function readingText(element, topic, index) {
  const entry = meanings[element];
  if (!elements.includes(element)) return '';
  if (topic === 'study') return [
    '在传统干支中，' + element + '对应的天干是' + ['甲乙','丙丁','戊己','庚辛','壬癸'][elements.indexOf(element)] + '。你能在四柱中找出它们吗？',
    '在傳統干支中，' + element + '對應的天干是' + ['甲乙','丙丁','戊己','庚辛','壬癸'][elements.indexOf(element)] + '。你能在四柱中找出它們嗎？',
    'Look for ' + ['甲 and 乙','丙 and 丁','戊 and 己','庚 and 辛','壬 and 癸'][elements.indexOf(element)] + ' in a chart. These stems represent ' + elementNames[elements.indexOf(element)] + '.',
  ][index];
  return entry[index + 3];
}

export const glossary = {
  日主: '出生日的天干，也就是日柱的第一个字。用它作参照，比较其他干支。',
  月令: '月柱的地支。排盘时按节气分月，和农历月份的起点可能不同。',
  十神: '把其他天干与日主的生克关系、阴阳异同归成十类。',
  大运: '传统排盘里约十年为一段的时间标记。起点与排列方向取决于历法规则。',
  流年: '用某一年的干支与本命盘比较，通常从立春分界。',
  流月: '按节气划分月份并比较干支，和公历月份不同。',
  流日: '将指定日期的干支与出生时的干支比较。',
  命宫: '紫微斗数里用出生月份和时辰定位的宫位。',
  身宫: '紫微斗数中与某个宫位重合的辅助观察位置。',
  相位: '星盘上两颗天体之间的角度关系。',
  上升星座: '出生时东方地平线与黄道相交处所在的星座，受时间与地点影响。',
  建除: '传统历书按日循环的十二种民俗标记。',
  冲煞: '干支关系与方位的民俗说法，不能用于判断真实风险。',
  元素尊贵: '塔罗的一种读法，根据相邻牌的元素关系讨论主题强弱。',
  逆位: '牌面相对观察者倒置。解读随牌阵和流派而异。',
};
