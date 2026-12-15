<template>
  <div class="page-container">
    <PageHeader title="数字营销" subtitle="数据驱动 · 精准触达 · 高效转化" />

    <ModuleNav v-model="activeTab" :groups="navGroups" aria-label="数字营销功能导航" />
    <div class="source-row">
      <DataSourceTag :source="dataSource" />
      <span v-if="crm.source === 'holo'" class="source-hint">CRM 触达表（电话/企微）数据截至 2026-10，近 30 天为 0 属数据源停更</span>
    </div>

    <!-- 数据概览 -->
    <div v-show="activeTab === 'stats'">
      <div class="stat-grid">
        <StatCard
          v-for="stat in marketingStats"
          :key="stat.title"
          :value="stat.value"
          :title="stat.title"
          :trend="stat.trend"
          :type="stat.type"
          :icon="stat.icon"
        />
      </div>

      <div v-if="dataSource === 'holo'" class="coupon-grid">
        <StatCard :value="formatMoney(holo.coupon.amount)" title="近30天优惠券核销金额" type="warning" :icon="Ticket" />
        <StatCard :value="formatNumber(holo.coupon.orders)" title="用券订单数" type="success" :icon="Tickets" />
        <StatCard :value="formatNumber(holo.promotions.reduce((a, b) => a + b.value, 0))" title="促销命中订单数" type="primary" :icon="Present" />
      </div>

      <div v-if="dataSource === 'holo'" class="grid-2">
        <SectionCard title="近 30 天销售趋势" :icon="TrendCharts">
          <BaseChart :option="trendOption" height="300px" />
        </SectionCard>
        <SectionCard title="品类销售 Top10" :icon="Goods">
          <BaseChart :option="categoryOption" height="300px" />
        </SectionCard>
      </div>
      <div v-if="dataSource === 'holo'" class="grid-2">
        <SectionCard title="地区销售 Top8" :icon="Location">
          <BaseChart :option="regionOption" height="280px" />
        </SectionCard>
        <SectionCard title="促销命中分布（按促销类型）" :icon="Present">
          <BaseChart :option="promoOption" height="280px" />
        </SectionCard>
      </div>

      <SectionCard :title="dataSource === 'holo' ? '销售渠道概览（近30天）' : '渠道概览'" :icon="ChatDotRound">
        <div class="tile-grid">
          <div v-for="ch in channelCards.slice(0, 3)" :key="ch.name" class="tile channel-tile">
            <span class="channel-icon"><el-icon :size="22"><component :is="ch.icon" /></el-icon></span>
            <div class="channel-body">
              <div class="tile-title">{{ ch.name }}</div>
              <div class="tile-meta">
                <span v-for="row in ch.rows" :key="row.label">{{ row.label }}：<b class="channel-num">{{ row.value }}</b></span>
              </div>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 会员管理 -->
    <div v-show="activeTab === 'member'">
      <template v-if="crm.source === 'holo'">
        <div class="stat-grid">
          <StatCard :value="formatNumber(crm.members.total)" title="注册会员总数" :icon="User" />
          <StatCard :value="formatNumber(crm.members.active)" title="有效会员" type="success" :icon="CircleCheck" />
          <StatCard :value="formatNumber(crm.members.new_30d)" title="近30天新注册" type="primary" :icon="UserFilled" />
          <StatCard :value="formatNumber(crm.members.active_30d)" title="近30天活跃（有登录）" type="warning" :icon="View" />
        </div>
        <div class="grid-2">
          <SectionCard title="近30天新注册趋势" :icon="TrendCharts">
            <BaseChart :option="memberTrendOption" height="280px" />
          </SectionCard>
          <SectionCard title="会员等级分布" :icon="Medal">
            <BaseChart :option="memberRankOption" height="280px" />
          </SectionCard>
        </div>
        <SectionCard title="触达分析（近30天，按渠道）" :icon="Promotion">
          <div class="stat-grid">
            <StatCard v-for="ch in crm.reach" :key="ch.name" :value="formatNumber(ch.orders)" :title="ch.name" type="primary" :icon="Promotion" />
          </div>
          <BaseChart :option="reachTrendOption" height="300px" />
        </SectionCard>
      </template>
      <SectionCard title="会员管理（演示数据，CRUD 走本地库）" :icon="User">
        <template #extra>
          <el-button type="primary" :icon="Plus" @click="showMemberDialog()">添加会员</el-button>
        </template>
        <EmptyState v-if="members.length === 0" :icon="User" title="暂无会员" description="点击「添加会员」创建第一位会员" />
        <div v-else class="tile-grid">
          <div v-for="member in members" :key="member.id" class="tile">
            <div class="tile-header">
              <span class="member-head">
                <el-avatar :size="36" class="member-avatar">{{ member.name.charAt(0) }}</el-avatar>
                <span>
                  <span class="tile-title">{{ member.name }}</span>
                  <span class="member-phone">{{ member.phone }}</span>
                </span>
              </span>
              <el-tag :type="getLevelType(member.level)">{{ member.level }}</el-tag>
            </div>
            <div class="tile-meta">
              <span>积分：{{ member.points }} · 消费：{{ member.totalSpent }}</span>
            </div>
            <div class="tile-actions">
              <el-button type="primary" link @click="editMember(member)">编辑</el-button>
              <el-button type="danger" link @click="deleteMember(member)">删除</el-button>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 营销活动 -->
    <div v-show="activeTab === 'campaign'">
      <template v-if="crm.source === 'holo'">
        <div class="grid-2">
          <SectionCard title="近30天营销活动类型" :icon="PieChart">
            <BaseChart :option="campaignTypeOption" height="280px" />
          </SectionCard>
          <SectionCard title="触达量汇总（近30天）" :icon="Promotion">
            <BaseChart :option="reachBarOption" height="280px" />
          </SectionCard>
        </div>
        <SectionCard title="最近营销活动（CRM 实时）" :icon="Present">
          <el-table :data="crm.campaigns" size="small" stripe max-height="420">
            <el-table-column prop="createdate" label="创建时间" width="150" />
            <el-table-column prop="title" label="活动名称" show-overflow-tooltip />
            <el-table-column prop="marketingtype" label="类型" width="100" />
            <el-table-column prop="datastatus" label="数据状态" width="110" />
            <el-table-column label="客户数" width="90"><template #default="{ row }">{{ formatNumber(row.customercount) }}</template></el-table-column>
            <el-table-column label="推送" width="90"><template #default="{ row }">{{ formatNumber(row.pushcount) }}</template></el-table-column>
            <el-table-column label="企微" width="90"><template #default="{ row }">{{ formatNumber(row.weixincount) }}</template></el-table-column>
            <el-table-column label="短信号" width="90"><template #default="{ row }">{{ formatNumber(row.phonecount) }}</template></el-table-column>
            <el-table-column prop="createusername" label="创建人" width="100" />
            <el-table-column label="关联订单" width="100"><template #default="{ row }">{{ formatNumber(row.totalso) }}</template></el-table-column>
          </el-table>
        </SectionCard>
      </template>
      <SectionCard title="营销活动（演示数据，CRUD 走本地库）" :icon="Present">
        <template #extra>
          <el-button type="primary" :icon="Plus" @click="showCampaignDialog()">创建活动</el-button>
        </template>
        <EmptyState v-if="campaigns.length === 0" :icon="Present" title="暂无营销活动" description="点击「创建活动」发起第一个活动" />
        <div v-else class="tile-grid">
          <div v-for="campaign in campaigns" :key="campaign.id" class="tile">
            <div class="tile-header">
              <span class="tile-title">{{ campaign.name }}</span>
              <el-tag :type="campaign.status === '进行中' ? 'success' : 'info'">{{ campaign.status }}</el-tag>
            </div>
            <div class="tile-meta">
              <span>类型：{{ campaign.type }} · 参与：{{ campaign.participants }} 人</span>
              <span>销售额：{{ campaign.sales }}</span>
              <span>截止：{{ campaign.endDate || '—' }}</span>
            </div>
            <div class="tile-actions">
              <el-button type="primary" link @click="editCampaign(campaign)">编辑</el-button>
              <el-button type="danger" link @click="deleteCampaign(campaign)">删除</el-button>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 营销渠道 -->
    <div v-show="activeTab === 'channel'">
      <SectionCard title="营销渠道" :icon="ChatDotRound">
        <div class="tile-grid">
          <div v-for="ch in channelCards" :key="ch.name" class="tile channel-tile">
            <span class="channel-icon"><el-icon :size="22"><component :is="ch.icon" /></el-icon></span>
            <div class="channel-body">
              <div class="tile-title">{{ ch.name }}</div>
              <div class="tile-meta">
                <span v-for="row in ch.detail" :key="row.label">{{ row.label }}：<b class="channel-num">{{ row.value }}</b></span>
              </div>
              <div class="tile-actions channel-actions">
                <el-button>管理</el-button>
              </div>
            </div>
          </div>
        </div>
      </SectionCard>
    </div>

    <!-- 添加/编辑会员对话框 -->
    <el-dialog v-model="memberDialogVisible" :title="isEditMember ? '编辑会员' : '添加会员'" class="dialog-md">
      <el-form :model="memberForm" label-width="80px">
        <div class="form-section-title">基本信息</div>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="姓名" required>
              <el-input v-model="memberForm.name" placeholder="会员姓名" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="性别">
              <el-select v-model="memberForm.gender" class="w-full">
                <el-option label="男" value="男" />
                <el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="电话" required>
              <el-input v-model="memberForm.phone" placeholder="手机号码" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="生日">
              <el-date-picker v-model="memberForm.birthday" type="date" placeholder="选择日期" class="w-full" value-format="YYYY-MM-DD" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="邮箱">
              <el-input v-model="memberForm.email" placeholder="邮箱地址" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="地址">
              <el-input v-model="memberForm.address" placeholder="联系地址" />
            </el-form-item>
          </el-col>
        </el-row>
        <div class="form-section-title">会员信息</div>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="等级">
              <el-select v-model="memberForm.level" class="w-full">
                <el-option label="普通会员" value="普通" />
                <el-option label="银牌会员" value="银牌" />
                <el-option label="金牌会员" value="金牌" />
                <el-option label="VIP会员" value="VIP" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="注册日期">
              <el-date-picker v-model="memberForm.registerDate" type="date" placeholder="选择日期" class="w-full" value-format="YYYY-MM-DD" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="积分">
              <el-input-number v-model="memberForm.points" :min="0" class="w-full" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="消费额">
              <el-input v-model="memberForm.totalSpent" placeholder="如：¥10,000" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="memberDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveMember">保存</el-button>
      </template>
    </el-dialog>
    
    <!-- 创建/编辑活动对话框 -->
    <el-dialog v-model="campaignDialogVisible" :title="isEditCampaign ? '编辑活动' : '创建活动'" class="dialog-sm">
      <el-form :model="campaignForm" label-width="80px">
        <el-form-item label="活动名称" required>
          <el-input v-model="campaignForm.name" placeholder="活动名称" />
        </el-form-item>
        <el-form-item label="活动类型">
          <el-select v-model="campaignForm.type" class="w-full">
            <el-option label="满减活动" value="满减活动" />
            <el-option label="折扣活动" value="折扣活动" />
            <el-option label="试用活动" value="试用活动" />
            <el-option label="抽奖活动" value="抽奖活动" />
            <el-option label="秒杀活动" value="秒杀活动" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="campaignForm.status" class="w-full">
            <el-option label="进行中" value="进行中" />
            <el-option label="未开始" value="未开始" />
            <el-option label="已结束" value="已结束" />
          </el-select>
        </el-form-item>
        <el-form-item label="参与人数">
          <el-input-number v-model="campaignForm.participants" :min="0" class="w-full" />
        </el-form-item>
        <el-form-item label="销售额">
          <el-input v-model="campaignForm.sales" placeholder="如：¥100,000" />
        </el-form-item>
        <el-form-item label="结束日期">
          <el-date-picker v-model="campaignForm.endDate" type="date" placeholder="选择日期" class="w-full" value-format="YYYY-MM-DD" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="campaignDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveCampaign">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ChatDotRound, DataAnalysis, Message, Money, Plus, Present, ShoppingCart, TrendCharts, User, UserFilled, VideoCamera, View
} from '@element-plus/icons-vue'
import type { Component } from 'vue'
import { CircleCheck, Goods, Location, Medal, PieChart, Promotion, Ticket, Tickets } from '@element-plus/icons-vue'
import type { ModuleNavGroup } from '../components/ui/ModuleNav.vue'
import axios from 'axios'
import type { EChartsOption } from 'echarts'
import BaseChart from '@/components/charts/BaseChart.vue'
import DataSourceTag from '@/views/coldchain/DataSourceTag.vue'
import { CHART, THEME } from '@/utils/echarts'
import { formatMoneyExact as formatMoney } from '../utils/format'

