/** 构建时由 vite 注入：default-config + config.local 合并结果 */
declare const __JARVIS_CONFIG__: {
  displayName: string
  api?: { baseUrl?: string }
}

const cfg = __JARVIS_CONFIG__

export const displayName = cfg.displayName

/** 桌面连本机 Python API；可用 apps/desktop/.env 的 VITE_API_BASE_URL 覆盖 */
export const apiBaseUrl =
  import.meta.env.VITE_API_BASE_URL ||
  cfg.api?.baseUrl ||
  'http://127.0.0.1:8765'
