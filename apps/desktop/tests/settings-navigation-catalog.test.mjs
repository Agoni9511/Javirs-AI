import assert from 'node:assert/strict'
import { getSettingsSections } from '../src/features/settings/catalog.js'

const sections = getSettingsSections({
  hasLlm: true,
  hasVoice: true,
  hasVision: true,
  hasMcp: true,
})

assert.deepEqual(
  sections.map((section) => section.id),
  [
    'overview',
    'llm',
    'voice',
    'vision',
    'tools',
    'perception',
    'memory',
    'config',
  ],
)

assert.equal(sections[0].title, '概览')
assert.equal(sections[4].description, 'MCP 工具、服务连接与可用集成')
assert.equal(sections[5].title, '感知输入')

const minimalSections = getSettingsSections({
  hasLlm: false,
  hasVoice: false,
  hasVision: false,
  hasMcp: false,
})

assert.deepEqual(
  minimalSections.map((section) => section.id),
  ['overview', 'perception', 'memory', 'config'],
)
