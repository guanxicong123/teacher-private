<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox, vLoading } from "element-plus";
import "element-plus/es/components/loading/style/css";
import EventAttachmentsPanel from "../components/EventAttachmentsPanel.vue";
import EventProcessDialog from "../components/EventProcessDialog.vue";
import {
  api,
  errorMessage,
  type EventDetail,
  type EventNotification,
  type EventPeriod,
  type EventRecord,
  type EventStudent,
  type EventTodo,
  type EventType,
  type NotificationRelation,
  type NotificationState,
  type RecordType,
} from "../api";
import {
  EVENT_TYPE_OPTIONS,
  NOTIFICATION_STATE_OPTIONS,
  PERIOD_OPTIONS,
  RECORD_TYPE_META,
  RECORD_TYPE_OPTIONS,
  RELATION_OPTIONS,
  notificationStateType,
} from "../eventMeta";
import { downloadEventPackage } from "../eventExport";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const route = useRoute();
const router = useRouter();

const event = ref<EventDetail | null>(null);
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
let loadGeneration = 0;

const canWrite = computed(
  () =>
    workspace.isAdmin &&
    Boolean(event.value) &&
    !workspace.currentClass?.archived,
);
const isClosed = computed(() => event.value?.status === "CLOSED");
const attachmentsPanel = ref<InstanceType<typeof EventAttachmentsPanel> | null>(null);
const exportingEvent = ref(false);

async function exportWholeEvent() {
  if (!event.value || exportingEvent.value) return;
  exportingEvent.value = true;
  try {
    await downloadEventPackage(event.value.classroom, event.value.id);
  } finally {
    exportingEvent.value = false;
  }
}

async function loadEvent() {
  const classId = workspace.selectedId;
  const eventId = route.params.eventId;
  if (!classId || !workspace.currentClass || typeof eventId !== "string") {
    event.value = null;
    loading.value = false;
    return;
  }
  const requestGeneration = ++loadGeneration;
  loading.value = true;
  loadError.value = "";
  try {
    const { data } = await api.get(`classes/${classId}/events/${eventId}/`);
    if (requestGeneration === loadGeneration) event.value = data;
  } catch (error) {
    if (requestGeneration === loadGeneration) {
      event.value = null;
      loadError.value = errorMessage(error);
    }
  } finally {
    if (requestGeneration === loadGeneration) loading.value = false;
  }
}

async function initialize() {
  loading.value = true;
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadEvent();
  } catch (error) {
    if (!initialized.value) {
      loadError.value = errorMessage(error);
      loading.value = false;
    }
  }
}

watch(
  () => workspace.selectedId,
  (selected) => {
    if (!initialized.value) return;
    if (event.value && selected !== event.value.classroom) {
      void router.replace("/events");
    }
  },
);

onMounted(initialize);

function occurrenceText(row: EventDetail) {
  return row.date_unknown || !row.occurrence_date
    ? "日期待核实"
    : `${row.occurrence_date} ${row.occurrence_period_display}`;
}

function recordDateText(record: EventRecord) {
  return `${
    record.date_unknown || !record.actual_date
      ? "日期待核实"
      : record.actual_date
  } · ${record.period_display}`;
}

function studentNames(ids: string[]) {
  if (!event.value) return "";
  return ids
    .map((id) => event.value?.students.find((item) => item.id === id)?.name)
    .filter(Boolean)
    .join("、");
}

function recordRows(record: EventRecord) {
  const meta = RECORD_TYPE_META[record.record_type];
  const rows: { label: string; value: string }[] = [
    { label: meta.contentLabel, value: record.content },
  ];
  if (meta.location && record.location)
    rows.push({ label: "地点", value: record.location });
  if (meta.counterpartLabel && record.counterpart)
    rows.push({ label: meta.counterpartLabel, value: record.counterpart });
  if (meta.channelLabel && record.channel)
    rows.push({ label: meta.channelLabel, value: record.channel });
  if (meta.participants && record.participants_text)
    rows.push({ label: "参与人员", value: record.participants_text });
  if (meta.measures && record.measures)
    rows.push({ label: "措施", value: record.measures });
  if (meta.feedbackLabel && record.feedback)
    rows.push({ label: meta.feedbackLabel, value: record.feedback });
  if (meta.resultLabel && record.result)
    rows.push({ label: meta.resultLabel, value: record.result });
  if (meta.linkedCounseling && record.linked_counseling)
    rows.push({ label: "关联辅导记录", value: record.linked_counseling });
  if (meta.continueFollowUp && record.continue_follow_up !== null)
    rows.push({
      label: "是否继续安排回访",
      value: record.continue_follow_up ? "是" : "否",
    });
  if (meta.nextStepLabel && record.next_step)
    rows.push({ label: meta.nextStepLabel, value: record.next_step });
  return rows;
}

