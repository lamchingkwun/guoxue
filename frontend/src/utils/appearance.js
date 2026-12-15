import { nextTick } from 'vue';

let transition;
export function changeAppearance(event, update) {
  const element=document.documentElement;
  if (transition || !document.startViewTransition || element.dataset.motion==='minimal' ||
      matchMedia('(prefers-reduced-motion: reduce)').matches ||
      document.querySelector('.start-page.quiet')) {
    transition?.skipTransition();
    update();
    return;
  }
  const box=event.currentTarget.getBoundingClientRect();
  element.style.setProperty('--reveal-x', (box.left+box.width/2)+'px');
  element.style.setProperty('--reveal-y', (box.top+box.height/2)+'px');
  element.classList.add('theme-reveal');
  transition=document.startViewTransition(async()=>{
    update();
    await nextTick();
  });
  transition.finished.finally(()=>{
    transition=null;
    element.classList.remove('theme-reveal');
    element.style.removeProperty('--reveal-x');
    element.style.removeProperty('--reveal-y');
  });
}
