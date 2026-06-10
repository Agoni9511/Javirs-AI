export type PerceptionSource =
  | 'camera'
  | 'screen'
  | 'upload'
  | 'microphone'
  | 'system_audio'

export type PerceptionKind =
  | 'image'
  | 'ui'
  | 'ocr'
  | 'speech'
  | 'audio_event'
  | 'summary'

export type PerceptionMode = 'manual' | 'assist' | 'realtime'

export interface PerceptionSourceStatus {
  id: PerceptionSource
  title: string
  modality: 'vision' | 'audio'
  enabled: boolean
  connected: boolean
  captureMode: string
  description: string
}

export interface PerceptionEvent {
  id: string
  source: PerceptionSource
  kind: PerceptionKind
  summary: string
  text: string
  rawRef?: string | null
  metadata?: Record<string, unknown>
  createdAt: number
}

export interface PerceptionRuntimeChannels {
  screen: boolean
  camera: boolean
  microphone: boolean
  system_audio: boolean
}

export interface PerceptionRuntimeState {
  mode: PerceptionMode
  autoInject: boolean
  captureWindowSeconds: number
  channels: PerceptionRuntimeChannels
  updatedAt: number
}

export interface DesktopPerceptionRequest {
  id: string
  action: 'capture_camera_frame' | 'describe_camera_scene'
  focus: string
  status: 'pending' | 'claimed' | 'completed' | 'failed'
  createdAt: number
  claimedAt?: number | null
  completedAt?: number | null
}

export interface PerceptionStatus {
  enabled: boolean
  summary: string
  runtime: PerceptionRuntimeState
  sources: PerceptionSourceStatus[]
  recentEvents: PerceptionEvent[]
  totalRecentEvents: number
}
