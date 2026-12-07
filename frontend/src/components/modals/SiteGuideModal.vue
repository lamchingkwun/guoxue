<script setup>
import { ref } from 'vue';
import { startSiteSpotlightTour } from '../../utils/vfx/siteTour.js';

defineProps({
  open: { type: Boolean, default: false },
  hasProfile: { type: Boolean, default: false },
});

const emit = defineEmits(['close', 'navigate']);
const activeTab = ref('quickstart'); // 'quickstart' | 'modules' | 'tips'

function runTour() {
  emit('close');
  startSiteSpotlightTour({
    onSwitchView: (v) => emit('navigate', v),
  });
}

const QUICK_STEPS = [
  {
    num: '01',
    title: '建立并保存你的主命盘',
    badge: '只需 1 次',
    desc: '输入公历或农历出生年月日、时间与出生城市（不知时辰可勾「时辰未知」），系统将一次性精确排出四柱八字、西洋占星与紫微斗数三盘，并永久同步至个人中心。',
    cta: '前往建立 / 查看命盘',
    target: 'profile',
  },
  {
    num: '02',
    title: '按当下需求打开对应工作台',
    badge: '7 大工具即点即算',
    desc: '看今日节奏去「今日运势」，查十年大运/流年/流月/流日去「大运行运」，挑办事吉日去「黄历择日」，求国学百签/韦特78张塔罗/梅花易数去「灵感占卜」，看关系默契去「双人合盘」，生成年度长卷去「全景报告」。',
    cta: '体验四维大运行运',
    target: 'fortune',
  },
  {
    num: '03',
    title: '结合 50 篇原典与 AI 深度对话',
    badge: '先算后答 · 出处可核',
    desc: '任意工作台均可一键进入「AI 对话」延伸追问。系统先调用历法/星历规则计算，再检索 50 篇经典典籍（687 条溯源切片）逐条核验后以通俗白话回答；点击文中 [1] 角标可直接核对典籍原文。',
    cta: '前往 AI 深度对话',
    target: 'chat',
  },
];

const MODULE_CARDS = [
  {
    key: 'daily',
    name: '今日运势',
    tag: '每日必看',
    when: '早上安排日程、查看七日能量曲线与心情应验记录',
    how: '支持按八字日签 / 占星天象 / 黄历宜忌三视图切换，点击顶部 7 日条瞬切查看每日节奏。',
  },
  {
    key: 'natal',
    name: '三盘对照',
    tag: '核心排盘',
    when: '全面认识自己的性格底色、天赋优势与五行/星盘/紫微十二宫',
    how: '输入一次生辰同步排定八字、西洋星盘与紫微斗数，支持真太阳时校准与时辰校对辅助。',
  },
  {
    key: 'fortune',
    name: '大运行运',
    tag: '四维联动',
    when: '规划人生十年大运、流年走势、每月节气节奏与具体某日安排',
    how: '点选「十年大运 → 十年流年 → 十二流月 → 逐日流日历」，同步联动西洋占星当日行运与太阳弧。',
  },
  {
    key: 'report',
    name: '全景报告',
    tag: '年度长卷',
    when: '想要一份结构完整、适合收藏或打印的年度综合命理报告',
    how: '一键合成三盘总览、年度四维运势、月度热力图与典籍溯源建议，支持长图/PDF 导出。',
  },
  {
    key: 'divination',
    name: '灵感占卜',
    tag: '百签·塔罗·梅花',
    when: '面对具体纠结与抉择，希望通过仪式感梳理思路与行动方向',
    how: '内置「78 张韦特塔罗（支持全牌/大牌与切牌）」「梅花易数（时间/双数/文字起卦）」「国学百签（完整周易64卦+36典籍）」。',
  },
  {
    key: 'almanac',
    name: '黄历择日',
    tag: '结合本命避冲',
    when: '搬家、签约、出行、动土、婚嫁前筛选传统黄道吉日',
    how: '不仅查老黄历宜忌与建除十二神，更自动比对你的本命生肖与日柱，提示是否冲克个人命盘。',
  },
  {
    key: 'synastry',
    name: '双人合盘',
    tag: '关系说明书',
    when: '了解与伴侣、朋友或合伙人的性格互补、沟通雷区与磨合建议',
    how: '支持直接导入个人中心亲友档案，同步输出八字五行互补与西洋比较盘相位解读。',
  },
  {
    key: 'knowledge',
    name: '典籍知识库',
    tag: '50 篇 · 687 切片',
    when: '查《穷通宝典》《紫微斗数全书》《协纪辨方书》《周易》与塔罗占星原文',
    how: '支持按体系浏览阅读、混合语义检索，并支持自行新增/修订本地参考典籍并实时重建索引。',
  },
];