const activeTab = ref('stats')
const navGroups: ModuleNavGroup[] = [
  {
    items: [
      { key: 'stats', label: '数据概览', icon: DataAnalysis },
      { key: 'member', label: '会员管理', icon: User },
      { key: 'campaign', label: '营销活动', icon: Present },
      { key: 'channel', label: '营销渠道', icon: ChatDotRound }
    ]
  }
]

// 会员数据
const members = ref<any[]>([])

// 加载会员数据
const loadMembers = async () => {
  try {
    const res = await axios.get('/api/digital-marketing/members')
    members.value = res.data.map((m: any) => ({
      id: m.id,
      name: m.name,
      phone: m.phone || '未填写',
      level: m.level || '普通',
      points: m.points || 0,
      totalSpent: m.totalSpent || '¥0',
      gender: m.gender,
      birthday: m.birthday,
      email: m.email,
      address: m.address,
      registerDate: m.registerDate
    }))
  } catch (e) {
    console.error('加载会员失败', e)
    ElMessage.error('加载会员数据失败')
  }
}

// 活动数据
const campaigns = ref<any[]>([])

// 加载活动数据
const loadCampaigns = async () => {
  try {
    const res = await axios.get('/api/digital-marketing/campaigns')
    campaigns.value = res.data.map((c: any) => ({
      id: c.id,
      name: c.name,
      type: c.type || '满减活动',
      status: c.status || '未开始',
      participants: c.participants || 0,
      sales: c.sales || '¥0',
      endDate: c.endDate || ''
    }))
  } catch (e) {
    console.error('加载活动失败', e)
    ElMessage.error('加载活动数据失败')
  }
}

