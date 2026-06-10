import assert from 'node:assert/strict'
import { extractUserMessageParts } from '../src/utils/userMessageContent.js'

const plain = extractUserMessageParts('第一行\n第二行')
assert.deepEqual(plain, [
  { type: 'text', value: '第一行\n第二行' },
])

const markdownImage = extractUserMessageParts(
  '请看这张图\n\n![墨潮生花](/api/media/4e93a93c135f458faca9f2407801a110.png)\n\n这是补充说明',
)
assert.deepEqual(markdownImage, [
  { type: 'text', value: '请看这张图' },
  {
    type: 'image',
    alt: '墨潮生花',
    src: '/api/media/4e93a93c135f458faca9f2407801a110.png',
  },
  { type: 'text', value: '这是补充说明' },
])

const remoteImage = extractUserMessageParts(
  '![远程图](https://example.com/image.png)',
)
assert.deepEqual(remoteImage, [
  {
    type: 'image',
    alt: '远程图',
    src: 'https://example.com/image.png',
  },
])

const unsafeImage = extractUserMessageParts('![坏图](javascript:alert(1))')
assert.deepEqual(unsafeImage, [
  { type: 'text', value: '![坏图](javascript:alert(1))' },
])
