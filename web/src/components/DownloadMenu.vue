<script setup>
// The Download button opens an Etesian selection dialog (always inverted, centred, focus trap, Escape, focus restore):
// level 1 lists the architectures (one package each), level 2 every version of the chosen one, newest first, each a
// link to its SIS file. One level per screen, a single Back, the title names the level (guide: Patterns, drill-down).
import { ref, computed, nextTick } from 'vue'
import { HdButton, HdDialog, HdListItem, HdIcon } from '@etesian-design/vue'
import '@etesian-design/vue/style.css'
import { archNoteOf, formatSize } from '../data.js'
const props = defineProps({ app: { type: Object, required: true }, label: { type: String, default: 'Download' } })
const open = ref(false)
const arch = ref(null) // the package whose versions are shown; null = the architecture list
const wrap = ref(null)
const single = computed(() => props.app.packages.length === 1)
const date = (s) => (s ? s.slice(0, 10) : '')
const plural = (n) => `${n} version${n === 1 ? '' : 's'}`
const title = computed(() => (arch.value ? archNoteOf(arch.value.arch) : `Download ${props.app.name}`))
// the dialog focuses its first row on open, which looks like a selection after a tap or click: for a pointer open, focus
// the panel itself instead; a keyboard open keeps the first row focused
const show = (e) => {
  arch.value = single.value ? props.app.packages[0] : null
  open.value = true
  if (e && e.detail > 0) setTimeout(() => { const p = wrap.value && wrap.value.querySelector('.hd-dialog__panel'); if (p) p.focus() }, 0)
}
const hide = () => {
  open.value = false
  // the dialog restores focus itself; this is the fallback when it does not
  nextTick(() => { const b = wrap.value && wrap.value.querySelector('button'); if (b && document.activeElement === document.body) b.focus() })
}
const back = () => { arch.value = null }
</script>

<template>
  <span ref="wrap" class="dl-wrap">
    <HdButton v-if="app.packages.length" variant="accent" class="dl-btn" :aria-label="`${label} ${app.name}: choose the architecture, then the version`"
              aria-haspopup="dialog" @click="show">{{ label }}</HdButton>
    <HdDialog :open="open" :title="title" class="dl-dialog" @close="hide">
      <div class="dl-body">
        <ul v-if="!arch" class="dl-list" aria-label="Architectures">
          <li v-for="p in app.packages" :key="p.url">
            <HdListItem :title="archNoteOf(p.arch)" :subtitle="`${plural(p.versions.length)} · latest ${p.tag}`" drilldown @click="arch = p" />
          </li>
        </ul>
        <ul v-else class="dl-list" :aria-label="`Versions, ${archNoteOf(arch.arch)}`">
          <li v-for="v in arch.versions" :key="v.url">
            <HdListItem :title="v.tag" :href="v.url"
                        :subtitle="`${v.asset} · ${formatSize(v.size)}${v.published ? ' · ' + date(v.published) : ''}`" @click="hide">
              <template v-if="v.latest" #trailing><span class="dl-latest hd-sqm">Latest</span></template>
            </HdListItem>
          </li>
        </ul>
      </div>
      <template #buttons>
        <div class="dl-actions" :class="{ 'dl-actions--two': arch && !single }">
          <HdButton v-if="arch && !single" @click="back">Back</HdButton>
          <HdButton @click="hide">Cancel</HdButton>
        </div>
      </template>
    </HdDialog>
  </span>
</template>
