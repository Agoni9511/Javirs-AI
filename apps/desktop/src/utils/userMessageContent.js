/**
 * @typedef {{ type: 'text', value: string } | { type: 'image', alt: string, src: string }} UserMessagePart
 */

const IMAGE_MARKDOWN_RE = /!\[([^\]]*)\]\(([^)\s]+)\)/g

/**
 * @param {string} src
 * @returns {boolean}
 */
function isSafeImageSource(src) {
  return (
    src.startsWith('/api/media/') ||
    src.startsWith('http://') ||
    src.startsWith('https://')
  )
}

/**
 * @param {string} content
 * @returns {UserMessagePart[]}
 */
export function extractUserMessageParts(content) {
  const parts = []
  let lastIndex = 0

  for (const match of content.matchAll(IMAGE_MARKDOWN_RE)) {
    const index = match.index ?? 0
    const [raw, alt, src] = match
    if (!isSafeImageSource(src)) {
      continue
    }

    const before = content.slice(lastIndex, index).trim()
    if (before) {
      parts.push({ type: 'text', value: before })
    }

    parts.push({
      type: 'image',
      alt: alt || '图片',
      src,
    })
    lastIndex = index + raw.length
  }

  const tail = content.slice(lastIndex).trim()
  if (tail) {
    parts.push({ type: 'text', value: tail })
  }

  if (!parts.length) {
    return content.trim()
      ? [{ type: 'text', value: content }]
      : []
  }

  return parts
}
