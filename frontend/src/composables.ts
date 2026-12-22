import { ref } from 'vue'

export const snapshotDate = ref('加载中')
export const snapshotVersion = ref(0)
export function useTask() {
  const loading = ref(false)
  async function run(task: () => Promise<unknown>) {
    loading.value = true
    try { await task() } catch { /* API errors are displayed at the request boundary. */ }
    finally { loading.value = false }
  }
  return { loading, run }
}
