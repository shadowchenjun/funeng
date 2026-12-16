<template>
  <div class="panel" v-loading="loading">
    <DashboardFilterBar :filter="filter" :source="source" @search="onSearch">
      <el-form-item label="库区">
        <el-select v-model="regionId" placeholder="选择库区" style="width: 150px" @change="loadAreas">
          <el-option v-for="r in regions" :key="r.id" :label="r.name" :value="r.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="库房区域">
        <el-select v-model="areaId" placeholder="选择库房区域" style="width: 160px" @change="loadCells">
          <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
        </el-select>
      </el-form-item>
      <template #actions>
        <el-radio-group v-model="heatMode" size="default">
          <el-radio-button value="qty">库存热力</el-radio-button>
          <el-radio-button value="freq">拣货频次</el-radio-button>
        </el-radio-group>
      </template>
    </DashboardFilterBar>

    <div class="stat-grid">
      <StatCard :value="regions.length" title="库区" :icon="Location" />
      <StatCard :value="areas.length" title="库房区域" type="primary" :icon="OfficeBuilding" />
      <StatCard :value="cells.length" title="库位" type="success" :icon="Grid" />
      <StatCard :value="heatTotal" :title="heatMode === 'qty' ? '库存总量' : '拣货频次合计'" type="warning" :icon="Odometer" />
    </div>

    <SectionCard :title="`库位热力图 · ${currentAreaName}`" :icon="MapLocation">
      <div class="legend">
        <span>低</span>
        <span class="legend-bar" />
        <span>高</span>
      </div>
      <div v-for="aisle in aisles" :key="aisle" class="aisle">
        <div class="aisle-title">巷道 {{ aisle }}</div>
        <div class="floor-grid">
          <div v-for="cell in cellsOf(aisle)" :key="cell.id" class="cell" :style="{ background: colorOf(cell.id) }" :title="`${cell.code}　库存 ${heatOf(cell.id)?.qty_total ?? 0}　拣货 ${heatOf(cell.id)?.pick_frequency ?? 0}`">
            <span class="cell-line">{{ cell.line }}</span>
            <span class="cell-floor">{{ cell.floor }}层</span>
          </div>
        </div>
      </div>
      <EmptyState v-if="!cells.length" :title="regions.length ? '暂无库位' : '当前仓库无库位主数据'" :description="regions.length ? '请先选择库区与库房区域' : '请选择有库位数据的仓库，例如：本来生活-广州仓、本来生活-北京仓、上海仓'" />
    </SectionCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Grid, Location, MapLocation, OfficeBuilding, Odometer } from '@element-plus/icons-vue'
import { coldchainApi, type DashboardFilter, type LocationArea, type LocationCell, type LocationHeatValue, type LocationRegion } from '@/api/coldchain'
import { getErrorMessage } from '@/utils/error'
import DashboardFilterBar from './DashboardFilterBar.vue'
import './panels.css'

/** 库位热力图：库区 → 库房区域 → 库位 三级下钻；DOM 色块渲染（与 wmsx 一致，不用 ECharts heatmap）。
 *  写操作（库位绑定/解绑）按方案 v2 不迁移。 */
const filter = ref<DashboardFilter>({ warehouse_id: null, owner_id: null })
const loading = ref(false)
const source = ref<'mock' | 'holo' | null>(null)
const regions = ref<LocationRegion[]>([])
const areas = ref<LocationArea[]>([])
const cells = ref<LocationCell[]>([])
const heat = ref<LocationHeatValue[]>([])
const regionId = ref<number | null>(null)
const areaId = ref<number | null>(null)
const heatMode = ref<'qty' | 'freq'>('qty')

const heatOf = (id: number) => heat.value.find(h => h.location_id === id)
const currentAreaName = computed(() => areas.value.find(a => a.id === areaId.value)?.name ?? '未选择')
const heatTotal = computed(() => heat.value.reduce((a, h) => a + (heatMode.value === 'qty' ? h.qty_total : h.pick_frequency), 0).toLocaleString('zh-CN'))
const maxHeat = computed(() => Math.max(1, ...heat.value.map(h => (heatMode.value === 'qty' ? h.qty_total : h.pick_frequency))))

/** 低→高：浅蓝 → 深蓝 → 红的热力渐变 */
function colorOf(id: number) {
  const h = heatOf(id)
  const v = h ? (heatMode.value === 'qty' ? h.qty_total / maxHeat.value : h.pick_frequency / maxHeat.value) : 0
  const r = Math.round(47 + (255 - 47) * Math.pow(v, 1.5))
  const g = Math.round(124 + (77 - 124) * v)
  const b = Math.round(246 + (79 - 246) * v)
  return `rgb(${r}, ${g}, ${b})`
}

const aisles = computed(() => [...new Set(cells.value.map(c => c.aisle ?? ''))])
const cellsOf = (aisle: string) => cells.value.filter(c => (c.aisle ?? '') === aisle)

async function onSearch() {
  try {
    regions.value = await coldchainApi.location.regions(filter.value.warehouse_id)
    if (!regions.value.length && filter.value.warehouse_id != null) {
      ElMessage.info('该仓库没有库位主数据，请选择有库位的仓库（如 本来生活-广州仓 / 本来生活-北京仓 / 上海仓）')
    }
    regionId.value = regions.value[0]?.id ?? null
    await loadAreas()
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载库区失败'))
  }
}

async function loadAreas() {
  if (!regionId.value) { areas.value = []; return }
  try {
    areas.value = await coldchainApi.location.areas(regionId.value)
    areaId.value = areas.value[0]?.id ?? null
    await loadCells()
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载库房区域失败'))
  }
}

async function loadCells() {
  if (!areaId.value) { cells.value = []; heat.value = []; return }
  loading.value = true
  try {
    const [c, h] = await Promise.all([coldchainApi.location.cells(areaId.value), coldchainApi.location.heat(areaId.value)])
    cells.value = c
    heat.value = h
    source.value = 'mock'
  } catch (e) {
    ElMessage.error(getErrorMessage(e, '加载库位失败'))
  } finally {
    loading.value = false
  }
}

onMounted(onSearch)
</script>

<style scoped>
.legend { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--el-text-color-secondary); margin-bottom: 12px; }
.legend-bar { width: 160px; height: 10px; border-radius: 5px; background: linear-gradient(90deg, #2f7cf6, #ff4d4f); }
.aisle { margin-bottom: 16px; }
.aisle-title { font-weight: 600; margin-bottom: 6px; }
.floor-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(64px, 1fr)); gap: 6px; }
.cell {
  height: 48px; border-radius: 6px; color: #fff; font-size: 12px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  cursor: default; transition: transform 0.15s ease;
}
.cell:hover { transform: scale(1.06); }
.cell-line { font-weight: 600; }
.cell-floor { opacity: 0.85; font-size: 11px; }
</style>
