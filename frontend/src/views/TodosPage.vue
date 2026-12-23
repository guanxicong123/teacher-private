<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, vLoading } from "element-plus";
import "element-plus/es/components/loading/style/css";
import EventProcessDialog from "../components/EventProcessDialog.vue";
import {
  api,
  errorMessage,
  type EventDetail,
  type EventTodo,
  type TodoOverviewResponse,
} from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const router = useRouter();

const todos = ref<EventTodo[]>([]);
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
const scope = ref("all");
const completionDialog = ref(false);
const completionClosing = ref(false);
const processEvent = ref<EventDetail | null>(null);
let generation = 0;

const scopeOptions = [
  { value: "all", label: "全部未完成" },
  { value: "overdue", label: "已逾期" },
  { value: "today", label: "今天到期" },
  { value: "undated", label: "无期限" },
  { value: "upcoming", label: "未来" },
];

const canWrite = computed(
  () => Boolean(workspace.currentClass) && !workspace.currentClass?.archived,
);

function todoDueText(todo: EventTodo, today: string) {
  if (!todo.due_date) return "无期限";
  if (todo.due_date < today) return `已逾期 · ${todo.due_date}`;
  if (todo.due_date === today) return `今天到期 · ${todo.due_date}`;
  return `截止 ${todo.due_date}`;
}

async function loadTodos() {
  const requestGeneration = ++generation;
  const classId = workspace.selectedId;
  if (!classId || !workspace.currentClass) {
    todos.value = [];
    loading.value = false;
    loadError.value = "";
    return;
  }
  loading.value = true;
  loadError.value = "";
  try {
    const { data } = await api.get<TodoOverviewResponse>(
      `classes/${classId}/todos/`,
      { params: { scope: scope.value } },
    );
    if (requestGeneration === generation) todos.value = data.results;
  } catch (error) {
    if (requestGeneration === generation) {
      todos.value = [];
      loadError.value = errorMessage(error);
    }
  } finally {
    if (requestGeneration === generation) loading.value = false;
  }
}

async function initialize() {
  loading.value = true;
  loadError.value = "";
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadTodos();
  } catch (error) {
    if (!initialized.value) {
      loadError.value = errorMessage(error);
      loading.value = false;
    }
  }
}

watch(scope, () => {
  if (initialized.value) void loadTodos();
});

watch(
  () => workspace.selectedId,
  () => {
    if (!initialized.value) return;
    scope.value = "all";
    void loadTodos();
  },
);

onMounted(initialize);

async function completeTodo(todo: EventTodo) {
  if (!canWrite.value) return;
  try {
    const { data } = await api.patch(
      `classes/${workspace.selectedId}/events/${todo.event_id}/todos/${todo.id}/`,
      { is_done: true, version: todo.version },
    );
    if (data.all_todos_done) {
      const eventResponse = await api.get(
        `classes/${workspace.selectedId}/events/${todo.event_id}/`,
      );
      processEvent.value = eventResponse.data;
      completionDialog.value = true;
    } else {
      ElMessage.success("待办已完成");
    }
    await loadTodos();
  } catch (error) {
    ElMessage.error(errorMessage(error));
  }
}

function viewEventFromProcess() {
  if (!processEvent.value) return;
  completionDialog.value = false;
  void router.push(`/events/${processEvent.value.id}`);
}

async function closeFromProcess(outcome: string) {
  if (!processEvent.value) return;
  completionClosing.value = true;
  try {
    await api.post(
      `classes/${processEvent.value.classroom}/events/${processEvent.value.id}/close/`,
      { version: processEvent.value.version, outcome },
    );
    completionDialog.value = false;
    ElMessage.success("事件已结案");
    await loadTodos();
  } catch (error) {
    ElMessage.error(errorMessage(error));
  } finally {
    completionClosing.value = false;
  }
}
</script>

<template>
  <section>
    <div class="page-heading">
      <div>
        <h1>待办事项</h1>
        <p class="page-description">
          {{
            workspace.currentClass
              ? `${workspace.currentClass.name} · 事件后续需要处理的具体动作`
              : "请先选择或创建班级，再查看待办。"
          }}
        </p>
      </div>
    </div>
    <el-alert
      v-if="workspace.currentClass?.archived"
      title="当前班级已归档，待办只读。恢复班级后才能完成或修改待办。"
      type="info"
      :closable="false"
      show-icon
      class="todo-notice"
    />
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadTodos">重新加载</el-button>
    </el-alert>

    <el-card shadow="never">
      <template #header>
        <div class="todo-toolbar">
          <el-radio-group v-model="scope" size="small">
            <el-radio-button
              v-for="item in scopeOptions"
              :key="item.value"
              :value="item.value"
              >{{ item.label }}</el-radio-button
            >
          </el-radio-group>
          <span class="muted">当前 {{ todos.length }} 项</span>
        </div>
      </template>
      <div v-loading="loading" class="todo-body">
        <el-empty
          v-if="!loading && !loadError && !todos.length"
          :description="
            !workspace.currentClass
              ? '请先到班级管理选择或创建班级'
              : '当前筛选下没有待办'
          "
        />
        <el-table v-else :data="todos" row-key="id" aria-label="待办列表">
          <el-table-column label="事件" min-width="230">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click="router.push(`/events/${row.event_id}`)"
                >{{ row.event_number }}</el-button
              >
              <div>{{ row.event_title }}</div>
            </template>
          </el-table-column>
          <el-table-column label="待办内容" min-width="240">
            <template #default="{ row }">
              <strong>{{ row.title }}</strong>
              <div v-if="row.note" class="muted">{{ row.note }}</div>
            </template>
          </el-table-column>
          <el-table-column label="关联学生" min-width="110">
            <template #default="{ row }">
              {{ row.student_detail?.name || "—" }}
            </template>
          </el-table-column>
          <el-table-column label="日期" min-width="160">
            <template #default="{ row }">
              {{ todoDueText(row, new Date().toLocaleDateString("sv-SE")) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" align="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                :disabled="!canWrite"
                @click="completeTodo(row)"
                >完成</el-button
              >
              <el-button
                link
                type="primary"
                @click="router.push(`/events/${row.event_id}`)"
                >事件详情</el-button
              >
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <EventProcessDialog
      v-model="completionDialog"
      :event="processEvent"
      :closing="completionClosing"
      @close-event="closeFromProcess"
      @view-detail="viewEventFromProcess"
    />
  </section>
</template>

<style scoped>
.page-description {
  margin-top: 6px;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}
.todo-notice {
  margin-bottom: 16px;
}
.todo-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
}
.todo-body {
  min-height: 160px;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
</style>
