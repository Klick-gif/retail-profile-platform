<script setup lang="ts">
import { computed } from 'vue'
import type { Row } from '../api'
const props = defineProps<{ modelValue: Row[]; tags: Row[] }>()
const emit = defineEmits<{ 'update:modelValue': [value: Row[]] }>()
const choices = computed(() => [...props.tags, { key: 'rfm_score', label: 'RFM得分', type: 'number' }, { key: 'category_count', label: '消费品类数', type: 'number' }])
const ops = [{ value: 'eq', label: '等于' }, { value: 'ne', label: '不等于' }, { value: 'gte', label: '大于等于' }, { value: 'lte', label: '小于等于' }, { value: 'gt', label: '大于' }, { value: 'lt', label: '小于' }, { value: 'in', label: '属于' }, { value: 'contains', label: '包含' }]
function update(index: number, key: string, value: any) {
  const list = props.modelValue.map(r => ({ ...r }))
  list[index][key] = value
  if (key === 'field') list[index].value = choices.value.find(t => t.key === value)?.type === 'number' ? 0 : ''
  if (key === 'op') list[index].value = value === 'in' ? [] : choices.value.find(t => t.key === list[index].field)?.type === 'number' ? 0 : ''
  emit('update:modelValue', list)
}
function numeric(rule: Row) { return choices.value.find(t => t.key === rule.field)?.type === 'number' && !['in', 'contains'].includes(rule.op) }
</script>
<template>
  <div class="rule-builder"><div class="rule-row" v-for="(rule, index) in modelValue" :key="index"><el-select :model-value="rule.field" placeholder="选择标签" @update:model-value="(v: any) => update(index, 'field', v)"><el-option v-for="tag in choices" :key="tag.key" :label="tag.label" :value="tag.key" /></el-select><el-select :model-value="rule.op" @update:model-value="(v: any) => update(index, 'op', v)"><el-option v-for="op in ops" :key="op.value" :label="op.label" :value="op.value" /></el-select><el-input-number v-if="numeric(rule)" :model-value="rule.value" controls-position="right" @update:model-value="(v: any) => update(index, 'value', v)" /><el-input v-else :model-value="Array.isArray(rule.value) ? rule.value.join(',') : String(rule.value ?? '')" :placeholder="rule.op === 'in' ? '多个值用英文逗号分隔' : '输入条件值'" @update:model-value="(v: any) => update(index, 'value', rule.op === 'in' ? v.split(',').map((x: string) => x.trim()).filter(Boolean) : v)" /><el-button text type="danger" aria-label="移除条件" @click="emit('update:modelValue', modelValue.filter((_, i) => i !== index))">移除</el-button></div><el-button plain size="small" @click="emit('update:modelValue', [...modelValue, { field: 'monetary', op: 'gte', value: 1000 }])">＋ 添加条件</el-button><p class="field-help" v-if="!modelValue.length">未设置条件时匹配全部用户。</p></div>
</template>
