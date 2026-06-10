import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const root = process.cwd()

const client = readFileSync(join(root, 'src/api/client.ts'), 'utf8')
const player = readFileSync(join(root, 'src/composables/useVoicePlayer.ts'), 'utf8')
const settings = readFileSync(join(root, 'src/views/SettingsView.vue'), 'utf8')

assert.match(client, /fetchVoiceConfig\(options\?: \{ checkReachable\?: boolean \}\)/)
assert.match(client, /checkReachable=true/)
assert.match(player, /fetchVoiceConfig\(\)/)
assert.doesNotMatch(player, /fetchVoiceConfig\(\{ checkReachable: true \}\)/)
assert.match(settings, /fetchVoiceConfig\(\{ checkReachable: true \}\)/)
