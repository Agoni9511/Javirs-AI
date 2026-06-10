import {
  completeDesktopPerceptionRequest,
  createPerceptionEvent,
  createPerceptionVisualEvent,
  fetchNextDesktopPerceptionRequest,
  fetchPerceptionEvents,
  fetchPerceptionRuntime,
  fetchPerceptionStatus,
  updatePerceptionRuntime,
  uploadChatImage,
} from '@/api/client'
import { usePerceptionStore } from '@/features/perception/store/usePerceptionStore'
import type { DesktopPerceptionRequest, PerceptionRuntimeState } from '@/types/perception'

let bridgeTimer: ReturnType<typeof setInterval> | null = null
let bridgeBusy = false

export function usePerceptionController() {
  const perceptionStore = usePerceptionStore()

  async function captureFrame(
    getStream: () => Promise<MediaStream>,
    fileName: string,
  ): Promise<File> {
    const stream = await getStream()
    try {
      const track = stream.getVideoTracks()[0]
      if (!track) {
        throw new Error('没有可用的视频轨道')
      }

      const video = document.createElement('video')
      video.srcObject = stream
      video.muted = true
      video.playsInline = true
      await video.play()

      const width = video.videoWidth || 1280
      const height = video.videoHeight || 720
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const ctx = canvas.getContext('2d')
      if (!ctx) throw new Error('无法创建截图画布')
      ctx.drawImage(video, 0, 0, width, height)

      const blob = await new Promise<Blob>((resolve, reject) => {
        canvas.toBlob((result) => {
          if (result) resolve(result)
          else reject(new Error('截图导出失败'))
        }, 'image/png')
      })
      return new File([blob], fileName, { type: 'image/png' })
    } finally {
      stream.getTracks().forEach((track) => track.stop())
    }
  }

  async function refresh() {
    perceptionStore.setLoading(true)
    perceptionStore.setError('')
    try {
      const [status, eventsResult] = await Promise.all([
        fetchPerceptionStatus(),
        fetchPerceptionEvents(),
      ])
      perceptionStore.setStatus(status)
      perceptionStore.setEvents(eventsResult.events)
    } catch (error) {
      perceptionStore.setError(error instanceof Error ? error.message : '加载感知信息失败')
    } finally {
      perceptionStore.setLoading(false)
    }
  }

  async function ensureRuntimeLoaded() {
    if (perceptionStore.runtime) return perceptionStore.runtime
    const runtime = await fetchPerceptionRuntime()
    perceptionStore.setRuntime(runtime)
    return runtime
  }

  async function addSampleEvent(mode: 'vision' | 'audio') {
    perceptionStore.setSubmitting(true)
    perceptionStore.setError('')
    try {
      const event =
        mode === 'vision'
          ? await createPerceptionEvent({
              source: 'screen',
              kind: 'ui',
              summary: '检测到安装向导窗口，界面底部有“下一步”按钮',
              text: '当前窗口标题为 Setup Wizard，含许可协议复选框和下一步按钮',
              metadata: { windowTitle: 'Setup Wizard', confidence: 0.92 },
            })
          : await createPerceptionEvent({
              source: 'system_audio',
              kind: 'speech',
              summary: '系统扬声器中提到会议将在十分钟后开始',
              text: '会议十分钟后开始，请相关同学提前准备',
              metadata: { speaker: 'system', confidence: 0.88 },
            })
      perceptionStore.prependEvent(event)
      const status = await fetchPerceptionStatus()
      perceptionStore.setStatus(status)
    } catch (error) {
      perceptionStore.setError(error instanceof Error ? error.message : '写入样例事件失败')
    } finally {
      perceptionStore.setSubmitting(false)
    }
  }

  async function captureScreen() {
    if (!navigator.mediaDevices?.getDisplayMedia) {
      throw new Error('当前环境不支持屏幕捕获')
    }
    perceptionStore.setSubmitting(true)
    perceptionStore.setError('')
    try {
      const file = await captureFrame(
        () => navigator.mediaDevices.getDisplayMedia({ video: true, audio: false }),
        'screen-capture.png',
      )
      const url = await uploadChatImage(file)
      const event = await createPerceptionVisualEvent({
        source: 'screen',
        rawRef: url,
        focus: '请提炼当前屏幕界面的关键区域、按钮、文字和下一步可执行动作',
      })
      perceptionStore.prependEvent(event)
      const status = await fetchPerceptionStatus()
      perceptionStore.setStatus(status)
    } catch (error) {
      perceptionStore.setError(error instanceof Error ? error.message : '屏幕抓取失败')
    } finally {
      perceptionStore.setSubmitting(false)
    }
  }

  async function captureCamera() {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('当前环境不支持摄像头捕获')
    }
    perceptionStore.setSubmitting(true)
    perceptionStore.setError('')
    try {
      const file = await captureFrame(
        () => navigator.mediaDevices.getUserMedia({ video: true, audio: false }),
        'camera-capture.png',
      )
      const url = await uploadChatImage(file)
      const event = await createPerceptionVisualEvent({
        source: 'camera',
        rawRef: url,
        focus: '请描述镜头中的主要对象、动作、界面或环境变化',
      })
      perceptionStore.prependEvent(event)
      const status = await fetchPerceptionStatus()
      perceptionStore.setStatus(status)
    } catch (error) {
      perceptionStore.setError(error instanceof Error ? error.message : '摄像头抓取失败')
    } finally {
      perceptionStore.setSubmitting(false)
    }
  }

  async function captureCameraMedia() {
    const file = await captureFrame(
      () => navigator.mediaDevices.getUserMedia({ video: true, audio: false }),
      'camera-capture.png',
    )
    return await uploadChatImage(file)
  }

  async function setRuntime(
    payload: Partial<PerceptionRuntimeState> & {
      channels?: Partial<PerceptionRuntimeState['channels']>
    },
  ) {
    perceptionStore.setSubmitting(true)
    perceptionStore.setError('')
    try {
      const runtime = await updatePerceptionRuntime(payload)
      perceptionStore.setRuntime(runtime)
      const status = await fetchPerceptionStatus()
      perceptionStore.setStatus(status)
      return runtime
    } catch (error) {
      perceptionStore.setError(error instanceof Error ? error.message : '更新感知运行时失败')
      throw error
    } finally {
      perceptionStore.setSubmitting(false)
    }
  }

  async function prepareContextForChat() {
    const runtime = await ensureRuntimeLoaded()
    if (runtime.mode !== 'realtime' || !runtime.autoInject) {
      return
    }

    if (runtime.channels.screen) {
      await captureScreen()
    }
    if (runtime.channels.camera) {
      await captureCamera()
    }
  }

  async function handleDesktopRequest(request: DesktopPerceptionRequest) {
    try {
      if (
        request.action === 'capture_camera_frame' ||
        request.action === 'describe_camera_scene'
      ) {
        const url = await captureCameraMedia()
        await completeDesktopPerceptionRequest(request.id, { rawRef: url })
        return
      }
      await completeDesktopPerceptionRequest(request.id, { error: '未知桌面感知请求' })
    } catch (error) {
      const message = error instanceof Error ? error.message : '执行桌面感知请求失败'
      await completeDesktopPerceptionRequest(request.id, { error: message }).catch(() => {})
    }
  }

  async function pollDesktopBridge() {
    if (bridgeBusy) return
    bridgeBusy = true
    try {
      const { request } = await fetchNextDesktopPerceptionRequest()
      if (request) {
        await handleDesktopRequest(request)
      }
    } finally {
      bridgeBusy = false
    }
  }

  function startDesktopBridge() {
    if (bridgeTimer) return
    void pollDesktopBridge()
    bridgeTimer = setInterval(() => {
      void pollDesktopBridge()
    }, 1500)
  }

  function stopDesktopBridge() {
    if (bridgeTimer) {
      clearInterval(bridgeTimer)
      bridgeTimer = null
    }
  }

  return {
    refresh,
    addSampleEvent,
    captureScreen,
    captureCamera,
    setRuntime,
    ensureRuntimeLoaded,
    prepareContextForChat,
    startDesktopBridge,
    stopDesktopBridge,
  }
}