// 营销数据（来自 /analytics：今日指标及与昨日对比）
const formatNumber = (n: number) => Number(n || 0).toLocaleString('zh-CN')

interface MarketingStat {
  title: string
  value: string
  trend: number
  type: 'primary' | 'success'
  icon: Component
}

const marketingStats = ref<MarketingStat[]>([
  { title: '今日销售额', value: '--', trend: 0, type: 'primary', icon: Money },
  { title: '访客数量', value: '--', trend: 0, type: 'primary', icon: View },
  { title: '转化率', value: '--', trend: 0, type: 'primary', icon: TrendCharts },
  { title: '新增会员', value: '--', trend: 0, type: 'primary', icon: UserFilled }
])

type HoloChannel = { name: string; sales: number; orders: number; customers: number; new_customers: number }
type HoloTrend = { date: string; sales: number; orders: number; new_customers: number; coupon_amt: number }
type HoloNameValue = { name: string; value: number }
const dataSource = ref<'mock' | 'holo' | null>(null)
type CrmData = {
  source: 'holo' | 'local'; members: Record<string, number>; member_new_trend: HoloTrend[]; member_rank: HoloNameValue[]
  reach: { name: string; orders: number; customers: number; sales: number }[]; reach_trend: Record<string, HoloTrend[]>
  campaigns: Record<string, unknown>[]; campaign_types: HoloNameValue[]
}
const crm = reactive<CrmData>({ source: 'local', members: {}, member_new_trend: [], member_rank: [], reach: [], reach_trend: {}, campaigns: [], campaign_types: [] })
const holo = reactive<{ today: Record<string, number>; yesterday: Record<string, number>; trend: HoloTrend[]; channels: HoloChannel[]; categories: HoloNameValue[]; regions: HoloNameValue[]; promotions: HoloNameValue[]; coupon: { batches: number; orders: number; amount: number } }>({
  today: {}, yesterday: {}, trend: [], channels: [], categories: [], regions: [], promotions: [], coupon: { batches: 0, orders: 0, amount: 0 }
})

