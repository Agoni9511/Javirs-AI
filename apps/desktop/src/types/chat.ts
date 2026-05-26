import type { TaskStatus, TaskStep } from './task'

export type Role = 'user' | 'assistant'

export interface Message {
  id: string
  role: Role
  content: string
  /** API 返回的相对路径，如 /api/media/xxx.png */
  images?: string[]
  /** 各轮思考内容（工具循环中每轮 API 的 reasoning） */
  thinking?: string[]
  /** 异步任务 ID，用于对话页展示任务进度 */
  taskId?: string
  taskStatus?: TaskStatus
  taskSteps?: TaskStep[]
  createdAt: number
}
