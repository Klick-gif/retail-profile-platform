<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, put, type Row } from '../api'
import ModelSettings from '../components/ModelSettings.vue'
import { snapshotDate, useTask } from '../composables'

const settings = ref<Row>()
const logs = ref<Row[]>([])
const reference = ref('')
const { loading, run } = useTask()

async function load() {
  [settings.value, logs.value] = await Promise.all([api('/system/settings'), api('/system/logs')])
  reference.value = settings.value!.reference_date || ''
}

async function saveReference() {
  settings.value = await put('/system/settings', { reference_date: reference.value || null })
  snapshotDate.value = settings.value!.resolved_reference_date
  await loadLogs()
  ElMessage.success('观察日已更新，画像已重新计算')
}

async function loadLogs() {
  logs.value = await api('/system/logs')
}

onMounted(() => run(load))
</script>

<template>
  <div v-if="settings" v-loading="loading" class="section-stack">
    <div class="chart-grid primary-charts settings-grid">
      <ModelSettings :initial="settings.llm" />

      <section class="panel">
        <div class="panel-heading">
          <div>
            <h2>画像观察口径</h2>
            <p>对历史数据使用业务观察日，避免将所有用户误判为沉睡或流失</p>
          </div>
        </div>
        <el-form label-position="top" class="form-full">
          <el-form-item label="观察日期">
            <el-date-picker v-model="reference" type="date" value-format="YYYY-MM-DD"
              clearable placeholder="自动采用数据中最新业务日期" />
          </el-form-item>
          <p class="field-help">留空时自动推断，当前解析为 {{ settings.resolved_reference_date }}。调整后重新计算画像，已有分群会根据快照变化标记为待更新。</p>
          <el-button type="primary" :loading="loading" @click="run(saveReference)">保存并重新计算</el-button>
        </el-form>
        <el-divider />
        <h3>运行信息</h3>
        <el-descriptions :column="1" size="small">
          <el-descriptions-item label="平台版本">{{ settings.version }}</el-descriptions-item>
          <el-descriptions-item label="数据存储">{{ settings.storage }}</el-descriptions-item>
          <el-descriptions-item label="投放模式">{{ settings.delivery_mode }}</el-descriptions-item>
        </el-descriptions>
        <a href="/docs" target="_blank" class="text-link">查看交互式 API 文档 ↗</a>
      </section>
    </div>

    <section class="panel">
      <div class="panel-heading">
        <div>
          <h2>操作日志</h2>
          <p>最近100条数据接入、画像、分群、营销与报告操作</p>
        </div>
        <el-button @click="run(loadLogs)">刷新日志</el-button>
      </div>
      <el-table :data="logs" max-height="450">
        <el-table-column prop="time" label="时间（UTC）" width="210" />
        <el-table-column prop="action" label="操作" width="135" />
        <el-table-column prop="detail" label="详情" min-width="350" />
      </el-table>
    </section>
  </div>
</template>

<style scoped>
.settings-grid {
  align-items: start;
  margin-bottom: 0;
}
</style>
