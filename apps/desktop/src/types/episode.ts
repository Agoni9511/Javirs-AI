export type EpisodicCategory =
  | 'daily_ops'
  | 'file_open'
  | 'app_launch'
  | 'terminal'
  | 'window_ui'
  | 'filesystem'
  | 'wechat'
  | 'misc'

export type EpisodicStatus = 'active' | 'archived'

export interface EpisodicEpisode {
  id: string
  category: EpisodicCategory
  title: string
  summary: string
  reuseHint: string
  recommended: string[]
  antiPatterns: string[]
  tags: string[]
  status: EpisodicStatus
  useCount: number
  successCount: number
  sourceTaskId?: string | null
  sourceChatRounds: number[]
  sourceChatMessageIds: string[]
  createdAt: number
  updatedAt: number
  lastUsedAt?: number | null
}

export interface EpisodeListResult {
  total: number
  entries: EpisodicEpisode[]
}

export interface UpsertEpisodePayload {
  category: EpisodicCategory
  title: string
  summary: string
  reuseHint?: string
  recommended?: string[]
  antiPatterns?: string[]
  tags?: string[]
  status?: EpisodicStatus
}

export const EPISODIC_CATEGORY_LABELS: Record<EpisodicCategory, string> = {
  daily_ops: '日常操作',
  file_open: '打开文件',
  app_launch: '启动应用',
  terminal: '终端命令',
  window_ui: '窗口/UI',
  filesystem: '文件读写',
  wechat: '微信',
  misc: '其他',
}
