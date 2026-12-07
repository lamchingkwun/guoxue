/**
 * Interactive 4-Step Spotlight Onboarding Tour powered by Driver.js.
 * Highlights live DOM elements across desktop and mobile cleanly.
 */
import { driver } from 'driver.js';
import 'driver.js/dist/driver.css';

export function startSiteSpotlightTour({ onSwitchView } = {}) {
  if (typeof window === 'undefined') return;
  if (typeof onSwitchView === 'function') {
    onSwitchView('daily');
  }

  setTimeout(() => {
    const isMobile = window.innerWidth <= 768;
    const steps = [];

    const addIfFound = (selector, popover) => {
      if (document.querySelector(selector)) {
        steps.push({ element: selector, popover });
      }
    };

    addIfFound('[data-tour="daily-hero"]', {
      title: '① 每日运势与 3D 鎏金日签',
      description: '结合当前 24 节气与你的本命四柱，每天生成专属十神日签、幸运五行色、喜财方位与近七日能量走势。',
      side: 'bottom',
      align: 'center',
    });

    addIfFound('[data-tour="profile-card"]', {
      title: '② 一次建档 · 全站自动联动',
      description: '这里绑定你的主命盘档案（支持全国 394 座城市真太阳时与农历闰月），切换档案后全站七大工作台与 AI 对话自动同步。',
      side: 'bottom',
      align: 'start',
    });

    if (!isMobile) {
      addIfFound('[data-tour="sidebar-studios"]', {
        title: '③ 七大专业工作台随点随用',
        description: '从三盘对照（八字+占星+紫微）、百年大运山脉走势、全景年度报告、双人合盘到 78 张全息塔罗与国学百签，一站直达。',
        side: 'right',
        align: 'start',
      });
    } else {
      addIfFound('.mobile-bottom-bar', {
        title: '③ 底部五大高频入口一键切换',
        description: '在手机端可一键直达「今日运势 / 三盘对照 / 全景报告 / AI 对话 / 个人中心」，点击左上角可展开全部工作台。',
        side: 'top',
        align: 'center',
      });
    }

    addIfFound('[data-tour="topbar-controls"]', {
      title: '④ 玄夜星穹 · 东方声景 · 使用指南',
      description: '可随时切换「玄夜墨玉」暗黑星海模式、开启东方古琴/磬音声景，或在「偏好与模型」中调节三档动效强度。',
      side: 'bottom',
      align: 'end',
    });

    if (steps.length === 0) return;

    const drv = driver({
      showProgress: true,
      animate: true,
      allowClose: true,
      overlayColor: 'rgba(12, 22, 20, 0.62)',
      popoverClass: 'suanmin-driver-popover',
      nextBtnText: '下一步 →',
      prevBtnText: '← 上一步',
      doneBtnText: '开始探索 ✦',
      progressText: '第 {{current}} / {{total}} 步',
      steps,
    });
    drv.drive();
  }, 180);
}
