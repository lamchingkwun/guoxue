import { createRouter, createWebHistory } from 'vue-router';

import WelcomeView from '../components/home/WelcomeView.vue';
import ChatView from '../components/chat/ChatView.vue';
import SkillBrowser from '../components/skills/SkillBrowser.vue';
import SettingsView from '../components/settings/SettingsView.vue';

const routes = [
  { path: '/', name: 'home', component: WelcomeView },
  { path: '/chat/:id', name: 'chat', component: ChatView, props: true },
  { path: '/skills', name: 'skills', component: SkillBrowser },
  { path: '/settings', name: 'settings', component: SettingsView },
];

export default createRouter({
  history: createWebHistory(),
  routes,
});
