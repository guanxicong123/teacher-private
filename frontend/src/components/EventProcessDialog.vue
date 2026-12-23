<script setup lang="ts">
import { ref, watch } from "vue";
import type { EventDetail } from "../api";

const props = defineProps<{
  modelValue: boolean;
  event: EventDetail | null;
  closing?: boolean;
}>();
const emit = defineEmits<{
  (event: "update:modelValue", value: boolean): void;
  (event: "close-event", outcome: string): void;
  (event: "view-detail"): void;
}>();

const outcome = ref("");

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) outcome.value = props.event?.outcome || "";
  },
);

function dateText(item: {
  actual_date: string | null;
  date_unknown: boolean;
  period_display: string;
}) {
  return `${item.date_unknown || !item.actual_date ? "日期待核实" : item.actual_date} · ${item.period_display}`;
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="待办已全部完成"
    width="720px"
    :close-on-click-modal="!closing"
    :show-close="!closing"
    :close-on-press-escape="!closing"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template v-if="event">
      <el-alert
        title="该事件的所有待办都已完成。请核对事件过程后，由老师决定是否结案。"
        type="success"
        :closable="false"
        show-icon
        class="process-notice"
      />
      <el-descriptions :column="2" border class="process-summary">
        <el-descriptions-item label="事件编号">
          {{ event.event_number }}
        </el-descriptions-item>
        <el-descriptions-item label="事件标题">
          {{ event.title }}
        </el-descriptions-item>
        <el-descriptions-item label="类型">
          {{ event.event_type_display }}
        </el-descriptions-item>
        <el-descriptions-item label="发生时间">
          {{
            event.date_unknown || !event.occurrence_date
              ? "日期待核实"
              : `${event.occurrence_date} ${event.occurrence_period_display}`
          }}
        </el-descriptions-item>
        <el-descriptions-item label="涉及学生" :span="2">
          {{ event.students.map((item) => item.name).join("、") }}
        </el-descriptions-item>
        <el-descriptions-item label="事件描述" :span="2">
          {{ event.description }}
        </el-descriptions-item>
      </el-descriptions>
      <h3 class="process-heading">处理过程</h3>
      <div v-if="event.records.length" class="process-list">
        <div v-for="record in event.records" :key="record.id" class="process-item">
          <div class="process-item-head">
            <strong>{{ record.record_type_display }}</strong>
            <span>{{ dateText(record) }}</span>
          </div>
          <p>{{ record.content }}</p>
          <p v-if="record.feedback" class="muted">反馈：{{ record.feedback }}</p>
          <p v-if="record.result" class="muted">结果：{{ record.result }}</p>
        </div>
      </div>
      <p v-else class="muted">尚未追加处理记录。</p>
      <h3 class="process-heading">已完成的待办</h3>
      <ul class="todo-done-list">
        <li v-for="todo in event.todos.filter((item) => item.is_done)" :key="todo.id">
          {{ todo.title }}
          <span v-if="todo.student_detail" class="muted">
            · {{ todo.student_detail.name }}
          </span>
        </li>
      </ul>
      <el-form label-position="top" class="outcome-form">
        <el-form-item label="处理结果（可选）">
          <el-input
            v-model="outcome"
            type="textarea"
            :rows="3"
            placeholder="记录最终处理结果或结案说明"
            aria-label="处理结果"
          />
        </el-form-item>
      </el-form>
    </template>
    <template #footer>
      <el-button :disabled="closing" @click="emit('view-detail')"
        >暂不结案，查看事件详情</el-button
      >
      <el-button
        type="primary"
        :loading="closing"
        @click="emit('close-event', outcome)"
        >直接结案</el-button
      >
    </template>
  </el-dialog>
</template>

<style scoped>
.process-notice {
  margin-bottom: 16px;
}
.process-summary {
  margin-bottom: 18px;
}
.process-heading {
  margin: 16px 0 8px;
  font-size: 15px;
}
.process-list {
  max-height: 220px;
  overflow-y: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 8px 12px;
}
.process-item {
  padding: 8px 0;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.process-item:last-child {
  border-bottom: 0;
}
.process-item-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
}
.process-item p {
  margin: 4px 0 0;
  white-space: pre-wrap;
}
.todo-done-list {
  margin: 0 0 14px;
  padding-left: 20px;
}
.todo-done-list li {
  margin: 4px 0;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
</style>
