<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { storeToRefs } from 'pinia'
import TitleBar from '@/components/shell/TitleBar.vue'
import ChatView from '@/views/ChatView.vue'
import TaskView from '@/views/TaskView.vue'
import SettingsView from '@/views/SettingsView.vue'
import { usePerceptionController } from '@/features/perception/controller/usePerceptionController'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const { view } = storeToRefs(app)
const perceptionController = usePerceptionController()

onMounted(() => {
  perceptionController.startDesktopBridge()
})

onUnmounted(() => {
  perceptionController.stopDesktopBridge()
})
</script>

<template>
  <div class="app-shell">
    <TitleBar />
    <main class="app-shell__main">
      <ChatView v-if="view === 'chat'" />
      <TaskView v-else-if="view === 'task'" />
      <SettingsView v-else />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.app-shell__main {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}
</style>
