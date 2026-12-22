<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Promotion, Download, MagicStick } from '@element-plus/icons-vue'
import { api, parseSSE, downloadReport, type Row } from '../api'
import { useTask } from '../composables'
const status = ref<Row>(), groups = ref<Row[]>([]), segmentId = ref(''), question = ref(''), purpose = ref('chat'), messages = ref<Row[]>([])
const thinking = ref(false), chatBody = ref<HTMLDivElement>(), lastConversation = ref(''), history = ref<Row[]>([]), reportDialog = ref(false), reportText = ref('')
const { loading, run } = useTask()
let controller: AbortController | undefined
const suggestions = ['总结当前用户画像与生命周期分布', '哪些用户适合优先维护？给出营销建议', '检查数据质量，说明清洗与身份归并规则', '为目标用户生成短信和APP推送文案', '目前能评估营销效果与ROI吗？']
async function scrollBottom() { await nextTick(); if (chatBody.value) chatBody.value.scrollTop = chatBody.value.scrollHeight }
async function send(text?: string) {
  const content = (text || question.value).trim()
  if (!content || thinking.value) return
  const previous = messages.value.filter(m => ['user', 'assistant'].includes(m.role)).slice(-6).map(m => ({ role: m.role, content: m.content.slice(0, 4000) }))
  messages.value.push({ role: 'user', content }); messages.value.push({ role: 'assistant', content: '', provider: '加载中' })
  const answer = messages.value[messages.value.length - 1]
  question.value = ''; thinking.value = true; lastConversation.value = ''; controller = new AbortController()
  await scrollBottom()
  try {
    const response = await fetch('/api/llm/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal, body: JSON.stringify({ question: content, segment_id: segmentId.value || null, purpose: purpose.value, history: previous }) })
    if (!response.ok) { const body = await response.json(); throw new Error(typeof body.detail === 'string' ? body.detail : '请求参数无效') }
    const reader = response.body!.getReader(), decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
      const parsed = parseSSE(buffer); buffer = parsed.rest
      for (const event of parsed.events) {
        if (event.type === 'meta') { answer.provider = event.provider === 'remote' ? '远程大模型' : '本地数据分析'; answer.sources = event.sources }
        if (event.type === 'delta') answer.content += event.content
        if (event.type === 'error') { answer.content += '\n\n调用失败：' + event.message; ElMessage.error(event.message) }
        if (event.type === 'done' && event.status === 'complete') lastConversation.value = event.id
      }
      await scrollBottom()
      if (done) break
    }
    history.value = await api('/llm/history'); status.value = await api('/llm/status')
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') answer.content += '\n\n已停止生成。'
    else { const text = error instanceof Error ? error.message : '分析请求失败'; answer.content += '\n\n' + text; ElMessage.error(text) }
  } finally { thinking.value = false }
}
async function previewReport() { reportText.value = (await api('/reports/preview')).markdown; reportDialog.value = true }
function showHistory(h: Row) { if (thinking.value) return; messages.value = [{ role: 'user', content: h.question }, { role: 'assistant', content: h.answer, provider: h.provider === 'remote' ? '远程大模型' : '本地数据分析' }]; lastConversation.value = h.status === 'complete' ? h.id : '' }
onMounted(() => run(async () => { [status.value, groups.value, history.value] = await Promise.all([api('/llm/status'), api('/segments'), api('/llm/history')]) }))
onBeforeUnmount(() => controller?.abort())
</script>
<template>
  <Teleport to="#page-actions"><div class="actions"><el-button @click="run(previewReport)">综合报告预览</el-button><el-dropdown @command="(format: string) => downloadReport(format, lastConversation ? { conversation_id: lastConversation } : {})"><el-button type="primary" :icon="Download">导出分析报告</el-button><template #dropdown><el-dropdown-menu><el-dropdown-item command="pdf">导出 PDF</el-dropdown-item><el-dropdown-item command="docx">导出 Word</el-dropdown-item><el-dropdown-item command="md">导出 Markdown</el-dropdown-item></el-dropdown-menu></template></el-dropdown></div></Teleport>
  <div class="chat-layout" v-loading="loading"><section class="panel chat-panel"><div class="chat-toolbar"><div style="display:flex;align-items:center;gap:9px"><el-icon color="#377c5f"><MagicStick /></el-icon><strong style="font-size:13px;font-weight:500">零售分析助手</strong><el-tag type="success" effect="plain">{{ status?.mode === 'remote' ? '远程模型' : '本地分析' }}</el-tag></div><el-select v-model="segmentId" clearable placeholder="全部用户" style="width:190px" :disabled="thinking"><el-option v-for="s in groups" :key="s.id" :value="s.id" :label="s.name" /></el-select></div><div class="chat-body" ref="chatBody"><div v-if="!messages.length" class="empty-hint"><span class="metric-icon green" style="width:48px;height:48px;font-size:25px;margin:25px auto"><el-icon><MagicStick /></el-icon></span><h3>今天，想从数据中发现什么？</h3><p>探索用户特征，生成营销文案，或复盘活动效果。回答会结合当前统计事实和本地知识检索。</p><p v-if="status?.mode === 'remote'">远程模型已启用，输入问题开始分析。</p><p v-else>当前使用本地规则与模板。<router-link to="/settings" class="text-link">配置远程模型 ↗</router-link></p></div><article v-for="(m, index) in messages" :key="index" class="chat-message" :class="m.role"><small>{{ m.role === 'user' ? '你' : m.provider || '分析助手' }}</small><p>{{ m.content || '正在分析数据…' }}</p><small v-if="m.sources" style="margin-top:8px">依据 {{ m.sources.length }} 项统计与规则证据</small></article></div><div class="chat-compose"><el-input v-model="question" type="textarea" :rows="3" placeholder="输入问题，例如：高价值用户有哪些特征？" maxlength="4000" @keydown.ctrl.enter.prevent="send()" /><div class="compose-actions"><span>Ctrl + Enter 发送 · 结论以当前观察日为准</span><div style="display:flex;gap:10px"><el-select v-model="purpose" style="width:110px" size="small" :disabled="thinking"><el-option label="对话分析" value="chat" /><el-option label="营销文案" value="copy" /><el-option label="智能报告" value="report" /></el-select><el-button v-if="thinking" size="small" @click="controller?.abort()">停止生成</el-button><el-button v-else type="primary" size="small" :icon="Promotion" :disabled="!question.trim()" @click="send()">发送</el-button></div></div></div></section><aside class="section-stack chat-aside"><section class="panel"><div class="panel-heading"><h2>试着这样问</h2></div><button class="suggestion" v-for="s in suggestions" :key="s" @click="send(s)">{{ s }} <span style="float:right">↗</span></button><p class="field-help">数据范围：画像统计、标签口径、策略模板和活动实测摘要。不会把手机号发送给模型。</p></section><section class="panel"><div class="panel-heading"><h2>最近分析</h2></div><button v-for="h in history.slice(0, 5)" :key="h.id" class="suggestion" @click="showHistory(h)">{{ h.question }}<small class="log-time" style="display:block;margin-top:5px">{{ h.created_at.slice(0, 10) }} · {{ h.status === 'complete' ? '已完成' : '未完成' }}</small></button><p class="field-help" v-if="!history.length">完成一次分析后将在这里保留记录。</p></section></aside></div>
  <el-dialog v-model="reportDialog" title="综合分析报告预览" width="850px"><div class="report-preview">{{ reportText }}</div><template #footer><el-button @click="downloadReport('docx')">导出 Word</el-button><el-button type="primary" @click="downloadReport('pdf')">导出 PDF</el-button></template></el-dialog>
</template>