function todoDueText(todo: EventTodo) {
  if (!todo.due_date) return "无期限";
  const today = new Date().toLocaleDateString("sv-SE");
  if (!todo.is_done && todo.due_date < today) return `已逾期 · ${todo.due_date}`;
  if (!todo.is_done && todo.due_date === today) return `今天到期 · ${todo.due_date}`;
  return `截止 ${todo.due_date}`;
}

function notificationOption(notification: EventNotification) {
  return `${notification.student_detail.name} · ${notification.relation_display} · ${notification.state_display}`;
}

/* Event edit */
const editDialog = ref(false);
const editSaving = ref(false);
const editError = ref("");
const editForm = reactive({
  title: "",
  occurrence_date: "",
  date_unknown: false,
  occurrence_period: "UNKNOWN" as EventPeriod,
  event_type: "OTHER" as EventType,
  description: "",
  location: "",
  source: "",
  needs_follow_up: true,
  student_ids: [] as string[],
});

function openEdit() {
  if (!event.value || !canWrite.value) return;
  editForm.title = event.value.title;
  editForm.occurrence_date = event.value.occurrence_date || "";
  editForm.date_unknown = event.value.date_unknown;
  editForm.occurrence_period = event.value.occurrence_period;
  editForm.event_type = event.value.event_type;
  editForm.description = event.value.description;
  editForm.location = event.value.location;
  editForm.source = event.value.source;
  editForm.needs_follow_up = event.value.needs_follow_up;
  editForm.student_ids = event.value.students.map((item) => item.id);
  editError.value = "";
  editDialog.value = true;
}

async function saveEdit() {
  if (!event.value || !canWrite.value) return;
  editSaving.value = true;
  editError.value = "";
  try {
    const { data } = await api.patch(
      `classes/${event.value.classroom}/events/${event.value.id}/`,
      {
        ...editForm,
        occurrence_date: editForm.date_unknown
          ? null
          : editForm.occurrence_date || null,
        version: event.value.version,
      },
    );
    event.value = data;
    editDialog.value = false;
    ElMessage.success("事件已更新");
  } catch (error) {
    editError.value = errorMessage(error);
  } finally {
    editSaving.value = false;
  }
}