const pct = (cur: number, prev: number) => (prev ? Math.round(((cur - prev) / prev) * 1000) / 10 : 0)

const channelStats = reactive({
  liveSessions: 0, liveSales: 0, followers: 0, newFollowers: 0,
  products: 0, pendingOrders: 0, pushSent: 0, pushOpenRate: 0
})

// 渠道卡片：概览页取前 3 个渠道的摘要（rows），渠道页展示全部 4 个（detail）
const CHANNEL_ICONS = [ShoppingCart, VideoCamera, ChatDotRound, Message]
const realChannelCards = computed(() => holo.channels.map((ch, i) => ({
  name: ch.name, icon: CHANNEL_ICONS[i % CHANNEL_ICONS.length],
  rows: [{ label: '销售额', value: formatMoney(ch.sales) }, { label: '订单', value: formatNumber(ch.orders) }],
  detail: [
    { label: '销售额', value: formatMoney(ch.sales) }, { label: '订单数', value: formatNumber(ch.orders) },
    { label: '客户数', value: formatNumber(ch.customers) }, { label: '新客', value: formatNumber(ch.new_customers) }
  ]
})))
const demoChannelCards = computed(() => [
  {
    name: '直播带货', icon: VideoCamera,
    rows: [{ label: '直播', value: channelStats.liveSessions }, { label: '销售额', value: formatMoney(channelStats.liveSales) }],
    detail: [{ label: '进行中', value: channelStats.liveSessions }, { label: '今日销售额', value: formatMoney(channelStats.liveSales) }]
  },
  {
    name: '社交推广', icon: ChatDotRound,
    rows: [{ label: '粉丝', value: formatNumber(channelStats.followers) }, { label: '新增', value: `+${formatNumber(channelStats.newFollowers)}` }],
    detail: [{ label: '粉丝', value: formatNumber(channelStats.followers) }, { label: '今日新增', value: `+${formatNumber(channelStats.newFollowers)}` }]
  },
  {
    name: '电商管理', icon: ShoppingCart,
    rows: [{ label: '商品', value: channelStats.products }, { label: '订单', value: channelStats.pendingOrders }],
    detail: [{ label: '在售', value: channelStats.products }, { label: '待处理', value: channelStats.pendingOrders }]
  },
  {
    name: '消息推送', icon: Message,
    rows: [],
    detail: [{ label: '发送', value: formatNumber(channelStats.pushSent) }, { label: '打开率', value: `${channelStats.pushOpenRate}%` }]
  }
])
const channelCards = computed(() => (dataSource.value === 'holo' ? realChannelCards.value : demoChannelCards.value))

