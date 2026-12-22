// @vitest-environment jsdom
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RuleBuilder from '../src/components/RuleBuilder.vue'

describe('rule builder', () => {
  it('emits a new numeric condition without mutating the supplied rules', async () => {
    const modelValue: Record<string, any>[] = []
    const wrapper = mount(RuleBuilder, { props: { modelValue, tags: [] }, global: { stubs: { 'el-button': { template: '<button @click="$emit(\'click\')"><slot /></button>' } } } })
    await wrapper.find('button').trigger('click')
    expect(modelValue).toHaveLength(0)
    expect(wrapper.emitted('update:modelValue')?.[0][0]).toEqual([{ field: 'monetary', op: 'gte', value: 1000 }])
  })
})
