<script setup>
// The page frame: the dark bar (brand, the kit's search field), the category strip (the listing kinds, icon + name),
// the kit's HdFooter.
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { HdSearchField, HdFooter } from '@etesian-design/vue'
import { itemById, categoryBySlug, banner, kinds, slug } from './data.js'
import { pageMeta } from './meta.js'

const base = import.meta.env.BASE_URL
const route = useRoute()
const router = useRouter()
const q = ref(String(route.query.q || ''))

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
  <a class="skip" href="#main">Skip to content</a>
  <header class="bar">
    <div class="bar-in">
      <router-link to="/" class="brand" aria-label="Phorepoc Catalogue home">
        <img :src="`${base}favicon.png`" alt="" width="32" height="32">
        <span>Phorepoc Catalogue</span>
      </router-link>
      <div class="search"><HdSearchField v-model="q" label="Search the catalogue" /></div>
    </div>
    <nav class="cats" aria-label="Categories">
      <ul class="cats-in">
        <li v-for="c in kinds" :key="c.tag">
          <router-link :to="`/category/${slug(c.tag)}/`" class="cat-link hd-sqm" active-class="on">
            <img :src="c.icon_url" alt="" width="24" height="24"><span>{{ c.name }}</span>
          </router-link>
        </li>
      </ul>
    </nav>
  </header>
  <main id="main" class="page">
    <router-view />
  </main>
  <HdFooter :columns="footer" note="Phorepoc Catalogue is the app source for Phorepoc. Everything listed is open source, and each item links to its source. Projects' logos belong to their owners and are shown unmodified. Qt is a registered trademark of The Qt Company Ltd. and its subsidiaries." />
</template>