const axisText = { axisLabel: { color: CHART.text } }
const valueAxis = { type: 'value' as const, splitLine: { lineStyle: { color: CHART.split } } }
const hBar = (rows: HoloNameValue[], color: string): EChartsOption => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 90, right: 40, top: 10, bottom: 20 },
  xAxis: { ...valueAxis },
  yAxis: { type: 'category', data: rows.map((r) => r.name).reverse(), ...axisText },
  series: [{ type: 'bar', data: rows.map((r) => r.value).reverse(), itemStyle: { color }, barWidth: 14, label: { show: true, position: 'right', formatter: (p: unknown) => formatMoney((p as { value: number }).value) } }]
})
const trendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  legend: { top: 0, textStyle: { color: CHART.text } },
  grid: { left: 70, right: 60, top: 40, bottom: 30 },
  xAxis: { type: 'category', data: holo.trend.map((t) => t.date.slice(5)), ...axisText },
  yAxis: [valueAxis, { ...valueAxis }],
  series: [
    { name: '销售额', type: 'bar', data: holo.trend.map((t) => t.sales), itemStyle: { color: THEME.primary } },
    { name: '订单数', type: 'line', yAxisIndex: 1, smooth: true, data: holo.trend.map((t) => t.orders), itemStyle: { color: THEME.warning } }
  ]
}))
const categoryOption = computed<EChartsOption>(() => hBar(holo.categories, THEME.success))
const regionOption = computed<EChartsOption>(() => hBar(holo.regions, THEME.info))
const promoOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' },
  legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: holo.promotions, label: { show: false } }]
}))