async function removeEvent() {
  if (!event.value || !canWrite.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除事件“${event.value.title}”？将同时移除 ${event.value.record_count} 条处理记录、${event.value.notification_count} 项通知和 ${event.value.todo_count} 项待办，且无法恢复。`,
      "删除事件",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${event.value.classroom}/events/${event.value.id}/`,
      { data: { version: event.value.version } },
    );
    ElMessage.success("事件已删除");
    void router.replace("/events");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Close / reopen */
const closeDialog = ref(false);
const closeOutcome = ref("");
const closeSaving = ref(false);
const completionDialog = ref(false);
const completionClosing = ref(false);

function openCloseDialog() {
  if (!event.value || !canWrite.value) return;
  closeOutcome.value = event.value.outcome || "";
  closeDialog.value = true;
}

async function finishClose(outcome: string) {
  if (!event.value || !canWrite.value) return false;
  const saving = completionDialog.value ? completionClosing : closeSaving;
  saving.value = true;
  try {
    const { data } = await api.post(
      `classes/${event.value.classroom}/events/${event.value.id}/close/`,
      { version: event.value.version, outcome },
    );
    event.value = data;
    closeDialog.value = false;
    completionDialog.value = false;
    ElMessage.success("事件已结案");
    return true;
  } catch (error) {
    ElMessage.error(errorMessage(error));
    return false;
  } finally {
    saving.value = false;
  }
}

async function reopenEvent() {
  if (!event.value || !canWrite.value) return;
  try {
    await ElMessageBox.confirm(
      "重新开启后事件回到跟进中，已填写的记录、通知和待办都会保留。",
      "重新开启事件",
      { confirmButtonText: "重新开启", cancelButtonText: "取消" },
    );
    const { data } = await api.post(
      `classes/${event.value.classroom}/events/${event.value.id}/reopen/`,
      { version: event.value.version },
    );
    event.value = data;
    ElMessage.success("事件已重新开启");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Record dialog */
const recordDialog = ref(false);
const recordSaving = ref(false);
const recordError = ref("");
const editingRecord = ref<EventRecord | null>(null);
const recordForm = reactive({
  record_type: "STUDENT_TALK" as RecordType,
  actual_date: "",
  date_unknown: false,
  period: "UNKNOWN" as EventPeriod,
  content: "",
  feedback: "",
  result: "",
  next_step: "",
  location: "",
  counterpart: "",
  channel: "",
  participants_text: "",
  measures: "",
  linked_counseling: "",
  continue_follow_up: null as boolean | null,
  notification: "",
  students: [] as string[],
});
const recordMeta = computed(
  () => RECORD_TYPE_META[recordForm.record_type] || RECORD_TYPE_META.STUDENT_TALK,
);

function clearRecordForm() {
  recordForm.record_type = "STUDENT_TALK";
  recordForm.actual_date = "";
  recordForm.date_unknown = false;
  recordForm.period = "UNKNOWN";
  recordForm.content = "";
  recordForm.feedback = "";
  recordForm.result = "";
  recordForm.next_step = "";
  recordForm.location = "";
  recordForm.counterpart = "";
  recordForm.channel = "";
  recordForm.participants_text = "";
  recordForm.measures = "";
  recordForm.linked_counseling = "";
  recordForm.continue_follow_up = null;
  recordForm.notification = "";
  recordForm.students = [];
  recordError.value = "";
}

function openRecord(record: EventRecord | null = null) {
  if (!canWrite.value) return;
  clearRecordForm();
  editingRecord.value = record;
  if (record) {
    recordForm.record_type = record.record_type;
    recordForm.actual_date = record.actual_date || "";
    recordForm.date_unknown = record.date_unknown;
    recordForm.period = record.period;
    recordForm.content = record.content;
    recordForm.feedback = record.feedback;
    recordForm.result = record.result;
    recordForm.next_step = record.next_step;
    recordForm.location = record.location;
    recordForm.counterpart = record.counterpart;
    recordForm.channel = record.channel;
    recordForm.participants_text = record.participants_text;
    recordForm.measures = record.measures;
    recordForm.linked_counseling = record.linked_counseling;
    recordForm.continue_follow_up = record.continue_follow_up;
    recordForm.notification = record.notification || "";
    recordForm.students = [...record.students];
  }
  recordDialog.value = true;
}

function syncRecordNotificationStudent() {
  const notification = event.value?.notifications.find(
    (item) => item.id === recordForm.notification,
  );
  if (notification) {
    recordForm.students = [notification.student];
  }
}

async function saveRecord() {
  if (!event.value || !canWrite.value) return;
  recordSaving.value = true;
  recordError.value = "";
  const meta = recordMeta.value;
  try {
    const payload: Record<string, unknown> = {
      record_type: recordForm.record_type,
      actual_date: recordForm.date_unknown ? null : recordForm.actual_date || null,
      date_unknown: recordForm.date_unknown,
      period: recordForm.period,
      content: recordForm.content,
      students: recordForm.students,
    };
    if (meta.location) payload.location = recordForm.location;
    if (meta.counterpartLabel) payload.counterpart = recordForm.counterpart;
    if (meta.channelLabel) payload.channel = recordForm.channel;
    if (meta.feedbackLabel) payload.feedback = recordForm.feedback;
    if (meta.resultLabel) payload.result = recordForm.result;
    if (meta.nextStepLabel) payload.next_step = recordForm.next_step;
    if (meta.participants) payload.participants_text = recordForm.participants_text;
    if (meta.measures) payload.measures = recordForm.measures;
    if (meta.linkedCounseling)
      payload.linked_counseling = recordForm.linked_counseling;
    if (meta.continueFollowUp)
      payload.continue_follow_up = recordForm.continue_follow_up;
    if (meta.notification) payload.notification = recordForm.notification || null;
    const base = `classes/${event.value.classroom}/events/${event.value.id}/records/`;
    if (editingRecord.value) {
      await api.patch(`${base}${editingRecord.value.id}/`, {
        ...payload,
        version: editingRecord.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    recordDialog.value = false;
    ElMessage.success(editingRecord.value ? "处理记录已更新" : "处理记录已追加");
    await loadEvent();
  } catch (error) {
    recordError.value = errorMessage(error);
  } finally {
    recordSaving.value = false;
  }
}

async function removeRecord(record: EventRecord) {
  if (!canWrite.value || !event.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除这条“${record.record_type_display}”记录？`,
      "删除处理记录",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${event.value.classroom}/events/${event.value.id}/records/${record.id}/`,
      { data: { version: record.version } },
    );
    ElMessage.success("处理记录已删除");
    await loadEvent();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Notification dialog */
const notificationDialog = ref(false);
const notificationSaving = ref(false);
const notificationError = ref("");
const editingNotification = ref<EventNotification | null>(null);
const notificationForm = reactive({
  student: "",
  relation: "FATHER" as NotificationRelation,
  state: "PENDING" as NotificationState,
  content: "",
  reason: "",
  scheduled_date: "",
});

function openNotification(notification: EventNotification | null = null) {
  if (!canWrite.value) return;
  editingNotification.value = notification;
  notificationForm.student = notification?.student || "";
  notificationForm.relation = notification?.relation || "FATHER";
  notificationForm.state = notification?.state || "PENDING";
  notificationForm.content = notification?.content || "";
  notificationForm.reason = notification?.reason || "";
  notificationForm.scheduled_date = notification?.scheduled_date || "";
  notificationError.value = "";
  notificationDialog.value = true;
}

async function saveNotification() {
  if (!event.value || !canWrite.value) return;
  notificationSaving.value = true;
  notificationError.value = "";
  try {
    const payload = {
      student: notificationForm.student,
      relation: notificationForm.relation,
      state: notificationForm.state,
      content: notificationForm.content,
      reason: notificationForm.reason,
      scheduled_date: notificationForm.scheduled_date || null,
    };
    const base = `classes/${event.value.classroom}/events/${event.value.id}/notifications/`;
    const { data } = editingNotification.value
      ? await api.patch(`${base}${editingNotification.value.id}/`, {
          ...payload,
          version: editingNotification.value.version,
        })
      : await api.post(base, payload);
    notificationDialog.value = false;
    ElMessage.success("通知对象已保存");
    await loadEvent();
    if (data.all_todos_done) completionDialog.value = true;
  } catch (error) {
    notificationError.value = errorMessage(error);
  } finally {
    notificationSaving.value = false;
  }
}

async function removeNotification(notification: EventNotification) {
  if (!canWrite.value || !event.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除 ${notification.student_detail.name} 的“${notification.relation_display}”通知对象？`,
      "删除通知对象",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${event.value.classroom}/events/${event.value.id}/notifications/${notification.id}/`,
      { data: { version: notification.version } },
    );
    ElMessage.success("通知对象已删除");
    await loadEvent();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Todo dialog */
const todoDialog = ref(false);
const todoSaving = ref(false);
const todoError = ref("");
const editingTodo = ref<EventTodo | null>(null);
const todoForm = reactive({
  title: "",
  note: "",
  due_date: "",
  student: "",
});

function openTodo(todo: EventTodo | null = null) {
  if (!canWrite.value) return;
  editingTodo.value = todo;
  todoForm.title = todo?.title || "";
  todoForm.note = todo?.note || "";
  todoForm.due_date = todo?.due_date || "";
  todoForm.student = todo?.student || "";
  todoError.value = "";
  todoDialog.value = true;
}

async function saveTodo() {
  if (!event.value || !canWrite.value) return;
  todoSaving.value = true;
  todoError.value = "";
  try {
    const payload = {
      title: todoForm.title,
      note: todoForm.note,
      due_date: todoForm.due_date || null,
      student: todoForm.student || null,
    };
    const base = `classes/${event.value.classroom}/events/${event.value.id}/todos/`;
    if (editingTodo.value) {
      await api.patch(`${base}${editingTodo.value.id}/`, {
        ...payload,
        version: editingTodo.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    todoDialog.value = false;
    ElMessage.success("待办已保存");
    await loadEvent();
  } catch (error) {
    todoError.value = errorMessage(error);
  } finally {
    todoSaving.value = false;
  }
}

async function completeTodo(todo: EventTodo) {
  if (!event.value || !canWrite.value) return;
  try {
    const { data } = await api.patch(
      `classes/${event.value.classroom}/events/${event.value.id}/todos/${todo.id}/`,
      { is_done: true, version: todo.version },
    );
    await loadEvent();
    if (data.all_todos_done) completionDialog.value = true;
    else ElMessage.success("待办已完成");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  }
}

async function removeTodo(todo: EventTodo) {
  if (!canWrite.value || !event.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除待办“${todo.title}”？`,
      "删除待办",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${event.value.classroom}/events/${event.value.id}/todos/${todo.id}/`,
      { data: { version: todo.version } },
    );
    ElMessage.success("待办已删除");
    await loadEvent();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}
</script>

<template>
  <section v-loading="loading">
    <div class="detail-top">
      <el-button link @click="router.back()">← 返回事件列表</el-button>
      <h1>事件详情</h1>
    </div>
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadEvent">重新加载</el-button>
    </el-alert>
    <el-alert
      v-if="workspace.currentClass?.archived && event"
      title="当前班级已归档，事件只读。恢复班级后才能新增或修改事件。"
      type="info"
      :closable="false"
      show-icon
      class="detail-notice"
    />

    <template v-if="event">
      <el-card shadow="never" class="summary-card">
        <template #header>
          <div class="summary-head">
            <div>
              <code class="event-number">{{ event.event_number }}</code>
              <h2>{{ event.title }}</h2>
            </div>
            <div class="summary-tags">
              <el-tag :type="event.status === 'OPEN' ? 'warning' : 'success'">
                {{ event.status_display }}
              </el-tag>
              <el-tag effect="plain">{{ event.event_type_display }}</el-tag>
            </div>
          </div>
        </template>
        <div class="detail-actions">
          <el-button
            v-if="canWrite"
            type="primary"
            @click="openRecord()"
            >追加记录</el-button
          >
          <el-button v-if="canWrite" @click="openEdit">编辑事件</el-button>
          <el-button v-if="canWrite" @click="attachmentsPanel?.chooseFiles()"
            >上传附件</el-button
          >
          <el-button :loading="exportingEvent" @click="exportWholeEvent"
            >导出整件事件</el-button
          >
          <el-button v-if="canWrite && !isClosed" @click="openCloseDialog"
            >确认结案</el-button
          >
          <el-button v-if="canWrite && isClosed" @click="reopenEvent"
            >重新开启</el-button
          >
          <el-button v-if="canWrite" type="danger" plain @click="removeEvent"
            >删除事件</el-button
          >
        </div>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="发生时间">
            {{ occurrenceText(event) }}
          </el-descriptions-item>
          <el-descriptions-item label="涉及学生">
            {{ event.students.map((item) => item.name).join("、") }}
          </el-descriptions-item>
          <el-descriptions-item label="记录 / 未完成待办 / 附件">
            {{ event.record_count }} 条 / {{ event.open_todo_count }} 项 /
            {{ event.attachments.length }} 份
          </el-descriptions-item>
          <el-descriptions-item label="地点">
            {{ event.location || "—" }}
          </el-descriptions-item>
          <el-descriptions-item label="信息来源">
            {{ event.source || "—" }}
          </el-descriptions-item>
          <el-descriptions-item label="通知对象">
            {{ event.notification_count }} 项
          </el-descriptions-item>
          <el-descriptions-item label="事件描述" :span="3">
            <div class="pre-wrap">{{ event.description }}</div>
          </el-descriptions-item>
          <el-descriptions-item
            v-if="event.outcome"
            label="处理结果"
            :span="3"
          >
            <div class="pre-wrap">{{ event.outcome }}</div>
          </el-descriptions-item>
        </el-descriptions>
      </el-card>

      <EventAttachmentsPanel
        ref="attachmentsPanel"
        :event="event"
        :can-write="canWrite"
        @changed="loadEvent"
      />

      <div class="detail-grid">
        <el-card shadow="never" class="timeline-card">
          <template #header>
            <div class="panel-head">
              <span>处理时间线</span>
              <el-button
                v-if="canWrite"
                size="small"
                @click="openRecord()"
                >追加记录</el-button
              >
            </div>
          </template>
          <el-empty
            v-if="!event.records.length"
            :image-size="70"
            description="尚未追加处理记录"
          >
            <el-button v-if="canWrite" type="primary" @click="openRecord()"
              >追加第一条记录</el-button
            >
          </el-empty>
          <div v-else class="timeline-list">
            <article
              v-for="record in event.records"
              :key="record.id"
              class="record-card"
            >
              <div class="record-head">
                <div class="record-heading">
                  <el-tag size="small" effect="plain">{{
                    record.record_type_display
                  }}</el-tag>
                  <span class="record-date">{{ recordDateText(record) }}</span>
                </div>
                <div v-if="canWrite" class="record-actions">
                  <el-button link type="primary" @click="openRecord(record)"
                    >编辑</el-button
                  >
                  <el-button link type="danger" @click="removeRecord(record)"
                    >删除</el-button
                  >
                </div>
              </div>
              <p
                v-if="record.students.length"
                class="record-students"
              >
                关联学生：{{ studentNames(record.students) }}
              </p>
              <div
                v-for="row in recordRows(record)"
                :key="row.label"
                class="record-row"
              >
                <span class="record-label">{{ row.label }}</span>
                <p class="pre-wrap">{{ row.value }}</p>
              </div>
            </article>
          </div>
        </el-card>

        <div class="side-column">
          <el-card shadow="never" class="side-card">
            <template #header>
              <div class="panel-head">
                <span>通知对象</span>
                <el-button
                  v-if="canWrite"
                  size="small"
                  @click="openNotification()"
                  >添加通知</el-button
                >
              </div>
            </template>
            <el-empty
              v-if="!event.notifications.length"
              :image-size="50"
              description="尚未创建通知对象"
            />
            <div v-else class="side-list">
              <div
                v-for="notification in event.notifications"
                :key="notification.id"
                class="side-item"
              >
                <div class="side-item-head">
                  <strong>
                    {{ notification.student_detail.name }} ·
                    {{ notification.relation_display }}
                  </strong>
                  <el-tag
                    size="small"
                    :type="notificationStateType(notification.state)"
                  >
                    {{ notification.state_display }}
                  </el-tag>
                </div>
                <p v-if="notification.content" class="pre-wrap">
                  {{ notification.content }}
                </p>
                <p v-if="notification.scheduled_date" class="muted">
                  安排日期：{{ notification.scheduled_date }}
                </p>
                <p v-if="notification.reason" class="muted">
                  暂不通知原因：{{ notification.reason }}
                </p>
                <div v-if="canWrite" class="side-item-actions">
                  <el-button link type="primary" @click="openNotification(notification)"
                    >编辑</el-button
                  >
                  <el-button
                    link
                    type="danger"
                    @click="removeNotification(notification)"
                    >删除</el-button
                  >
                </div>
              </div>
            </div>
          </el-card>

          <el-card shadow="never" class="side-card">
            <template #header>
              <div class="panel-head">
                <span>待办</span>
                <el-button v-if="canWrite" size="small" @click="openTodo()"
                  >新增待办</el-button
                >
              </div>
            </template>
            <el-empty
              v-if="!event.todos.length"
              :image-size="50"
              description="暂无待办"
            />
            <div v-else class="side-list">
              <div
                v-for="todo in event.todos"
                :key="todo.id"
                class="side-item todo-item"
                :class="{ done: todo.is_done }"
              >
                <div class="side-item-head">
                  <strong>{{ todo.title }}</strong>
                  <el-tag size="small" :type="todo.is_done ? 'success' : 'warning'">
                    {{ todo.is_done ? "已完成" : "待完成" }}
                  </el-tag>
                </div>
                <p class="muted">
                  {{ todoDueText(todo) }}
                  <template v-if="todo.student_detail">
                    · {{ todo.student_detail.name }}
                  </template>
                </p>
                <p v-if="todo.note" class="pre-wrap">{{ todo.note }}</p>
                <div v-if="canWrite" class="side-item-actions">
                  <el-button
                    v-if="!todo.is_done"
                    link
                    type="primary"
                    @click="completeTodo(todo)"
                    >完成</el-button
                  >
                  <el-button link type="primary" @click="openTodo(todo)"
                    >编辑</el-button
                  >
                  <el-button link type="danger" @click="removeTodo(todo)"
                    >删除</el-button
                  >
                </div>
              </div>
            </div>
          </el-card>
        </div>
      </div>
    </template>

    <!-- Event edit dialog -->
    <el-dialog
      v-model="editDialog"
      title="编辑事件"
      width="680px"
      :close-on-click-modal="!editSaving"
    >
      <el-form label-position="top" @submit.prevent="saveEdit">
        <el-form-item label="事件标题" for="edit-event-title">
          <el-input id="edit-event-title" v-model="editForm.title" required />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="发生日期" for="edit-occurrence-date">
            <div class="date-with-unknown">
              <el-date-picker
                id="edit-occurrence-date"
                v-model="editForm.occurrence_date"
                type="date"
                value-format="YYYY-MM-DD"
                :disabled="editForm.date_unknown"
              />
              <el-checkbox v-model="editForm.date_unknown"
                >日期待核实</el-checkbox
              >
            </div>
          </el-form-item>
          <el-form-item label="发生时段" for="edit-event-period">
            <el-select id="edit-event-period" v-model="editForm.occurrence_period">
              <el-option
                v-for="item in PERIOD_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
        </div>
        <div class="form-row">
          <el-form-item label="事件类型" for="edit-event-type">
            <el-select id="edit-event-type" v-model="editForm.event_type">
              <el-option
                v-for="item in EVENT_TYPE_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="是否需要跟进" for="edit-follow-up">
            <el-switch
              id="edit-follow-up"
              v-model="editForm.needs_follow_up"
              aria-label="是否需要跟进"
            />
          </el-form-item>
        </div>
        <el-form-item label="涉及学生" for="edit-event-students">
          <el-select
            id="edit-event-students"
            v-model="editForm.student_ids"
            multiple
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="item in event?.students || []"
              :key="item.id"
              :label="`${item.name}（${item.student_number}）`"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="事件描述" for="edit-event-description">
          <el-input
            id="edit-event-description"
            v-model="editForm.description"
            type="textarea"
            :rows="4"
            required
          />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="地点（可选）" for="edit-event-location">
            <el-input id="edit-event-location" v-model="editForm.location" />
          </el-form-item>
          <el-form-item label="信息来源（可选）" for="edit-event-source">
            <el-input id="edit-event-source" v-model="editForm.source" />
          </el-form-item>
        </div>
        <el-alert
          v-if="editError"
          :title="editError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="editSaving" @click="editDialog = false">取消</el-button>
          <el-button type="primary" native-type="submit" :loading="editSaving"
            >保存事件</el-button
          >
        </div>
      </el-form>
    </el-dialog>

    <!-- Record dialog -->
    <el-dialog
      v-model="recordDialog"
      :title="editingRecord ? '编辑处理记录' : '追加处理记录'"
      width="680px"
      :close-on-click-modal="!recordSaving"
    >
      <el-form label-position="top" @submit.prevent="saveRecord">
        <el-form-item label="处理记录类型" for="record-type">
          <el-select id="record-type" v-model="recordForm.record_type" style="width: 100%">
            <el-option
              v-for="item in RECORD_TYPE_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <div class="form-row">
          <el-form-item label="实际处理日期" for="record-date">
            <div class="date-with-unknown">
              <el-date-picker
                id="record-date"
                v-model="recordForm.actual_date"
                type="date"
                value-format="YYYY-MM-DD"
                :disabled="recordForm.date_unknown"
                placeholder="选择处理日期"
              />
              <el-checkbox v-model="recordForm.date_unknown"
                >日期待核实</el-checkbox
              >
            </div>
          </el-form-item>
          <el-form-item label="处理时段" for="record-period">
            <el-select id="record-period" v-model="recordForm.period">
              <el-option
                v-for="item in PERIOD_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item
          v-if="recordMeta.notification"
          label="关联通知对象（可选）"
          for="record-notification"
        >
          <el-select
            id="record-notification"
            v-model="recordForm.notification"
            clearable
            placeholder="选择本次沟通对应的通知对象"
            style="width: 100%"
            @change="syncRecordNotificationStudent"
          >
            <el-option
              v-for="item in event?.notifications || []"
              :key="item.id"
              :label="notificationOption(item)"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          :label="recordMeta.studentsLabel || '关联学生（可选）'"
          for="record-students"
        >
          <el-select
            id="record-students"
            v-model="recordForm.students"
            multiple
            filterable
            placeholder="可只关联部分涉事学生；不选表示全事件共用"
            style="width: 100%"
          >
            <el-option
              v-for="item in event?.students || []"
              :key="item.id"
              :label="`${item.name}（${item.student_number}）`"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="recordMeta.contentLabel" for="record-content">
          <el-input
            id="record-content"
            v-model="recordForm.content"
            type="textarea"
            :rows="4"
            required
          />
        </el-form-item>
        <div v-if="recordMeta.location || recordMeta.counterpartLabel" class="form-row">
          <el-form-item
            v-if="recordMeta.location"
            label="地点"
            for="record-location"
          >
            <el-input id="record-location" v-model="recordForm.location" />
          </el-form-item>
          <el-form-item
            v-if="recordMeta.counterpartLabel"
            :label="recordMeta.counterpartLabel"
            for="record-counterpart"
          >
            <el-input id="record-counterpart" v-model="recordForm.counterpart" />
          </el-form-item>
        </div>
        <el-form-item
          v-if="recordMeta.channelLabel"
          :label="recordMeta.channelLabel"
          for="record-channel"
        >
          <el-input id="record-channel" v-model="recordForm.channel" />
        </el-form-item>
        <div v-if="recordMeta.participants || recordMeta.measures" class="form-section">
          <el-form-item
            v-if="recordMeta.participants"
            label="参与人员"
            for="record-participants"
          >
            <el-input
              id="record-participants"
              v-model="recordForm.participants_text"
            />
          </el-form-item>
          <el-form-item
            v-if="recordMeta.measures"
            label="措施"
            for="record-measures"
          >
            <el-input
              id="record-measures"
              v-model="recordForm.measures"
              type="textarea"
              :rows="2"
            />
          </el-form-item>
        </div>
        <el-form-item
          v-if="recordMeta.feedbackLabel"
          :label="recordMeta.feedbackLabel"
          for="record-feedback"
        >
          <el-input
            id="record-feedback"
            v-model="recordForm.feedback"
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item
          v-if="recordMeta.resultLabel"
          :label="recordMeta.resultLabel"
          for="record-result"
        >
          <el-input
            id="record-result"
            v-model="recordForm.result"
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item
          v-if="recordMeta.linkedCounseling"
          label="关联已有辅导记录"
          for="record-counseling"
        >
          <el-input id="record-counseling" v-model="recordForm.linked_counseling" />
        </el-form-item>
        <el-form-item
          v-if="recordMeta.continueFollowUp"
          label="是否继续安排回访"
          for="record-continue"
        >
          <el-select
            id="record-continue"
            v-model="recordForm.continue_follow_up"
            clearable
            placeholder="未说明"
          >
            <el-option label="是" :value="true" />
            <el-option label="否" :value="false" />
          </el-select>
        </el-form-item>
        <el-form-item
          v-if="recordMeta.nextStepLabel"
          :label="recordMeta.nextStepLabel"
          for="record-next-step"
        >
          <el-input
            id="record-next-step"
            v-model="recordForm.next_step"
            type="textarea"
            :rows="2"
          />
        </el-form-item>
        <el-alert
          v-if="recordError"
          :title="recordError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="recordSaving" @click="recordDialog = false">取消</el-button>
          <el-button type="primary" native-type="submit" :loading="recordSaving"
            >保存记录</el-button
          >
        </div>
      </el-form>
    </el-dialog>

    <!-- Notification dialog -->
    <el-dialog
      v-model="notificationDialog"
      :title="editingNotification ? '编辑通知对象' : '添加通知对象'"
      width="560px"
      :close-on-click-modal="!notificationSaving"
    >
      <el-form label-position="top" @submit.prevent="saveNotification">
        <div class="form-row">
          <el-form-item label="关联学生" for="notification-student">
            <el-select
              id="notification-student"
              v-model="notificationForm.student"
              style="width: 100%"
            >
              <el-option
                v-for="item in event?.students || []"
                :key="item.id"
                :label="`${item.name}（${item.student_number}）`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="通知对象" for="notification-relation">
            <el-select
              id="notification-relation"
              v-model="notificationForm.relation"
              style="width: 100%"
            >
              <el-option
                v-for="item in RELATION_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
        </div>
        <div class="form-row">
          <el-form-item label="通知状态" for="notification-state">
            <el-select
              id="notification-state"
              v-model="notificationForm.state"
              style="width: 100%"
            >
              <el-option
                v-for="item in NOTIFICATION_STATE_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="安排日期（可选）" for="notification-date">
            <el-date-picker
              id="notification-date"
              v-model="notificationForm.scheduled_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="设置后生成关联待办"
              style="width: 100%"
            />
          </el-form-item>
        </div>
        <el-form-item label="沟通内容 / 回复" for="notification-content">
          <el-input
            id="notification-content"
            v-model="notificationForm.content"
            type="textarea"
            :rows="4"
            placeholder="家长回复直接写入这里；状态由老师手动判断"
          />
        </el-form-item>
        <el-form-item
          v-if="notificationForm.state === 'DEFERRED'"
          label="暂不通知原因（可选）"
          for="notification-reason"
        >
          <el-input
            id="notification-reason"
            v-model="notificationForm.reason"
            type="textarea"
            :rows="2"
          />
        </el-form-item>
        <el-alert
          v-if="notificationError"
          :title="notificationError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button
            :disabled="notificationSaving"
            @click="notificationDialog = false"
            >取消</el-button
          >
          <el-button
            type="primary"
            native-type="submit"
            :loading="notificationSaving"
            >保存通知</el-button
          >
        </div>
      </el-form>
    </el-dialog>

    <!-- Todo dialog -->
    <el-dialog
      v-model="todoDialog"
      :title="editingTodo ? '编辑待办' : '新增待办'"
      width="540px"
      :close-on-click-modal="!todoSaving"
    >
      <el-form label-position="top" @submit.prevent="saveTodo">
        <el-form-item label="待办内容" for="todo-title">
          <el-input id="todo-title" v-model="todoForm.title" maxlength="200" required />
        </el-form-item>
        <el-form-item label="备注（可选）" for="todo-note">
          <el-input id="todo-note" v-model="todoForm.note" type="textarea" :rows="3" />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="截止日期（可选，留空则一直显示）" for="todo-date">
            <el-date-picker
              id="todo-date"
              v-model="todoForm.due_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="不设置日期"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="关联学生（可选）" for="todo-student">
            <el-select
              id="todo-student"
              v-model="todoForm.student"
              clearable
              placeholder="不指定学生"
              style="width: 100%"
            >
              <el-option
                v-for="item in event?.students || []"
                :key="item.id"
                :label="`${item.name}（${item.student_number}）`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
        </div>
        <el-alert
          v-if="todoError"
          :title="todoError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="todoSaving" @click="todoDialog = false">取消</el-button>
          <el-button type="primary" native-type="submit" :loading="todoSaving"
            >保存待办</el-button
          >
        </div>
      </el-form>
    </el-dialog>

    <!-- Close confirmation -->
    <el-dialog v-model="closeDialog" title="确认结案" width="520px">
      <el-alert
        v-if="event && event.open_todo_count > 0"
        :title="`仍有 ${event.open_todo_count} 项未完成待办。结案不会自动把它们标为已完成；你可以先在事件详情继续处理，或由老师确认直接结案。`"
        type="warning"
        :closable="false"
        show-icon
        class="close-warning"
      />
      <el-form label-position="top">
        <el-form-item label="处理结果（可选）">
          <el-input
            v-model="closeOutcome"
            type="textarea"
            :rows="4"
            placeholder="填写最终处理结果或结案说明"
            aria-label="结案处理结果"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="closeSaving" @click="closeDialog = false">取消</el-button>
        <el-button
          type="primary"
          :loading="closeSaving"
          @click="finishClose(closeOutcome)"
          >确认结案</el-button
        >
      </template>
    </el-dialog>

    <EventProcessDialog
      v-model="completionDialog"
      :event="event"
      :closing="completionClosing"
      @close-event="finishClose"
      @view-detail="completionDialog = false"
    />
  </section>
</template>

<style scoped>
.detail-top {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}
.detail-top h1 {
  font-size: 20px;
}
.detail-notice {
  margin-bottom: 16px;
}
.summary-card {
  margin-bottom: 18px;
}
.summary-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}
.summary-head h2 {
  display: inline-block;
  margin-left: 12px;
  font-size: 18px;
  vertical-align: middle;
}
.event-number {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.summary-tags {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}
.detail-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(300px, 1fr);
  gap: 18px;
  align-items: start;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-weight: 600;
}
.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.record-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px 14px;
  background: var(--el-bg-color);
}
.record-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}
.record-heading {
  display: flex;
  align-items: center;
  gap: 10px;
}
.record-date {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
.record-actions,
.side-item-actions {
  display: flex;
  gap: 4px;
}
.record-students {
  margin-bottom: 6px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.record-row {
  margin: 6px 0;
}
.record-label {
  display: block;
  margin-bottom: 2px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.record-row p {
  font-size: 14px;
  line-height: 1.6;
}
.side-column {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.side-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.side-item {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 10px 12px;
}
.side-item.done {
  opacity: 0.65;
}
.side-item-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.side-item p {
  margin-top: 6px;
}
.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.form-row :deep(.el-select) {
  width: 100%;
}
.date-with-unknown {
  display: flex;
  align-items: center;
  gap: 10px;
}
.date-with-unknown :deep(.el-date-editor) {
  flex: 1;
}
.pre-wrap {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.close-warning {
  margin-bottom: 16px;
}
@media (max-width: 1100px) {
  .detail-grid {
    grid-template-columns: 1fr;
  }
}
</style>
