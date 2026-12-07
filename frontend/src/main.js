import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import { installApiFetchInterceptor } from './utils/api.js';
import './styles/theme.css';
import './styles/markdown.css';

installApiFetchInterceptor();

const app = createApp(App);
app.use(createPinia());
app.mount('#app');

if (typeof window !== 'undefined' && 'serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(() => {});
  });
}
