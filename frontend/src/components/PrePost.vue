<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, post, percent, money, type Row } from '../api'
import { useTask } from '../composables'
const props = defineProps<{ campaignId: string; mode: string; data?: Row | null }>()
const emit = defineEmits<{ updated: [] }>()
const dialog = ref(false), input = ref('')
const { loading, run } = useTask()
async function open() {
  const c = await api('/marketing/campaigns/' + props.campaignId)
  input.value = JSON.stringify({ baseline_start: '2026-07-01', baseline_end: '2026-07-30', observation_start: '2026-08-01', observation_end: '2026-08-30', retention_definition: '请填写相同留存队列与完整随访口径', rows: Object.keys(c.assignments).map(one_id => ({ one_id, active_before: null, active_after: null, orders_before: null, orders_after: null, amount_before: null, amount_after: null, retained_before: null, retained_after: null, nps_before: null, nps_after: null })) }, null, 2)
  dialog.value = true
}
async function save() { let body; try { body = JSON.parse(input.value) } catch { return void ElMessage.error('请输入有效JSON') }; await post(`/analysis/${props.campaignId}/measurements?mode=${props.mode}`, body); dialog.value = false; emit('updated'); ElMessage.success('同窗口前后测数据已保存') }
</script>
<template>
  <section class="panel" style="margin-top:20px"><div class="panel-heading"><div><h2>同窗口前后测</h2><p>活跃、留存、NPS、客单价和复购变化 · {{ mode === 'real' ? '实测数据' : '模拟数据' }}</p></div><el-button :loading="loading" @click="run(open)">录入前后测数据</el-button></div><template v-if="data"><p class="field-help">前测 {{ data.baseline.join(' 至 ') }} · 后测 {{ data.observation.join(' 至 ') }}<br />{{ data.retention_definition }}</p><el-table :data="data.variants"><el-table-column prop="variant" label="分组" width="70" /><el-table-column label="活跃率变化"><template #default="{ row }">{{ percent(row.active_rate_lift) }}</template></el-table-column><el-table-column label="留存率变化"><template #default="{ row }">{{ percent(row.retention_rate_lift) }}</template></el-table-column><el-table-column label="NPS变化 / 分"><template #default="{ row }">{{ row.nps_lift ?? '—' }}</template></el-table-column><el-table-column label="客单价变化 / 元"><template #default="{ row }">{{ money(row.avg_order_amount_lift) }}</template></el-table-column><el-table-column label="复购率变化"><template #default="{ row }">{{ percent(row.repeat_rate_lift) }}</template></el-table-column></el-table><p class="field-help">活动GMV贡献 {{ percent(data.gmv_contribution) }}。{{ data.gmv_note }}</p><p class="field-help">{{ data.note }}</p></template><p class="field-help" v-else>导入全部固定分组用户的等长前后测记录后可计算。缺失值填null；留存需提供完整随访口径；不同数据模式分别保存。没有前后测数据时不推算提升。</p></section>
  <el-dialog v-model="dialog" title="录入等长窗口前后测记录" width="850px"><p class="field-help">样例已列出活动全部用户，填入实际采集数据并修改窗口日期。active为是否活跃，orders/amount为有效订单数与净消费，retained为同口径完整随访队列的留存状态，nps为0–10分调研；未知填null。每个指标只比较前后都有记录的相同用户子集。前后窗口必须等长、无重叠且后测已完整结束。</p><el-input v-model="input" type="textarea" :rows="18" /><template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" :loading="loading" @click="run(save)">校验并保存</el-button></template></el-dialog>
</template>
