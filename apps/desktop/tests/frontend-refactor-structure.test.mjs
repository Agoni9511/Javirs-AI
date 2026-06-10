import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const root = process.cwd()

function read(relPath) {
  return readFileSync(join(root, relPath), 'utf8')
}

assert.ok(existsSync(join(root, 'src/features/chat/store/useChatStore.ts')))
assert.ok(existsSync(join(root, 'src/features/chat/controller/useChatController.ts')))
assert.ok(existsSync(join(root, 'src/features/tasks/store/useTaskStore.ts')))
assert.ok(existsSync(join(root, 'src/features/tasks/controller/useTaskController.ts')))
assert.ok(existsSync(join(root, 'src/features/perception/store/usePerceptionStore.ts')))
assert.ok(existsSync(join(root, 'src/features/perception/controller/usePerceptionController.ts')))
assert.ok(existsSync(join(root, 'src/components/settings/PerceptionPanel.vue')))

assert.equal(existsSync(join(root, 'src/stores/chat.ts')), false)
assert.equal(existsSync(join(root, 'src/stores/task.ts')), false)

assert.match(
  read('src/views/ChatView.vue'),
  /@\/features\/chat\/store\/useChatStore/,
)
assert.match(
  read('src/views/ChatView.vue'),
  /@\/features\/chat\/controller\/useChatController/,
)
assert.match(
  read('src/views/ChatView.vue'),
  /@\/features\/tasks\/store\/useTaskStore/,
)
assert.match(
  read('src/views/TaskView.vue'),
  /@\/features\/tasks\/store\/useTaskStore/,
)
assert.match(
  read('src/components/shell/TitleBar.vue'),
  /@\/features\/tasks\/store\/useTaskStore/,
)
assert.match(
  read('src/views/SettingsView.vue'),
  /@\/components\/settings\/PerceptionPanel\.vue/,
)
