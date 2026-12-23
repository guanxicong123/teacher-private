<script setup lang="ts">
import { ref, watch } from "vue";
import axios from "axios";
import { ElMessage } from "element-plus";
import { api, errorMessage, type EventDetail } from "../api";

const props = defineProps<{ modelValue: boolean; event: EventDetail }>();
const emit = defineEmits<{ (event: "update:modelValue", value: boolean): void }>();

const scope = ref<"full" | "selected">("full");
const selectedRecordIds = ref<string[]>([]);
const selectedAttachmentIds = ref<string[]>([]);
const selectedStudentIds = ref<string[]>([]);
const exportingKind = ref("");
const exportError = ref("");

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return;
    scope.value = "full";
    selectedRecordIds.value = props.event.records.map((record) => record.id);
    selectedAttachmentIds.value = props.event.attachments.map((item) => item.id);
    selectedStudentIds.value = props.event.students.map((item) => item.id);
    exportError.value = "";
  },
);

const recordLabel = (record: EventDetail["records"][number]) => {
  const date =
    record.date_unknown || !record.actual_date ? "日期待核实" : record.actual_date;
  return `${record.record_type_display} · ${date} · ${record.content.slice(0, 28)}${
    record.content.length > 28 ? "…" : ""
  }`;
};

function filenameFromDisposition(header: string | undefined, fallback: string) {
  if (!header) return fallback;
  const utf8 = header.match(/filename\*\s*=\s*([^;]+)/i);
  if (utf8) {
    const value = utf8[1].trim().replace(/^"|"$/g, "");
    const encoded = value.split("''").slice(1).join("''") || value;
    try {
      return decodeURIComponent(encoded);
    } catch {
      return encoded;
    }
  }
  const plain = header.match(/filename\s*=\s*"?([^";]+)"?/i);
  return plain ? plain[1] : fallback;
}

async function readableExportError(error: unknown) {
  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      const parsed = JSON.parse(await error.response.data.text());
      return parsed.message || "导出失败，请稍后重试。";
    } catch {
      return "导出失败，请稍后重试。";
    }
  }
  return errorMessage(error);
}