const loadCrm = async () => {
  try {
    const r = await axios.get('/api/digital-marketing/holo/crm', { params: { days: 30 } })
    Object.assign(crm, r.data)
  } catch (e) {
    console.warn('CRM 营销数据不可用', e)
  }
}
const memberTrendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, grid: { left: 60, right: 20, top: 20, bottom: 30 },
  xAxis: { type: 'category', data: crm.member_new_trend.map((t) => t.date.slice(5)), ...axisText },
  yAxis: { ...valueAxis },
  series: [{ name: '新注册', type: 'bar', data: crm.member_new_trend.map((t) => t.new_customers), itemStyle: { color: THEME.primary } }]
}))
const memberRankOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' }, legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: crm.member_rank, label: { show: false } }]
}))
const reachDays = computed(() => {
  const all = Object.values(crm.reach_trend).flat().map((t) => t.date)
  return [...new Set(all)].sort()
})
const reachTrendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, legend: { top: 0, type: 'scroll', textStyle: { color: CHART.text } },
  grid: { left: 60, right: 20, top: 40, bottom: 30 },
  xAxis: { type: 'category', data: reachDays.value.map((d) => d.slice(5)), ...axisText },
  yAxis: { ...valueAxis },
  series: crm.reach.map((ch, i) => ({
    name: ch.name, type: 'line', smooth: true,
    data: reachDays.value.map((d) => crm.reach_trend[ch.name]?.find((t) => t.date === d)?.orders ?? 0),
    itemStyle: { color: [THEME.primary, THEME.success, THEME.warning, THEME.purple, THEME.info, THEME.danger][i % 6] }
  }))
}))
const campaignTypeOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' }, legend: { orient: 'vertical', right: 0, top: 'middle', textStyle: { color: CHART.text } },
  series: [{ type: 'pie', radius: ['40%', '70%'], center: ['40%', '50%'], data: crm.campaign_types, label: { show: false } }]
}))
const reachBarOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' }, grid: { left: 90, right: 60, top: 10, bottom: 20 },
  xAxis: { ...valueAxis },
  yAxis: { type: 'category', data: crm.reach.map((r) => r.name).reverse(), ...axisText },
  series: [{ type: 'bar', data: crm.reach.map((r) => r.orders).reverse(), itemStyle: { color: THEME.info }, barWidth: 16, label: { show: true, position: 'right' } }]
}))

