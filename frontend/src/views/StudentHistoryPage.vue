<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { vLoading } from "element-plus";
import "element-plus/es/components/loading/style/css";
import {
  api,
  errorMessage,
  type EventHistoryResponse,
  type EventRecord,
  type EventSummary,
} from "../api";
import { RECORD_TYPE_META } from "../eventMeta";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const route = useRoute();
const router = useRouter();

const history = ref<EventHistoryResponse | null>(null);
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
const mode = ref<"events" | "timeline">("events");
let generation = 0;

const studentTalkCount = computed(
  () => history.value?.stats.type_counts.STUDENT_TALK || 0,
);
const parentCommCount = computed(
  () => history.value?.stats.type_counts.PARENT_COMMUNICATION || 0,
);
const followUpCount = computed(
  () => history.value?.stats.type_counts.FOLLOW_UP || 0,
);

async function loadHistory() {
  const requestGeneration = ++generation;
  const classId = workspace.selectedId;
  const studentId = route.params.studentId;
  if (!classId || !workspace.currentClass || typeof studentId !== "string") {
    history.value = null;
    loading.value = false;
    return;
  }
  loading.value = true;
  loadError.value = "";
  try {
    const { data } = await api.get<EventHistoryResponse>(
      `classes/${classId}/students/${studentId}/events/`,
    );
    if (requestGeneration === generation) history.value = data;
  } catch (error) {
    if (requestGeneration === generation) {
      history.value = null;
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
    await loadHistory();
  } catch (error) {
    if (!initialized.value) {
      loadError.value = errorMessage(error);
      loading.value = false;
    }
  }
}

watch(
  () => workspace.selectedId,
  () => {
    if (!initialized.value) return;
    if (history.value && history.value.student.id === route.params.studentId) {
      void router.replace("/students");
    }
  },
);

onMounted(initialize);

function occurrenceText(event: EventSummary) {
  return event.date_unknown || !event.occurrence_date
    ? "日期待核实"
    : `${event.occurrence_date} ${event.occurrence_period_display}`;
}

function recordDateText(record: EventRecord) {
  return `${
    record.date_unknown || !record.actual_date
      ? "日期待核实"
      : record.actual_date
  } · ${record.period_display}`;
}

function recordSummary(record: EventRecord) {
  const meta = RECORD_TYPE_META[record.record_type];
  const parts = [record.content];
  if (meta.feedbackLabel && record.feedback) parts.push(`${meta.feedbackLabel}：${record.feedback}`);
  if (meta.resultLabel && record.result) parts.push(`${meta.resultLabel}：${record.result}`);
  if (meta.nextStepLabel && record.next_step) parts.push(`${meta.nextStepLabel}：${record.next_step}`);
  return parts.join("\n");
}
</script>

<template>
  <section v-loading="loading">
    <div class="detail-top">
      <el-button link @click="router.back()">← 返回</el-button>
      <h1>学生历史事件</h1>
    </div>
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadHistory">重新加载</el-button>
    </el-alert>

    <template v-if="history">
      <el-card shadow="never" class="student-card">
        <div class="student-head">
          <div>
            <h2>{{ history.student.name }}</h2>
            <span class="muted">学号 {{ history.student.student_number }}</span>
          </div>
          <el-radio-group v-model="mode">
            <el-radio-button value="events">按事件</el-radio-button>
            <el-radio-button value="timeline">按时间</el-radio-button>
          </el-radio-group>
        </div>
        <div class="stat-row">
          <div class="stat-box">
            <strong>{{ history.stats.event_count }}</strong><span>事件</span>
          </div>
          <div class="stat-box">
            <strong>{{ studentTalkCount }}</strong><span>学生谈话记录</span>
          </div>
          <div class="stat-box">
            <strong>{{ parentCommCount }}</strong><span>家长沟通记录</span>
          </div>
          <div class="stat-box">
            <strong>{{ followUpCount }}</strong><span>回访记录</span>
          </div>
          <div class="stat-box">
            <strong>{{ history.stats.record_count }}</strong><span>相关记录</span>
          </div>
        </div>
      </el-card>

      <el-card v-if="mode === 'events'" shadow="never">
        <template #header><span>该生涉及的事件</span></template>
        <el-empty
          v-if="!history.events.length"
          :image-size="70"
          description="该学生暂无事件记录"
        />
        <div v-else class="history-events">
          <article
            v-for="event in history.events"
            :key="event.id"
            class="history-event"
          >
            <div class="history-event-head">
              <div>
                <code>{{ event.event_number }}</code>
                <strong class="history-title">{{ event.title }}</strong>
                <el-tag size="small" :type="event.status === 'OPEN' ? 'warning' : 'success'">
                  {{ event.status_display }}
                </el-tag>
              </div>
              <el-button link type="primary" @click="router.push(`/events/${event.id}`)"
                >查看事件详情</el-button
              >
            </div>
            <p class="muted">
              {{ event.event_type_display }} · {{ occurrenceText(event) }} ·
              {{ event.students.map((item) => item.name).join("、") }}
            </p>
            <p>
              <strong>最近进展：</strong>
              <template v-if="event.latest_record">
                {{ event.latest_record.record_type_display }} ·
                {{ event.latest_record.period_display }}：
                {{ event.latest_record.content }}
              </template>
              <template v-else>尚未处理</template>
            </p>
          </article>
        </div>
      </el-card>

      <el-card v-else shadow="never">
        <template #header><span>跨事件处理时间线</span></template>
        <el-empty
          v-if="!history.timeline.length"
          :image-size="70"
          description="暂无与该生相关的处理记录"
        />
        <div v-else class="timeline-history">
          <article
            v-for="record in history.timeline"
            :key="record.id"
            class="history-record"
          >
            <div class="history-record-head">
              <div class="history-record-meta">
                <span>{{ recordDateText(record) }}</span>
                <el-tag size="small" effect="plain">{{ record.record_type_display }}</el-tag>
                <el-tag
                  v-if="record.applies_scope === 'shared'"
                  size="small"
                  type="info"
                  >全事件共用</el-tag
                >
              </div>
              <el-button link type="primary" @click="router.push(`/events/${record.event_id}`)"
                >{{ record.event_number }} · 查看事件</el-button
              >
            </div>
            <p class="history-event-title">{{ record.event_title }}</p>
            <p class="pre-wrap">{{ recordSummary(record) }}</p>
          </article>
        </div>
      </el-card>
    </template>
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
.student-card {
  margin-bottom: 18px;
}
.student-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}
.student-head h2 {
  font-size: 18px;
  margin-bottom: 4px;
}
.stat-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.stat-box {
  min-width: 110px;
  padding: 10px 14px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.stat-box strong {
  font-size: 20px;
  color: var(--el-color-primary);
}
.stat-box span {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.history-events,
.timeline-history {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.history-event,
.history-record {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px 14px;
}
.history-event-head,
.history-record-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.history-record-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.history-title {
  margin: 0 8px;
  font-size: 15px;
}
.history-event-title {
  margin: 6px 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.history-event p {
  margin-top: 6px;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.pre-wrap {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