function go(target) {
  emit('navigate', target);
  emit('close');
}
</script>

<template>
  <div v-if="open" class="guide-overlay" @click.self="emit('close')">
    <div class="guide-modal" role="dialog" aria-modal="true" aria-labelledby="guide-modal-title">
      <header class="gm-head">
        <div>
          <span class="gm-kicker">使用教程 · 功能导览</span>
          <h3 id="guide-modal-title">国学命理智能体 · 全站使用指南</h3>
        </div>
        <button type="button" class="gm-close" aria-label="关闭指南" @click="emit('close')">×</button>
      </header>

      <nav class="gm-tabs">
        <button type="button" :class="{ active: activeTab === 'quickstart' }" @click="activeTab = 'quickstart'">
          三步快速上手
        </button>
        <button type="button" :class="{ active: activeTab === 'modules' }" @click="activeTab = 'modules'">
          全站八大模块速查
        </button>
        <button type="button" :class="{ active: activeTab === 'tips' }" @click="activeTab = 'tips'">
          进阶技巧与数据防丢
        </button>
      </nav>

      <div class="gm-body">
        <!-- TAB 1: 3-Step Quickstart -->
        <div v-if="activeTab === 'quickstart'" class="qs-list">
          <article v-for="st in QUICK_STEPS" :key="st.num" class="qs-card">
            <div class="qs-num">{{ st.num }}</div>
            <div class="qs-content">
              <div class="qs-top">
                <h4>{{ st.title }}</h4>
                <span class="qs-badge">{{ st.badge }}</span>
              </div>
              <p>{{ st.desc }}</p>
              <button type="button" class="qs-go-btn" @click="go(st.target)">
                {{ st.cta }} →
              </button>
            </div>
          </article>
        </div>

        <!-- TAB 2: 8 Modules Directory -->
        <div v-else-if="activeTab === 'modules'" class="mod-grid">
          <button
            v-for="m in MODULE_CARDS"
            :key="m.key"
            type="button"
            class="mod-card"
            @click="go(m.key)"
          >
            <div class="mc-top">
              <strong>{{ m.name }}</strong>
              <span class="mc-tag">{{ m.tag }}</span>
            </div>
            <div class="mc-when"><b>适合场景：</b>{{ m.when }}</div>
            <div class="mc-how"><b>使用方式：</b>{{ m.how }}</div>
          </button>
        </div>

        <!-- TAB 3: Pro Tips & Data Durability -->
        <div v-else class="tips-stack">
          <section class="tip-box">
            <h4>1. 开启新对话时，如何免重复输入生辰？</h4>
            <p>
              点击左侧「+ 开启新对话」后，直接在页面右侧「当前会话命盘」顶部的「导入命盘」下拉框选择已保存的个人/亲友档案，即可立即沿用该命盘进行提问或抽塔罗牌盘共鸣。
            </p>
          </section>
          <section class="tip-box">
            <h4>2. 三种 AI 解读人设与玄夜护眼模式</h4>
            <p>
              在 AI 对话输入框左下角可随时切换「温润陪伴师（温和共情）」「典籍学者（引经据典）」「行动顾问（直给策略）」三种风格；顶部栏右上角「玄夜 / 日间」可一键切换暗黑与宣纸主题。
            </p>
          </section>
          <section class="tip-box highlight">
            <h4>3. 个人中心数据如何防丢与跨设备迁移？</h4>
            <p>
              系统已开启<strong>「后端数据库 + 当前浏览器防丢保险箱」双写自动同步</strong>：即便网站更新或云端容器重启，重新打开页面也会自动把你的命盘档案、全景报告与收藏无缝恢复。如需换手机/换电脑使用，可在「个人中心 → 备份与隐私」一键导出 JSON 备份并在新设备导入。
            </p>
          </section>
          <section class="tip-box">
            <h4>4. 理性边界与文化定位</h4>
            <p>
              本站所有八字、紫微、占星、黄历与塔罗推演均严格遵守确定性历法/星历计算与古典典籍溯源，用于<strong>传统文化学习、自我觉察与日常规划参考，不替代医疗、法律、投资决策</strong>。
            </p>
          </section>
        </div>
      </div>

      <footer class="gm-foot">
        <span class="gm-note">随时可点击页面顶部栏「使用指南」再次查看本教程</span>
        <div class="gm-foot-acts">
          <button type="button" class="btn-outline" @click="runTour">启动页面聚光灯导览 →</button>
          <button v-if="!hasProfile" type="button" class="btn-solid" @click="go('profile')">
            立即建立我的主档案
          </button>
          <button type="button" class="btn-outline" @click="emit('close')">我知道了</button>
        </div>
      </footer>
    </div>
  </div>
