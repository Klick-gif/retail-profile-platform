<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Connection, Upload, Refresh } from '@element-plus/icons-vue'
import { api, post, put, integer, type Row } from '../api'
import { snapshotDate, useTask } from '../composables'
const sources = ref<Row[]>([]), quality = ref<Row>(), imports = ref<Row[]>([])
const dialog = ref(false), method = ref('file'), source = ref('online_mall'), file = ref<File>(), url = ref(''), table = ref('orders')
const { loading, run } = useTask()
const { loading: importing, run: importTask } = useTask()
const issueLabels: Record<string, string> = { invalid_or_missing_age: '年龄缺失或异常', invalid_amount: '金额无效', invalid_order: '订单字段无效', invalid_quantity: '数量无效', high_amount_flagged_retained: '高金额异常标记（保留）', unknown_is_return: '退货状态未知', unknown_coupon_used: '用券状态未知', invalid_date: '日期无效', missing_identity: '缺失身份标识', invalid_satisfaction: '满意度超出范围' }
const issues = computed(() => quality.value?.sources.flatMap((s: Row) => Object.entries(s.issues).filter(([, count]) => Number(count) > 0).map(([key, count]) => ({ source: s.name, name: issueLabels[key] || key, count }))) || [])
async function load() { [sources.value, quality.value, imports.value] = await Promise.all([api('/data/sources'), api('/data/quality'), api('/data/imports')]); snapshotDate.value = quality.value!.reference_date }
async function rebuild() { await post('/data/rebuild'); await load(); ElMessage.success('数据与画像已重新计算') }
async function upload() {
  if (method.value === 'api') {
    if (!url.value) return void ElMessage.warning('请输入数据源接口地址')
    await post('/data/sync/api', { source: source.value, url: url.value })
  } else {
    if (!file.value) return void ElMessage.warning('请先选择文件')
    const body = new FormData(); body.append('source', source.value); body.append('file', file.value)
    if (method.value === 'sqlite') body.append('table', table.value)
    await api(method.value === 'sqlite' ? '/data/sync/sqlite' : '/data/import', { method: 'POST', body })
  }
  dialog.value = false; await load(); ElMessage.success('导入完成，画像已自动更新')
}
async function toggle(s: Row, enabled: boolean) { await put('/data/sources/' + s.source, { enabled, description: s.description }); await load() }
onMounted(() => run(load))
</script>
<template>
  <Teleport to="#page-actions"><div class="actions"><el-button :icon="Refresh" :loading="loading" @click="run(rebuild)">重建画像</el-button><el-button type="primary" :icon="Upload" @click="dialog = true">接入数据</el-button></div></Teleport>
  <div class="section-stack" v-loading="loading">
    <div class="mini-metrics" v-if="quality"><div class="mini-metric" v-for="item in [{ label: '原始记录', value: quality.input_rows }, { label: '清洗后记录', value: quality.clean_rows }, { label: '删除重复', value: quality.duplicate_rows }, { label: '隔离无效记录', value: quality.rejected_rows }]" :key="item.label"><span>{{ item.label }}</span><strong>{{ integer(item.value) }}<small class="muted"> 行</small></strong></div></div>
    <div class="source-grid"><section class="panel" v-for="s in sources" :key="s.source"><div class="source-card"><span class="metric-icon green"><el-icon><Connection /></el-icon></span><div><h3>{{ s.name }}</h3><span class="muted">{{ s.source }}</span></div><el-switch style="margin-left:auto" :model-value="s.enabled" :aria-label="'启用' + s.name" @change="(v: any) => run(() => toggle(s, Boolean(v)))" /></div><div class="source-stats"><div><small>原始记录</small><strong>{{ integer(s.input_rows) }}</strong></div><div><small>保留记录</small><strong>{{ integer(s.clean_rows) }}</strong></div><div><small>记录保留率</small><strong>{{ s.quality_score }}<small>%</small></strong></div></div><p class="field-help">必要字段：{{ s.required_fields.join('、') }}</p></section></div>
    <section class="panel"><div class="panel-heading"><div><h2>数据质量报告</h2><p>保留率 = 清洗后记录 ÷ 原始记录；异常标记可能重叠，不相加为隔离数</p></div><el-tag type="success" effect="plain">One-ID 已映射</el-tag></div><el-tabs><el-tab-pane label="清洗汇总"><el-table :data="quality?.sources || []"><el-table-column prop="name" label="数据源" /><el-table-column prop="input_rows" label="原始行数" /><el-table-column prop="clean_rows" label="保留行数" /><el-table-column prop="duplicate_rows" label="重复行数" /><el-table-column prop="rejected_rows" label="隔离行数" /><el-table-column prop="conflicting_duplicate_rows" label="重复内容冲突" /></el-table></el-tab-pane><el-tab-pane label="异常明细"><el-table :data="issues" max-height="400"><el-table-column prop="source" label="数据源" /><el-table-column prop="name" label="检查项" min-width="220" /><el-table-column prop="count" label="记录数" /></el-table></el-tab-pane><el-tab-pane label="导入记录"><el-table :data="imports" empty-text="尚无新增导入，当前使用项目提供的原始数据"><el-table-column prop="display_name" label="文件名称" /><el-table-column prop="source" label="数据源" /><el-table-column prop="method" label="接入方式" /><el-table-column prop="rows" label="记录数" /><el-table-column prop="created_at" label="导入时间" min-width="190" /></el-table></el-tab-pane></el-tabs><p class="field-help">手机号、会员号、平台账号为共享身份键；各渠道用户ID只在本渠道内生效。年龄异常留空，城市与职业优先采用会员资料，缺失时回填其他渠道。高金额异常只标记，不自动删除。</p></section>
  </div>
  <el-dialog v-model="dialog" title="接入业务数据" width="620px"><el-form label-position="top" class="form-full"><el-form-item label="接入方式"><el-radio-group v-model="method"><el-radio-button value="file">CSV / Excel</el-radio-button><el-radio-button value="api">API 接口</el-radio-button><el-radio-button value="sqlite">SQLite 同步</el-radio-button></el-radio-group></el-form-item><el-form-item label="目标数据源"><el-select v-model="source"><el-option v-for="s in sources" :key="s.source" :value="s.source" :label="s.name" /></el-select></el-form-item><template v-if="method === 'api'"><el-form-item label="数据接口 URL"><el-input v-model="url" placeholder="https://example.com/api/orders" /></el-form-item><p class="field-help">接口返回 JSON 记录数组，或包含 records 数组的对象。单次最多20MB。</p></template><template v-else><el-form-item :label="method === 'sqlite' ? 'SQLite 数据库文件' : '数据文件'"><input type="file" :accept="method === 'sqlite' ? '.db,.sqlite,.sqlite3' : '.csv,.xlsx,.xlsm'" @change="e => file = (e.target as HTMLInputElement).files?.[0]" /></el-form-item><el-form-item v-if="method === 'sqlite'" label="数据表名称"><el-input v-model="table" /></el-form-item><p class="field-help">导入会追加到对应渠道并按业务ID去重。CSV支持 UTF-8 与 GB18030；Excel读取第一个工作表。测试样例 upload_sample.csv 应选择“画像导入”。</p></template></el-form><template #footer><el-button @click="dialog = false">取消</el-button><el-button type="primary" :loading="importing" @click="importTask(upload)">导入并更新画像</el-button></template></el-dialog>
</template>
