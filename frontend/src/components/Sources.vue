<script setup>
defineProps({ items: { type: Array, default: () => [] } })

function sourceUrl(value) {
  try {
    const url = new URL(value)
    return ['http:', 'https:'].includes(url.protocol) ? url.href : ''
  } catch {
    return ''
  }
}
</script>

<template>
  <details v-for="(source, index) in items" :key="source.knowledge_id + ':' + source.position" class="source">
    <summary>[{{ index + 1 }}] {{ source.title }}</summary>
    <blockquote>{{ source.excerpt }}</blockquote>
    <div v-for="(origin, number) in source.origins" :key="number">
      <a v-if="sourceUrl(origin.url)" :href="sourceUrl(origin.url)" target="_blank" rel="noopener noreferrer">
        {{ origin.name || '打开原始来源' }}
      </a>
      <span v-else>{{ origin.name }}</span>
    </div>
  </details>
</template>
