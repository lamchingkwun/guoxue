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
