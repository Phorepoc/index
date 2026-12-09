<script setup>
// The page frame from the Etesian kit: HdSiteHeader (a top bar from 600px, the N9 bottom toolbar with More below it),
// the search field in its actions, HdFooter. The links are the listing kinds (data.js kinds).
import { ref, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { HdSiteHeader, HdSearchField, HdFooter } from '@etesian-design/vue'
import { itemById, categoryBySlug, banner, kinds, slug } from './data.js'
import { pageMeta } from './meta.js'

const base = import.meta.env.BASE_URL
const route = useRoute()
const router = useRouter()
const q = ref(String(route.query.q || ''))

// each kind's line icon (the kit's icon set)
const ICONS = { app: 'grid', game: 'star', driver: 'data', library: 'folder', codec: 'play', theme: 'photo', tool: 'wrench', system: 'settings' }
const links = computed(() => kinds.map((c) => ({
  href: `${base}category/${slug(c.tag)}/`, label: c.name, icon: ICONS[c.tag] || 'chevron-right',
  current: route.path === `/category/${slug(c.tag)}/`,
})))
const footer = [
  { title: 'Catalogue', links: [{ label: 'All apps', href: `${base}apps/` }, { label: 'index.json', href: `${base}index.json` }] },
  { title: 'Contribute', links: [{ label: 'Add or update a listing', href: 'https://github.com/Phorepoc/index' },
    { label: 'Logo sources and terms', href: 'https://github.com/Phorepoc/index/blob/main/LOGOS.md' }] },
]

// the search field: typing shows the results page, clearing it goes back
watch(q, (v) => {
  if (v && v.trim()) router.replace({ path: '/search/', query: { q: v } })
  else if (route.path === '/search/') router.replace({ path: '/' })
})
watch(() => route.fullPath, () => {
  if (route.path !== '/search/' && q.value) q.value = ''
  if (typeof document !== 'undefined') document.title = pageMeta(route, { itemById, categoryBySlug, banner }).title
})
</script>

<template>
  <HdSiteHeader brand="Phorepoc Catalogue" :brand-href="base" :home-current="route.path === '/'" :links="links">
    <template #logo><img class="brand-logo" :src="`${base}favicon.png`" alt="" width="32" height="32"></template>
    <template #actions><HdSearchField v-model="q" label="Search the catalogue" /></template>
  </HdSiteHeader>
  <main id="main" class="page">
    <router-view />
  </main>
  <HdFooter :columns="footer" note="Phorepoc Catalogue is the app source for Phorepoc. Everything listed is open source, and each item links to its source. Projects' logos belong to their owners and are shown unmodified. Qt is a registered trademark of The Qt Company Ltd. and its subsidiaries." />
</template>
