<template>
  <el-tag :type="source === 'holo' ? 'success' : 'info'" size="small" effect="plain" round>
    {{ source === 'holo' ? '数据：Hologres' : '数据：Mock（待 Holo 落表）' }}
  </el-tag>
</template>

<script setup lang="ts">
/** 数据来源标识：Holo 落表前为 mock，便于演示/验收时区分 */
defineProps<{ source: 'mock' | 'holo' | null }>()
</script>
