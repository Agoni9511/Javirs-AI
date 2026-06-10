import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { PerceptionEvent, PerceptionRuntimeState, PerceptionStatus } from '@/types/perception'

export const usePerceptionStore = defineStore('perception', () => {
  const status = ref<PerceptionStatus | null>(null)
  const runtime = ref<PerceptionRuntimeState | null>(null)
  const events = ref<PerceptionEvent[]>([])
  const loading = ref(false)
  const submitting = ref(false)
  const error = ref('')

  function setStatus(value: PerceptionStatus | null) {
    status.value = value
    runtime.value = value?.runtime ?? runtime.value
  }

  function setRuntime(value: PerceptionRuntimeState | null) {
    runtime.value = value
    if (status.value && value) {
      status.value = { ...status.value, runtime: value }
    }
  }

  function setEvents(value: PerceptionEvent[]) {
    events.value = value
  }

  function prependEvent(event: PerceptionEvent) {
    events.value = [event, ...events.value].slice(0, 24)
  }

  function setLoading(value: boolean) {
    loading.value = value
  }

  function setSubmitting(value: boolean) {
    submitting.value = value
  }

  function setError(value: string) {
    error.value = value
  }

  return {
    status,
    runtime,
    events,
    loading,
    submitting,
    error,
    setStatus,
    setRuntime,
    setEvents,
    prependEvent,
    setLoading,
    setSubmitting,
    setError,
  }
})