const loadAnalytics = async () => {
  // 优先 Hologres 真实数据（销售明细 + 促销命中）；不可用时回退本地演示数据
  try {
    const h = await axios.get('/api/digital-marketing/holo/overview', { params: { days: 30 } })
    if (h.data?.source === 'holo') {
      Object.assign(holo, h.data)
      const t = h.data.today as Record<string, number>, y = h.data.yesterday as Record<string, number>
      marketingStats.value = [
        { title: '今日销售额', value: formatMoney(t.sales), trend: pct(t.sales, y.sales), type: 'primary', icon: Money },
        { title: '今日订单数', value: formatNumber(t.orders), trend: pct(t.orders, y.orders), type: 'primary', icon: Tickets },
        { title: '今日购买客户', value: formatNumber(t.customers), trend: pct(t.customers, y.customers), type: 'primary', icon: User },
        { title: '今日新客', value: formatNumber(t.new_customers), trend: pct(t.new_customers, y.new_customers), type: 'primary', icon: UserFilled }
      ]
      dataSource.value = 'holo'
      return
    }
  } catch (e) {
    console.warn('Hologres 营销数据不可用，回退本地数据', e)
  }
  try {
    const res = await axios.get('/api/digital-marketing/analytics')
    const t = res.data.today || {}
    const ch = res.data.channels || {}
    marketingStats.value = [
      { title: '今日销售额', value: formatMoney(t.sales), trend: t.sales_trend || 0, type: 'primary', icon: Money },
      { title: '访客数量', value: formatNumber(t.visitors), trend: t.visitors_trend || 0, type: 'primary', icon: View },
      { title: '转化率', value: `${t.conversion_rate || 0}%`, trend: t.conversion_trend || 0, type: 'primary', icon: TrendCharts },
      { title: '新增会员', value: formatNumber(t.new_members), trend: t.new_members_trend || 0, type: 'primary', icon: UserFilled }
    ]
    dataSource.value = 'mock'
    Object.assign(channelStats, {
      liveSessions: ch.live?.sessions || 0,
      liveSales: ch.live?.sales || 0,
      followers: ch.social?.followers || 0,
      newFollowers: ch.social?.new_followers || 0,
      products: ch.ecommerce?.products || 0,
      pendingOrders: ch.ecommerce?.pending_orders || 0,
      pushSent: ch.push?.sent || 0,
      pushOpenRate: ch.push?.open_rate || 0
    })
  } catch (e) {
    console.error('加载营销数据失败', e)
    ElMessage.error('加载营销数据失败')
  }
}

// 会员对话框
const memberDialogVisible = ref(false)
const isEditMember = ref(false)
const editingMemberId = ref<number>()
const memberForm = reactive({
  name: '', phone: '', level: '普通', points: 0, totalSpent: '¥0',
  gender: '男', birthday: '', email: '', address: '', registerDate: ''
})

const showMemberDialog = () => {
  isEditMember.value = false
  Object.assign(memberForm, {
    name: '', phone: '', level: '普通', points: 0, totalSpent: '¥0',
    gender: '男', birthday: '', email: '', address: '', registerDate: ''
  })
  memberDialogVisible.value = true
}

const editMember = (member: any) => {
  isEditMember.value = true
  editingMemberId.value = member.id
  Object.assign(memberForm, member)
  memberDialogVisible.value = true
}

const saveMember = async () => {
  if (!memberForm.name || !memberForm.phone) {
    ElMessage.warning('请填写姓名和电话')
    return
  }

  try {
    if (isEditMember.value && editingMemberId.value) {
      await axios.put(`/api/digital-marketing/members/${editingMemberId.value}`, {
        name: memberForm.name,
        phone: memberForm.phone,
        level: memberForm.level,
        points: memberForm.points,
        total_spent: memberForm.totalSpent,
        gender: memberForm.gender,
        birthday: memberForm.birthday,
        email: memberForm.email,
        address: memberForm.address,
        register_date: memberForm.registerDate
      })
      ElMessage.success('会员更新成功')
    } else {
      await axios.post('/api/digital-marketing/members', {
        name: memberForm.name,
        phone: memberForm.phone,
        level: memberForm.level,
        points: memberForm.points,
        total_spent: memberForm.totalSpent,
        gender: memberForm.gender,
        birthday: memberForm.birthday,
        email: memberForm.email,
        address: memberForm.address,
        register_date: memberForm.registerDate
      })
      ElMessage.success('会员添加成功')
    }
    memberDialogVisible.value = false
    await loadMembers()
    loadAnalytics()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  }
}

