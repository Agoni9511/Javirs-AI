export type TaskStepStatus = 'pending' | 'running' | 'done' | 'error'
export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface TaskStep {
  id: string
  label: string
  detail: string
  status: TaskStepStatus
  tool?: string | null
  createdAt: number
}

export interface TaskRecord {
  id: string
  prompt: string
  status: TaskStatus
  steps: TaskStep[]
  reply: string
  images: string[]
  thinking: string[]
  error?: string | null
  createdAt: number
  updatedAt: number
}