async function runExport(kind: string, fallbackName: string) {
  if (exportingKind.value) return;
  exportingKind.value = kind;
  exportError.value = "";
  const payload: Record<string, unknown> = { kind };
  if (scope.value === "selected") {
    payload.record_ids = [...selectedRecordIds.value];
    payload.attachment_ids = [...selectedAttachmentIds.value];
    payload.student_ids = [...selectedStudentIds.value];
  }
  try {
    const response = await api.post(
      `classes/${props.event.classroom}/events/${props.event.id}/exports/`,
      payload,
      { responseType: "blob", timeout: 0 },
    );
    const disposition = response.headers["content-disposition"];
    const contentType = response.headers["content-type"];
    const filename = filenameFromDisposition(
      typeof disposition === "string" ? disposition : undefined,
      fallbackName,
    );
    const blob =
      response.data instanceof Blob
        ? response.data
        : new Blob([response.data], {
            type:
              typeof contentType === "string"
                ? contentType
                : "application/octet-stream",
          });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    ElMessage.success(`已生成：${filename}`);
  } catch (error) {
    exportError.value = await readableExportError(error);
  } finally {
    exportingKind.value = "";
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="导出材料"
    width="760px"
    :close-on-click-modal="!exportingKind"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="export-summary">
      <p>
        <strong>{{ event.event_number }} {{ event.title }}</strong>
      </p>
      <div class="export-counts">
        <el-tag effect="plain">处理记录 {{ event.records.length }} 条</el-tag>
        <el-tag effect="plain">附件 {{ event.attachments.length }} 份</el-tag>
        <el-tag effect="plain">参与学生 {{ event.students.length }} 人</el-tag>
        <el-tag effect="plain">通知 {{ event.notifications.length }} 条</el-tag>
        <el-tag effect="plain">待办 {{ event.todos.length }} 条</el-tag>
      </div>
    </div>

    <el-alert
      v-if="exportError"
      :title="exportError"
      type="error"
      :closable="false"
      show-icon
      class="export-error"
    />

    <el-radio-group v-model="scope" class="export-scope">
      <el-radio-button value="full">整件事件：全部记录、通知、待办和附件</el-radio-button>
      <el-radio-button value="selected">选定材料：仅导出勾选范围</el-radio-button>
    </el-radio-group>

    <div v-if="scope === 'selected'" class="export-selection">
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        title="选定材料会在报告、目录、时间线和文件名中标注范围；未勾选的学生、处理记录、通知、待办和附件不会进入本次导出。请确认原件本身不含需要排除的内容。"
      />
      <div class="selection-section">
        <h4>参与学生（{{ selectedStudentIds.length }}/{{ event.students.length }}）</h4>
        <el-checkbox-group v-model="selectedStudentIds">
          <el-checkbox
            v-for="student in event.students"
            :key="student.id"
            :value="student.id"
            >{{ student.name }}（{{ student.student_number }}）</el-checkbox
          >
        </el-checkbox-group>
      </div>
      <div class="selection-section">
        <h4>处理记录（{{ selectedRecordIds.length }}/{{ event.records.length }}）</h4>
        <p v-if="!event.records.length" class="muted">本事件暂无处理记录。</p>
        <el-checkbox-group v-model="selectedRecordIds" class="selection-record-list">
          <el-checkbox
            v-for="record in event.records"
            :key="record.id"
            :value="record.id"
            >{{ recordLabel(record) }}</el-checkbox
          >
        </el-checkbox-group>
      </div>
      <div class="selection-section">
        <h4>附件（{{ selectedAttachmentIds.length }}/{{ event.attachments.length }}）</h4>
        <p v-if="!event.attachments.length" class="muted">本事件暂无附件。</p>
        <el-checkbox-group v-model="selectedAttachmentIds" class="selection-record-list">
          <el-checkbox
            v-for="attachment in event.attachments"
            :key="attachment.id"
            :value="attachment.id"
            >{{ attachment.number }} {{ attachment.original_name }}（{{
              attachment.source_display
            }}）</el-checkbox
          >
        </el-checkbox-group>
      </div>
    </div>

    <div class="export-buttons">
      <el-button
        :loading="exportingKind === 'report_docx'"
        :disabled="Boolean(exportingKind) && exportingKind !== 'report_docx'"
        @click="runExport('report_docx', '事件情况说明.docx')"
        >导出事件报告 DOCX</el-button
      >
      <el-button
        :loading="exportingKind === 'timeline_xlsx'"
        :disabled="Boolean(exportingKind) && exportingKind !== 'timeline_xlsx'"
        @click="runExport('timeline_xlsx', '事件处理时间线.xlsx')"
        >导出处理时间线 XLSX</el-button
      >
      <el-button
        :loading="exportingKind === 'catalog_xlsx'"
        :disabled="Boolean(exportingKind) && exportingKind !== 'catalog_xlsx'"
        @click="runExport('catalog_xlsx', '附件目录.xlsx')"
        >导出附件目录 XLSX</el-button
      >
      <el-button
        :loading="exportingKind === 'attachments_zip'"
        :disabled="Boolean(exportingKind) && exportingKind !== 'attachments_zip'"
        @click="runExport('attachments_zip', '全部附件.zip')"
        >{{ scope === "selected" ? "下载选定附件 ZIP" : "下载全部附件 ZIP" }}</el-button
      >
      <el-button
        type="primary"
        :loading="exportingKind === 'full_zip'"
        :disabled="Boolean(exportingKind) && exportingKind !== 'full_zip'"
        @click="runExport('full_zip', '完整事件材料.zip')"
        >{{ scope === "selected" ? "导出选定材料 ZIP" : "导出完整事件材料 ZIP" }}</el-button
      >
    </div>
    <p class="muted export-note">
      导出前会核对原件是否存在以及校验值是否一致；若缺件或损坏，会列出具体附件编号和原因，不会生成标注为“完整”的成功包。系统只生成下载文件，不会自动发送给家长或学校。
    </p>
  </el-dialog>
</template>

<style scoped>
.export-summary {
  margin-bottom: 12px;
}
.export-summary p {
  margin-bottom: 8px;
}
.export-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.export-error {
  margin-bottom: 12px;
}
.export-scope {
  margin: 12px 0;
}
.export-selection {
  max-height: 38vh;
  overflow-y: auto;
  padding: 12px;
  margin-bottom: 14px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  background: var(--el-fill-color-blank);
}
.selection-section {
  margin-top: 12px;
}
.selection-section h4 {
  margin: 0 0 6px;
  font-size: 13px;
}
.selection-record-list {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.selection-record-list :deep(.el-checkbox) {
  height: auto;
  margin-right: 0;
  white-space: normal;
  text-align: left;
}
.export-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.export-buttons :deep(.el-button + .el-button) {
  margin-left: 0;
}
.export-note {
  margin-top: 12px;
  font-size: 12px;
  line-height: 1.5;
}
</style>
