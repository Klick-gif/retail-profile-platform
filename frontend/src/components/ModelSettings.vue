<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { integer, post, put } from '../api'
import { useTask } from '../composables'

interface ConnectionStatus {
  enabled: boolean
  configured: boolean
  mode: 'local' | 'remote'
  base_url: string
  model: string
  max_output_tokens: number
  daily_token_budget: number
  reserved_tokens_today: number
  timeout_seconds: number
}

const props = defineProps<{ initial: ConnectionStatus }>()
const status = ref({ ...props.initial })
const form = ref(editableFields(props.initial))
const apiKey = ref('')
const clearKey = ref(false)
const tested = ref(false)
const action = ref<'save' | 'test'>('save')
const { loading, run } = useTask()

function editableFields(connection: ConnectionStatus) {
  return {
    enabled: connection.enabled,
    base_url: connection.base_url,
    model: connection.model,
    max_output_tokens: connection.max_output_tokens,
    daily_token_budget: connection.daily_token_budget,
    timeout_seconds: connection.timeout_seconds,
  }
}

function payload() {
  return { ...form.value, api_key: apiKey.value.trim() || null, clear_api_key: clearKey.value }
}

async function save() {
  status.value = await put<ConnectionStatus>('/system/llm', payload())
  form.value = editableFields(status.value)
  apiKey.value = ''
  clearKey.value = false
  ElMessage.success('模型配置已保存')
}

async function test() {
  tested.value = false
  const result = await post<{ reserved_tokens_today: number }>('/system/llm/test', payload())
  status.value.reserved_tokens_today = result.reserved_tokens_today
  tested.value = true
}

function submit(kind: 'save' | 'test') {
  if (loading.value) return
  action.value = kind
  return run(kind === 'save' ? save : test)
}

watch([form, apiKey, clearKey], () => { tested.value = false }, { deep: true })
</script>

<template>
  <section class="panel model-settings">
    <div class="panel-heading">
      <div>
        <h2>大模型配置台</h2>
        <p>连接 OpenAI 兼容服务，用于智能分析与营销文案。</p>
      </div>
      <el-tag :type="status.mode === 'remote' ? 'success' : 'info'" effect="plain">
        {{ status.mode === 'remote' ? '远程模型' : '本地分析' }}
      </el-tag>
    </div>

    <el-form :disabled="loading" label-position="top" novalidate @submit.prevent="submit('save')">
      <div class="model-toggle">
        <div>
          <strong>启用远程模型</strong>
          <p>开启并配置密钥后，智能分析将调用所选模型。</p>
        </div>
        <el-switch v-model="form.enabled" aria-label="启用远程模型" />
      </div>

      <el-form-item label="API 地址">
        <el-input v-model.trim="form.base_url" placeholder="https://服务地址/v1"
          autocomplete="off" :maxlength="2048" spellcheck="false" />
      </el-form-item>
      <el-form-item label="模型名称">
        <el-input v-model.trim="form.model" placeholder="输入服务商提供的模型 ID"
          autocomplete="off" :maxlength="256" spellcheck="false" />
      </el-form-item>
      <el-form-item label="API Key" class="key-field">
        <el-input v-model="apiKey" aria-label="API Key" type="password" show-password :disabled="clearKey"
          autocomplete="new-password" :maxlength="8192"
          :placeholder="status.configured ? '已配置，同一 API 地址下留空保留' : '输入服务商提供的 API Key'" />
        <el-checkbox v-if="status.configured" v-model="clearKey" :disabled="!!apiKey.trim()">
          清除当前密钥
        </el-checkbox>
      </el-form-item>

      <div class="model-limits">
        <el-form-item label="单次输出上限（Token）">
          <el-input-number v-model="form.max_output_tokens" :min="1" :precision="0" controls-position="right" />
        </el-form-item>
        <el-form-item label="每日预算（Token）">
          <el-input-number v-model="form.daily_token_budget" :min="0" :precision="0" controls-position="right" />
        </el-form-item>
        <el-form-item label="调用超时（秒）">
          <el-input-number v-model="form.timeout_seconds" :min="0.1" :step="0.1" controls-position="right" />
        </el-form-item>
      </div>

      <div class="model-usage">
        <span>今日已预留（UTC）</span>
        <strong>{{ integer(status.reserved_tokens_today) }} / {{ integer(status.daily_token_budget) }} Token</strong>
      </div>

      <el-alert v-if="tested" title="连接成功。当前表单的模型已响应。" type="success" show-icon :closable="false" />

      <div class="model-actions">
        <p>测试会计入预算。保存后立即生效。</p>
        <div class="model-buttons">
          <el-button :loading="loading && action === 'test'" :disabled="clearKey"
            @click="submit('test')">测试连接</el-button>
          <el-button type="primary" native-type="submit" :loading="loading && action === 'save'">保存配置</el-button>
        </div>
      </div>
    </el-form>
  </section>
</template>

<style scoped>
.model-toggle,
.model-usage,
.model-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.model-toggle {
  margin: 4px 0 18px;
  padding: 12px 14px;
  border: 1px solid #e4ede5;
  border-radius: 8px;
  background: #f4f8f4;
}
.model-toggle p,
.model-actions p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: #586f61;
}
.model-limits {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.model-limits .el-input-number {
  width: 100%;
}
.key-field :deep(.el-checkbox) {
  margin: 3px 0 -8px;
}
.model-usage {
  flex-wrap: wrap;
  margin: 0 0 15px;
  color: #526b5d;
  font-size: 12px;
}
.model-usage strong {
  font-variant-numeric: tabular-nums;
}
.model-actions {
  flex-wrap: wrap;
  margin-top: 15px;
  padding-top: 15px;
  border-top: 1px solid #e5ebe1;
}
.model-actions p {
  margin: 0;
}
.model-buttons {
  display: flex;
  gap: 8px;
}
.model-buttons :deep(.el-button + .el-button) {
  margin-left: 0;
}
@media (max-width: 1150px) {
  .model-limits { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .model-limits { grid-template-columns: 1fr; gap: 0; }
  .model-buttons { justify-content: flex-end; width: 100%; }
}
</style>