</template>

<style scoped>
.guide-overlay {
  position: fixed;
  inset: 0;
  z-index: 95;
  background: rgba(12, 20, 19, 0.56);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.guide-modal {
  width: min(820px, 100%);
  max-height: 88vh;
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  border-radius: 18px;
  box-shadow: var(--shadow-modal);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  animation: fade-rise 0.2s var(--ease-spring);
}

.gm-head {
  padding: 18px 22px 14px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.gm-kicker {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--jade-700);
}

.gm-head h3 {
  margin: 2px 0 0;
  font-size: 18px;
  font-family: var(--font-serif);
  color: var(--jade-950);
}

.gm-close {
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  color: var(--ink-500);
  width: 30px;
  height: 30px;
  border-radius: 999px;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.gm-close:hover {
  border-color: var(--jade-700);
  color: var(--ink-900);
}

.gm-tabs {
  display: flex;
  gap: 6px;
  padding: 10px 22px;
  background: var(--bg-subtle);
  border-bottom: 1px solid var(--border-hairline);
  flex-wrap: wrap;
}

.gm-tabs button {
  border: 1px solid transparent;
  background: transparent;
  color: var(--ink-500);
  font-size: 13px;
  font-weight: 500;
  padding: 6px 14px;
  border-radius: 999px;
  cursor: pointer;
}

.gm-tabs button.active {
  background: var(--bg-surface);
  color: var(--jade-950);
  border-color: var(--border-strong);
  font-weight: 600;
}

.gm-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 18px 22px;
}

.qs-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.qs-card {
  display: flex;
  gap: 14px;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  padding: 15px 16px;
}

.qs-num {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 15px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.qs-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qs-top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.qs-top h4 {
  margin: 0;
  font-size: 15px;
  color: var(--ink-900);
}

.qs-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--jade-50);
  color: var(--jade-700);
  border: 1px solid var(--border-hairline);
}

.qs-content p {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-700);
}

.qs-go-btn {
  align-self: flex-start;
  margin-top: 2px;
  border: none;
  background: transparent;
  color: var(--jade-700);
  font-size: 12.5px;
  font-weight: 600;
  padding: 0;
  cursor: pointer;
}

.qs-go-btn:hover {
  text-decoration: underline;
}

.mod-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.mod-card {
  text-align: left;
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.14s var(--ease-spring);
}

.mod-card:hover {
  border-color: var(--jade-700);
  transform: translateY(-1px);
}

.mc-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.mc-top strong {
  font-size: 14px;
  color: var(--jade-950);
}

.mc-tag {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--jade-100);
  color: var(--jade-900);
  font-weight: 600;
}

.mc-when,
.mc-how {
  font-size: 12.2px;
  line-height: 1.55;
  color: var(--ink-700);
}

.mc-when b,
.mc-how b {
  color: var(--ink-900);
  font-weight: 600;
}

.tips-stack {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tip-box {
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  padding: 13px 16px;
}

.tip-box.highlight {
  background: var(--tint-almanac-bg);
  border-color: var(--tint-almanac-border);
}

.tip-box h4 {
  margin: 0 0 5px;
  font-size: 13.5px;
  color: var(--jade-950);
}

.tip-box p {
  margin: 0;
  font-size: 12.8px;
  line-height: 1.7;
  color: var(--ink-700);
}

.gm-foot {
  padding: 12px 22px;
  border-top: 1px solid var(--border-hairline);
  background: var(--bg-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.gm-note {
  font-size: 12px;
  color: var(--ink-500);
}

.gm-foot-acts {
  display: flex;
  gap: 8px;
}

.btn-solid {
  border: none;
  background: var(--jade-900);
  color: #fff;
  border-radius: 9px;
  padding: 7px 15px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.btn-outline {
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--ink-700);
  border-radius: 9px;
  padding: 7px 14px;
  font-size: 13px;
  cursor: pointer;
}

@media (max-width: 680px) {
  .guide-scrim {
    padding: 10px;
  }
  .guide-modal {
    max-height: 90dvh;
    border-radius: 16px;
  }
  .gm-head,
  .gm-body,
  .gm-foot {
    padding-left: 14px;
    padding-right: 14px;
  }
  .gm-tabs {
    padding-left: 12px;
    padding-right: 12px;
    overflow-x: auto;
    flex-wrap: nowrap;
  }
  .gm-tabs button {
    flex-shrink: 0;
    white-space: nowrap;
  }
  .mod-grid {
    grid-template-columns: 1fr;
  }
}
</style>