const deleteMember = async (member: any) => {
  try {
    await ElMessageBox.confirm(`确定删除会员 "${member.name}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await axios.delete(`/api/digital-marketing/members/${member.id}`)
    ElMessage.success('删除成功')
    await loadMembers()
    loadAnalytics()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '删除失败')
    }
  }
}

// 活动对话框
const campaignDialogVisible = ref(false)
const isEditCampaign = ref(false)
const editingCampaignId = ref<number>()
const campaignForm = reactive({
  name: '',
  type: '满减活动',
  status: '未开始',
  participants: 0,
  sales: '¥0',
  endDate: ''
})

const showCampaignDialog = () => {
  isEditCampaign.value = false
  Object.assign(campaignForm, { name: '', type: '满减活动', status: '未开始', participants: 0, sales: '¥0', endDate: '' })
  campaignDialogVisible.value = true
}

const editCampaign = (campaign: any) => {
  isEditCampaign.value = true
  editingCampaignId.value = campaign.id
  Object.assign(campaignForm, campaign)
  campaignDialogVisible.value = true
}

const saveCampaign = async () => {
  if (!campaignForm.name) {
    ElMessage.warning('请填写活动名称')
    return
  }

  try {
    if (isEditCampaign.value && editingCampaignId.value) {
      await axios.put(`/api/digital-marketing/campaigns/${editingCampaignId.value}`, {
        name: campaignForm.name,
        campaign_type: campaignForm.type,
        status: campaignForm.status,
        participants: campaignForm.participants,
        sales: campaignForm.sales,
        end_date: campaignForm.endDate
      })
      ElMessage.success('活动更新成功')
    } else {
      await axios.post('/api/digital-marketing/campaigns', {
        name: campaignForm.name,
        campaign_type: campaignForm.type,
        status: campaignForm.status,
        participants: campaignForm.participants,
        sales: campaignForm.sales,
        end_date: campaignForm.endDate
      })
      ElMessage.success('活动创建成功')
    }
    campaignDialogVisible.value = false
    await loadCampaigns()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '操作失败')
  }
}

const deleteCampaign = async (campaign: any) => {
  try {
    await ElMessageBox.confirm(`确定删除活动 "${campaign.name}" 吗？`, '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await axios.delete(`/api/digital-marketing/campaigns/${campaign.id}`)
    ElMessage.success('删除成功')
    await loadCampaigns()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '删除失败')
    }
  }
}

// 工具函数
const levelTypes: Record<string, 'primary' | 'warning' | 'info'> = { 'VIP': 'primary', '金牌': 'warning', '银牌': 'info', '普通': 'info' }
const getLevelType = (level: string) => levelTypes[level] || 'info'

// 页面加载时获取数据
onMounted(() => {
  window.scrollTo(0, 0)
  loadMembers()
  loadCampaigns()
  loadAnalytics()
  loadCrm()
})
</script>

<style scoped>
.channel-tile {
  display: flex;
  gap: 12px;
}

.channel-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  color: var(--primary);
  background: var(--primary-light);
  border-radius: var(--radius-md);
}

.channel-body {
  flex: 1;
  min-width: 0;
}

.channel-body .tile-title {
  display: block;
  margin-bottom: 6px;
}

.channel-num {
  font-weight: 600;
  color: var(--text-primary);
}

.channel-actions {
  justify-content: flex-start;
}

.member-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.member-avatar {
  color: var(--primary);
  background: var(--primary-light);
  font-weight: 600;
}

.member-phone {
  display: block;
  font-size: var(--font-xs);
  color: var(--text-tertiary);
}
.source-row { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; }
.source-hint { font-size: 12px; color: var(--el-text-color-secondary); }
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-bottom: 16px; }
.coupon-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 16px; }
@media (max-width: 960px) { .grid-2, .coupon-grid { grid-template-columns: 1fr; } }
</style>
