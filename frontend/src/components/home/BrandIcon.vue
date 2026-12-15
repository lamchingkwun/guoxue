<script setup>
import SealMark from '../common/SealMark.vue';
</script>

<template>
  <div class="brand-icon-slot">
    <div class="halo" />
    <SealMark class="art" />
  </div>
</template>

<style scoped>
.brand-icon-slot {
  position: relative;
  width: min(300px, 78%);
  aspect-ratio: 640 / 390;
  display: grid;
  place-items: center;
  margin: 0 auto 4px;
}
.halo {
  position: absolute;
  inset: -12% -6%;
  background: radial-gradient(
    ellipse 52% 58% at 50% 50%,
    rgba(214, 168, 92, 0.18),
    rgba(214, 168, 92, 0.06) 45%,
    transparent 72%
  );
  filter: blur(10px);
}
.art {
  position: relative;
  width: 48%;
  height: auto;
}

@media (max-width: 768px) {
  .brand-icon-slot {
    width: min(240px, 82%);
  }
}
</style>
