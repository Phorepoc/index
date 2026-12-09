<script setup>
// Home, after the guide's Store example: a light hero with the one accent button of the view, then sections with the
// N9 section header (bold grey label, thin line) over full-width list rows.
import { HdHero, HdButton, HdSectionHeader } from '@etesian-design/vue'
import { banner, newApps, apps, featured, self, NEW_COUNT } from '../data.js'
import AppCard from '../components/AppCard.vue'
import DownloadMenu from '../components/DownloadMenu.vue'
import FeaturedCarousel from '../components/FeaturedCarousel.vue'
const base = import.meta.env.BASE_URL
</script>

<template>
  <HdHero :title="banner.title" :lead="banner.text">
    <template v-if="self" #actions>
      <DownloadMenu :app="self" label="Download Catalogue" />
      <HdButton variant="plain" :href="`${base}app/${self.id}/`">About the app</HdButton>
    </template>
  </HdHero>
  <p v-if="self" class="note">Catalogue is built into Phorepoc. The SIS file is for systems built without it, and the ARM one also
    installs on older Symbian^3 systems. Catalogue keeps itself up to date from this list.</p>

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
