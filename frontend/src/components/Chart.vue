<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart, RadarChart, FunnelChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, RadarComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([BarChart, LineChart, PieChart, RadarChart, FunnelChart, GridComponent, TooltipComponent, LegendComponent, RadarComponent, CanvasRenderer])
const props = withDefaults(defineProps<{ option: Record<string, any>; height?: string }>(), { height: '300px' })
const host = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
function draw() { chart?.setOption({ color: ['#24705c', '#82ad94', '#e3b46c', '#8ca6bc', '#c48371', '#b8c7b1'], textStyle: { fontFamily: 'Microsoft YaHei, sans-serif', color: '#66736e' }, ...props.option }, true) }
onMounted(() => { if (host.value) { chart = echarts.init(host.value); draw(); observer = new ResizeObserver(() => chart?.resize()); observer.observe(host.value) } })
watch(() => props.option, draw, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
</script>
<template><div ref="host" :style="{ height, width: '100%' }" role="img" aria-label="数据分析图表"></div></template>
