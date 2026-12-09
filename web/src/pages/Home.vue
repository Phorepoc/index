<script setup>
// Home: the Catalogue block (dark, the one accent button of the view) set apart from the app lists below it: section
// headers (bold grey label, thin line) over full-width list rows.
import { HdButton, HdSectionHeader } from '@etesian-design/vue'
import { banner, newApps, apps, featured, self, NEW_COUNT } from '../data.js'
import AppCard from '../components/AppCard.vue'
import DownloadMenu from '../components/DownloadMenu.vue'
import FeaturedCarousel from '../components/FeaturedCarousel.vue'
const base = import.meta.env.BASE_URL
</script>

<template>
  <section class="hero">
    <img class="hero-logo" :src="`${base}favicon.png`" alt="" width="80" height="80">
    <h1>{{ banner.title }}</h1>
    <p>{{ banner.text }}</p>
    <div v-if="self" class="hero-actions">
      <DownloadMenu :app="self" label="Download Catalogue" />
      <HdButton :href="`${base}app/${self.id}/`">About the app</HdButton>
    </div>
    <p v-if="self" class="hero-note">Catalogue is built into Phorepoc. The SIS file is for systems built without it, and the
      ARM one also installs on older Symbian^3 systems. Catalogue keeps itself up to date from this list.</p>
  </section>

  <section v-if="featured.length" aria-label="Featured">
    <HdSectionHeader title="Featured" align="start" />
    <FeaturedCarousel :items="featured" />
  </section>

  <section aria-label="New and updated">
    <HdSectionHeader title="New and updated" align="start">
      <template v-if="apps.length > NEW_COUNT" #action>
        <HdButton size="small" :href="`${base}apps/`">See all {{ apps.length }}</HdButton>
      </template>
    </HdSectionHeader>
    <ul class="rows">
      <li v-for="i in newApps" :key="i.id"><AppCard :item="i" /></li>
    </ul>
  </section>

  <section class="contribute" aria-label="Made in the open">
    <HdSectionHeader title="Made in the open" align="start" />
    <p>Everything here is open source and lives in its own repository. The list itself is a repository too: add your app with
      one pull request.</p>
    <HdButton href="https://github.com/Phorepoc/index/blob/main/CONTRIBUTING.md">Add your app</HdButton>
  </section>
</template>
