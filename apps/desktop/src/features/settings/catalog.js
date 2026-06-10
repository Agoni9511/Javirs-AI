export function getSettingsSections(flags = {}) {
  const sections = [
    {
      id: 'overview',
      title: '概览',
      description: '服务状态、连接摘要与核心开关',
    },
  ]

  if (flags.hasLlm) {
    sections.push({
      id: 'llm',
      title: '模型与对话',
      description: '大模型配置、思考模式与自动朗读',
    })
  }

  if (flags.hasVoice) {
    sections.push({
      id: 'voice',
      title: '语音',
      description: '语音服务、连通性与音色模式',
    })
  }

  if (flags.hasVision) {
    sections.push({
      id: 'vision',
      title: '视觉',
      description: '看图、生图与视觉 provider 状态',
    })
  }

  if (flags.hasMcp) {
    sections.push({
      id: 'tools',
      title: '工具与集成',
      description: 'MCP 工具、服务连接与可用集成',
    })
  }

  sections.push(
    {
      id: 'perception',
      title: '感知输入',
      description: '视觉、听觉与最近环境事件缓冲',
    },
    {
      id: 'trace',
      title: '性能追踪',
      description: '最近一次 chat / task 请求的 waterfall 耗时',
    },
    {
      id: 'memory',
      title: '记忆与剧集',
      description: '长期记忆条目与剧集管理',
    },
    {
      id: 'config',
      title: '配置说明',
      description: '配置文件位置、修改方式与重启提示',
    },
  )

  return sections
}
