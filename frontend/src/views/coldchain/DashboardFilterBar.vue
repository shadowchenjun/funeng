<template>
  <el-form :inline="true" class="filter-bar" size="default">
    <el-form-item label="仓库">
      <el-select v-model="filter.warehouse_id" placeholder="全部仓库" clearable filterable style="width: 200px" @change="onWarehouseChange">
        <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
      </el-select>
    </el-form-item>
    <el-form-item label="货主">
      <el-select v-model="filter.owner_id" placeholder="全部货主" clearable filterable style="width: 180px">
        <el-option v-for="o in owners" :key="o.id" :label="o.name" :value="o.id" />
      </el-select>
    </el-form-item>
    <el-form-item v-if="withDate" label="业务日期">
      <el-date-picker v-model="filter.biz_date" type="date" value-format="YYYY-MM-DD" clearable style="width: 160px" />
    </el-form-item>
    <slot />
    <slot name="extra" />
    <el-form-item>
      <el-button type="primary" :icon="Search" @click="emit('search')">查询</el-button>
      <slot name="actions" />
    </el-form-item>
    <DataSourceTag v-if="source" :source="source" class="filter-source" />
  </el-form>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { coldchainApi, type DashboardFilter, type DimItem } from '@/api/coldchain'
import { getErrorMessage } from '@/utils/error'
import DataSourceTag from './DataSourceTag.vue'

/** 看板通用筛选条：仓库/货主下拉来自 Holo 维度表（ods_bas_warehouse / ods_bas_owner） */
const props = withDefaults(defineProps<{
  filter: DashboardFilter
  withDate?: boolean
  source?: 'mock' | 'holo' | null
}>(), { withDate: false, source: null })

const emit = defineEmits<{ search: [] }>()

const warehouses = ref<DimItem[]>([])
const owners = ref<DimItem[]>([])

/** 货主随仓库联动：只列出该仓库近 30 天有业务的启用货主（wmsx 货主按仓库授权） */
async function loadOwners() {
  owners.value = await coldchainApi.dims.owners(props.filter.warehouse_id)
  if (props.filter.owner_id != null && !owners.value.some(o => o.id === props.filter.owner_id)) {
    props.filter.owner_id = null
  }
}

function onWarehouseChange() {
  loadOwners().catch((e) => ElMessage.error(getErrorMessage(e, '加载货主失败')))
}

onMounted(async () => {
  try {
    warehouses.value = await coldchainApi.dims.warehouses()
    await loadOwners()
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载筛选项失败'))
  }
})
</script>

<style scoped>
.filter-bar {
  margin-bottom: 4px;
}
.filter-source {
  margin-left: 12px;
  vertical-align: middle;
}
</style>
