import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import fs from 'node:fs'
import path from 'node:path'
import { resolve } from 'node:path'

const host = process.env.TAURI_DEV_HOST
const repoRoot = path.resolve(__dirname, '../..')

function deepMerge(
  base: Record<string, unknown>,
  override: Record<string, unknown>,
): Record<string, unknown> {
  for (const [key, value] of Object.entries(override)) {
    if (
      value &&
      typeof value === 'object' &&
      !Array.isArray(value) &&
      typeof base[key] === 'object' &&
      base[key] !== null &&
      !Array.isArray(base[key])
    ) {
      deepMerge(
        base[key] as Record<string, unknown>,
        value as Record<string, unknown>,
      )
    } else {
      base[key] = value
    }
  }
  return base
}

function loadJarvisConfig(): Record<string, unknown> {
  const defPath = path.join(repoRoot, 'resources/default-config.json')
  const data = JSON.parse(fs.readFileSync(defPath, 'utf-8')) as Record<
    string,
    unknown
  >
  const localPath = path.join(repoRoot, 'resources/config.local.json')
  if (fs.existsSync(localPath)) {
    deepMerge(
      data,
      JSON.parse(fs.readFileSync(localPath, 'utf-8')) as Record<string, unknown>,
    )
  }
  return data
}

const jarvisConfig = loadJarvisConfig()

export default defineConfig({
  plugins: [vue()],
  define: {
    __JARVIS_CONFIG__: JSON.stringify(jarvisConfig),
  },
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    host: host || false,
    hmr: host
      ? { protocol: 'ws', host, port: 1421 }
      : undefined,
    watch: {
      ignored: ['**/src-tauri/**'],
      // config.local.json 变更时重新加载
    },
  },
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
})
