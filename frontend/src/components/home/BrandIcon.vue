<script setup>
// The single replaceable brand asset. Swap /assets/tianwen-logo.webp (or point `src`
// elsewhere) to rebrand — no other code changes needed.
//
// The source art (repo-root logo.png, 2816x1536) is gold relief on a PURE BLACK,
// fully opaque backdrop. Dropped straight onto the page it would read as a black
// rectangle, because the page is #131314 — near-black, but not black. So the asset is
// built with that backdrop KEYED OUT into real alpha (alpha = max(R,G,B), RGB
// unpremultiplied, so compositing over black reproduces the original exactly). Rebuild
// it with the recipe in app/README.md; do not point this at the raw PNG.
//
// Two consequences worth knowing before you edit the CSS:
//  - the art's own dark regions (inside the eye) are transparent too, so whatever
//    sits behind it — the halo, the meteor sky — shows through by design;
//  - the art is 1.65:1, NOT square. The slot uses aspect-ratio, not a fixed height.
</script>

<template>
  <div class="brand-icon-slot">
    <div class="halo" />
    <img class="art" src="/assets/tianwen-logo.webp" alt="命数天问" width="640" height="390" />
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
/* Warm, to sit under gold art — the old blue accent glow tinted the eye's now
   transparent interior. Kept soft so it reads as light, not as a coloured box. */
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
  width: 100%;
  height: 100%;
  object-fit: contain;
}

@media (max-width: 768px) {
  .brand-icon-slot {
    width: min(240px, 82%);
  }
}
</style>
