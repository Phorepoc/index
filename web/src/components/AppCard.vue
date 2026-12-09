<script setup>
// An app as an N9 list row (HdListItem): the project's logo (shown unmodified, so not masked), the name, the summary, and
// its architectures as tags with the squircle-half ends (.hd-sqm).
import { HdListItem } from '@etesian-design/vue'
import { archLabelOf } from '../data.js'
defineProps({ item: { type: Object, required: true } })
const base = import.meta.env.BASE_URL
</script>

<template>
  <HdListItem :title="item.name" :subtitle="item.summary" :href="`${base}app/${item.id}/`" drilldown>
    <template #leading><img class="logo" :src="item.icon_url" alt="" width="54" height="54" loading="lazy"></template>
    <template #trailing><span class="arches"><span v-for="a in item.arches" :key="a" class="arch hd-sqm">{{ archLabelOf(a) }}</span></span></template>
  </HdListItem>
</template>
