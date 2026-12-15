import { createApp } from 'vue';
import { createPinia } from 'pinia';
import Start from './Start.vue';
import { installApiFetchInterceptor } from './utils/api.js';
import './styles/theme.css';
import './styles/markdown.css';

installApiFetchInterceptor();

const app = createApp(Start);
app.use(createPinia());
app.mount('#app');

function offerUpdate(worker) {
  if (!worker || !navigator.serviceWorker.controller || document.getElementById('app-update')) return;
  let lang = document.documentElement.lang;
  try { lang = localStorage.getItem('suanmin_language') || lang; } catch { /* storage disabled */ }
  const [message, accept, later] = {
    en: ['Update available', 'Reload', 'Later'],
    'zh-Hant': ['有新版本', '重新載入', '稍後'],
  }[lang] || ['有新版本', '刷新更新', '稍后'];
  const notice = document.createElement('aside');
  notice.id = 'app-update';
  notice.lang = lang;
  notice.setAttribute('aria-label', message);
  notice.style.cssText = 'position:fixed;z-index:10000;bottom:calc(16px + env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px;max-width:calc(100vw - 24px);width:max-content;padding:8px 12px;background:#103f39;color:#fff;font:15px system-ui;border-radius:12px;box-shadow:0 4px 24px #0002';
  const label = document.createElement('span');
  label.setAttribute('role', 'status');
  notice.append(label);
  document.body.append(notice);
  label.textContent = message;
  for (const text of [accept, later]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = text;
    button.style.cssText = 'min-height:44px;background:transparent;color:inherit;font:inherit;border:0;padding:0 10px;cursor:pointer;text-decoration:underline';
    button.onclick = () => {
      notice.remove();
      if (text !== accept) return;
      if (worker.state === 'activated') return window.location.reload();
      navigator.serviceWorker.addEventListener('controllerchange', () => window.location.reload(), { once: true });
      worker.postMessage({ type: 'ACTIVATE' });
    };
    notice.append(button);
  }
}

if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', async () => {
    try {
      const registration = await navigator.serviceWorker.register(
        import.meta.env.BASE_URL + 'sw.js', { updateViaCache: 'none' },
      );
      offerUpdate(registration.waiting);
      const watch = () => {
        const worker = registration.installing;
        worker?.addEventListener('statechange', () => {
          if (worker.state === 'installed') offerUpdate(worker);
        });
      };
      registration.addEventListener('updatefound', watch);
      watch();
    } catch { /* Browsing still works when service workers are unavailable. */ }
  });
}
