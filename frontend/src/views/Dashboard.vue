<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Refresh, Download, User, ShoppingBag, Coin, Goods } from '@element-plus/icons-vue'
import Chart from '../components/Chart.vue'
import { api, downloadReport, integer, money, percent, type Row } from '../api'
import { snapshotDate, useTask } from '../composables'
const d = ref<Row>()
const router = useRouter()
const { loading, run } = useTask()
async function load() { d.value = await api('/dashboard'); snapshotDate.value = d.value!.snapshot.reference_date }
onMounted(() => run(load))
const cards = computed(() => d.value ? [
  { label: '统一用户总数', value: integer(d.value.metrics.users), unit: '位', detail: `${integer(d.value.snapshot.cross_channel_users)} 位跨渠道用户`, icon: User, tone: 'green' },
  { label: '累计净消费', value: money(d.value.metrics.net_gmv), unit: '元', detail: '已排除退货及退货状态未知订单', icon: Coin, tone: 'gold' },
  { label: '有效消费订单', value: integer(d.value.metrics.orders), unit: '笔', detail: `复购用户占比 ${percent(d.value.metrics.repeat_purchase_rate)}`, icon: ShoppingBag, tone: 'blue' },
  { label: '平均订单金额', value: money(d.value.metrics.avg_order_amount), unit: '元', detail: `新客及活跃客占比 ${percent(d.value.metrics.active_rate)}`, icon: Goods, tone: 'rose' },
] : [])
const trend = computed(() => ({ tooltip: { trigger: 'axis' }, legend: { top: 6, right: 0, icon: 'circle' }, grid: { top: 52, left: 65, right: 55, bottom: 35 }, xAxis: { type: 'category', data: d.value?.trends.map((x: Row) => x.month), axisTick: { show: false }, axisLine: { lineStyle: { color: '#e9eeea' } } }, yAxis: [{ type: 'value', name: '净消费 / 元', axisLabel: { formatter: (value: number) => value >= 10000 ? (value / 10000) + '万' : value }, splitLine: { lineStyle: { type: 'dashed', color: '#e9eeea' } } }, { type: 'value', name: '订单 / 笔', splitLine: { show: false } }], series: [{ name: '净消费', type: 'line', smooth: true, showSymbol: false, areaStyle: { opacity: .08 }, lineStyle: { width: 3 }, data: d.value?.trends.map((x: Row) => x.gmv) }, { name: '有效订单', type: 'bar', yAxisIndex: 1, barMaxWidth: 18, itemStyle: { borderRadius: [4, 4, 0, 0], color: '#dae8dc' }, data: d.value?.trends.map((x: Row) => x.orders) }] }))
const lifecycle = computed(() => ({ tooltip: { trigger: 'item' }, legend: { bottom: 0, icon: 'circle', itemWidth: 8, textStyle: { fontSize: 11 } }, series: [{ type: 'pie', radius: ['52%', '74%'], center: ['50%', '43%'], label: { show: false }, itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 5 }, data: d.value?.lifecycle }] }))
const categories = computed(() => ({ tooltip: { trigger: 'axis' }, grid: { top: 10, bottom: 25, left: 85, right: 20 }, xAxis: { type: 'value', splitLine: { lineStyle: { type: 'dashed', color: '#edf0ec' } } }, yAxis: { type: 'category', inverse: true, data: d.value?.categories.map((x: Row) => x.name), axisLine: { show: false }, axisTick: { show: false } }, series: [{ type: 'bar', barMaxWidth: 14, itemStyle: { borderRadius: [0, 4, 4, 0] }, data: d.value?.categories.map((x: Row) => x.value) }] }))
</script>
<template>
  <Teleport to="#page-actions"><div class="actions"><el-button :icon="Refresh" :loading="loading" @click="run(load)">刷新数据</el-button><el-button type="primary" :icon="Download" @click="downloadReport('pdf')">导出报告</el-button></div></Teleport>
  <div v-loading="loading" class="dashboard" v-if="d">
    <div class="insight-strip"><div class="insight-symbol">↗</div><div><strong>连接多渠道，看到完整的用户</strong><p>{{ d.snapshot.sources.length }} 个业务数据源已整合 · {{ integer(d.snapshot.clean_rows) }} 条清洗记录 · 观察日 {{ d.snapshot.reference_date }}</p></div><el-button text @click="router.push('/intelligence')">探索智能分析 <el-icon><ArrowRight /></el-icon></el-button></div>
    <div class="metrics-grid"><article v-for="card in cards" :key="card.label" class="metric-card"><div class="metric-top"><span>{{ card.label }}</span><span class="metric-icon" :class="card.tone"><el-icon><component :is="card.icon" /></el-icon></span></div><div class="metric-value">{{ card.value }}<small>{{ card.unit }}</small></div><p>{{ card.detail }}</p></article></div>
    <div class="chart-grid primary-charts"><section class="panel"><div class="panel-heading"><div><h2>消费趋势</h2><p>按月汇总有效订单与净消费额</p></div><span class="subtle-badge">完整观察期</span></div><Chart :option="trend" height="310px" /></section><section class="panel"><div class="panel-heading"><div><h2>用户生命周期</h2><p>最近消费与首次消费共同判定</p></div><router-link to="/profiles" class="text-link">查看画像 ↗</router-link></div><Chart :option="lifecycle" height="310px" /></section></div>
    <div class="chart-grid secondary-charts"><section class="panel"><div class="panel-heading"><div><h2>用户价值分层</h2><p>RFM 排名综合评估</p></div></div><div class="value-list"><div v-for="(item, i) in d.value_groups" :key="item.name" class="value-row"><div class="value-label"><span class="rank-number">0{{ i + 1 }}</span><div><strong>{{ item.name }}</strong><span>{{ percent(item.value / d.metrics.users) }} 的用户</span></div><b>{{ integer(item.value) }}<small> 位</small></b></div><div class="progress-track"><i :style="{ width: percent(item.value / d.metrics.users), background: ['#24705c', '#91b7a1', '#d5c491'][i] }"></i></div></div></div></section><section class="panel"><div class="panel-heading"><div><h2>偏好品类分布</h2><p>以用户购买次数最多的品类归属</p></div></div><Chart :option="categories" height="250px" /></section><section class="panel next-panel"><span class="eyebrow">NEXT STEP</span><h2>从洞察，到行动</h2><p>组合画像标签发现目标人群，制定专属营销策略。</p><router-link to="/segments" class="next-link">创建目标分群 <span>↗</span></router-link><router-link to="/marketing" class="next-link">查看策略模板 <span>↗</span></router-link><router-link to="/analysis" class="next-link">评估活动效果 <span>↗</span></router-link></section></div>
  </div><el-skeleton v-else :rows="12" animated />
</template>
