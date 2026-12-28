<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { api, errorMessage } from "../api";

const props = defineProps<{
  classId: string;
  className: string;
  kind: "students" | "parents";
  batchId?: string;
  batchName?: string;
  canImport: boolean;
}>();
const emit = defineEmits<{ committed: [] }>();
type RowStatus = "NEW" | "UPDATE" | "UNCHANGED" | "CONFLICT" | "ERROR";
interface PreviewRow {
  line: number;
  status: RowStatus;
  student_number: string;
  name: string;
  message: string;
  changes: { field: string; label: string; before: unknown; after: unknown }[];
}
interface ImportPreview {
  id: string;
  status: "PREVIEW" | "COMMITTED";
  can_commit: boolean;
  source_name: string;
  summary: Record<RowStatus, number>;
  ignored_columns: string[];
  rows: PreviewRow[];
}
const labels: Record<RowStatus, string> = {
  NEW: "新增",
  UPDATE: "更新",
  UNCHANGED: "无变化",
  CONFLICT: "冲突",
  ERROR: "错误",
};
const title = computed(() =>
  props.kind === "students" ? "学生花名册" : "家长信息",
);
const available = computed(
  () =>
    Boolean(props.classId) &&
    (props.kind !== "parents" || Boolean(props.batchId)),
);
const base = computed(() => `classes/${props.classId}/excel/`);
const params = computed(() =>
  props.kind === "parents" ? { batch_id: props.batchId } : {},
);
const dialog = ref(false);
const input = ref<HTMLInputElement | null>(null);
const file = ref<File | null>(null);
const clearEmpty = ref(false);
const busy = ref(false);
const downloading = ref(false);
const error = ref("");
const result = ref<ImportPreview | null>(null);
const page = ref(1);
let generation = 0;
let downloadGeneration = 0;
let controller: AbortController | null = null;
const visibleRows = computed(
  () => result.value?.rows.slice((page.value - 1) * 50, page.value * 50) || [],
);

function reset() {
  generation += 1;
  downloadGeneration += 1;
  controller?.abort();
  dialog.value = false;
  busy.value = false;
  downloading.value = false;
  result.value = null;
  file.value = null;
  error.value = "";
  clearEmpty.value = false;
  page.value = 1;
  if (input.value) input.value.value = "";
}
watch(() => [props.classId, props.batchId], reset);
onBeforeUnmount(reset);
watch(clearEmpty, () => {
  result.value = null;
  error.value = "";
});

function choose(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] || null;
  result.value = null;
  error.value = "";
  page.value = 1;
}

async function explain(caught: unknown) {
  // Blob downloads can carry a JSON validation error.
  const response = (caught as { response?: { data?: unknown } })?.response;
  if (response?.data instanceof Blob) {
    try {
      response.data = JSON.parse(await response.data.text());
    } catch {
      /* Use the standard message. */
    }
  }
  return errorMessage(caught);
}

async function download(template = false) {
  const requestGeneration = ++downloadGeneration;
  downloading.value = true;
  error.value = "";
  try {
    const { data } = await api.get(`${base.value}${props.kind}/`, {
      params: { ...params.value, ...(template ? { template: "1" } : {}) },
      responseType: "blob",
    });
    if (requestGeneration !== downloadGeneration) return;
    const link = document.createElement("a");
    const url = URL.createObjectURL(data);
    link.href = url;
    link.download = `${props.className}_${props.batchName ? props.batchName + "_" : ""}${title.value}${template ? "_填写模板" : ""}.xlsx`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (caught) {
    if (requestGeneration === downloadGeneration)
      error.value = await explain(caught);
  } finally {
    if (requestGeneration === downloadGeneration) downloading.value = false;
  }
}

async function preview() {
  if (!file.value || !available.value || !props.canImport) return;
  const requestGeneration = ++generation;
  controller?.abort();
  controller = new AbortController();
  busy.value = true;
  result.value = null;
  error.value = "";
  const payload = new FormData();
  payload.append("file", file.value);
  payload.append("clear_empty", String(clearEmpty.value));
  try {
    const { data } = await api.post<ImportPreview>(
      `${base.value}${props.kind}/`,
      payload,
      { params: params.value, signal: controller.signal },
    );
    if (requestGeneration === generation) {
      result.value = data;
      page.value = 1;
    }
  } catch (caught) {
    if (requestGeneration === generation) error.value = await explain(caught);
  } finally {
    if (requestGeneration === generation) busy.value = false;
  }
}

async function commit() {
  if (!result.value?.can_commit || !props.canImport) return;
  const requestGeneration = generation;
  busy.value = true;
  error.value = "";
  const path = `${base.value}imports/${result.value.id}/`;
  try {
    const { data } = await api.post<ImportPreview>(path);
    if (requestGeneration !== generation) return;
    result.value = data;
    ElMessage.success("导入已完成");
    emit("committed");
  } catch (caught) {
    if (requestGeneration !== generation) return;
    // After a lost confirmation response, query the same batch before allowing a retry.
    try {
      const { data } = await api.get<ImportPreview>(path);
      if (requestGeneration !== generation) return;
      result.value = data;
      if (data.status === "COMMITTED") {
        emit("committed");
        return;
      }
    } catch {
      /* Retrying this batch remains idempotent. */
    }
    if (
      (caught as { response?: { status: number } })?.response?.status === 409 &&
      result.value
    )
      result.value.can_commit = false;
    if (requestGeneration === generation) error.value = await explain(caught);
  } finally {
    if (requestGeneration === generation) busy.value = false;
  }
}

function display(value: unknown) {
  if (value === true) return "是";
  if (value === false) return "否";
  return value === "" || value == null ? "（空）" : String(value);
}
</script>

<template>
  <div class="excel-transfer">
    <div class="excel-buttons">
      <el-button :disabled="!available || downloading" @click="download(true)"
        >下载填写模板</el-button
      >
      <el-button
        :disabled="!available || downloading"
        :loading="downloading"
        @click="download()"
        >导出 Excel</el-button
      >
      <el-button v-if="canImport" :disabled="!available" @click="dialog = true"
        >导入 / 回导 Excel</el-button
      >
    </div>
    <el-alert
      v-if="error && !dialog"
      :title="error"
      type="error"
      :closable="false"
      show-icon
    />
    <el-dialog
      v-model="dialog"
      destroy-on-close
      :title="`${title}导入预览`"
      width="min(1100px, 95vw)"
      :close-on-click-modal="!busy"
      :close-on-press-escape="!busy"
      :show-close="!busy"
    >
      <p>
        目标班级：<strong>{{ className }}</strong
        ><span v-if="batchName">
          · 收集批次：<strong>{{ batchName }}</strong></span
        >
      </p>
      <p class="excel-help">
        学号、电话、证件请按文本填写。保留系统列可回导修改姓名和学号。缺行不删除，未提供列不更新。
      </p>
      <input
        ref="input"
        type="file"
        accept=".xlsx"
        aria-label="选择 Excel 文件"
        :disabled="busy"
        @change="choose"
      />
      <el-checkbox v-model="clearEmpty" :disabled="busy" class="excel-clear"
        >确认将已提供列中的空白清空（默认保留原值）</el-checkbox
      >
      <el-alert
        v-if="clearEmpty"
        title="空白单元格将清空对应字段，请逐项核对下面的原值和新值。未提供的列仍保留。"
        type="warning"
        :closable="false"
        show-icon
      />
      <el-alert
        v-if="error"
        :title="error"
        type="error"
        :closable="false"
        show-icon
      />
      <template v-if="result">
        <p class="excel-summary">
          <el-tag
            v-for="(label, key) in labels"
            :key="key"
            :type="key === 'ERROR' || key === 'CONFLICT' ? 'danger' : 'info'"
            >{{ label }} {{ result.summary[key] }}</el-tag
          >
        </p>
        <el-alert
          v-if="result.ignored_columns.length"
          :title="`以下列不参与导入：${result.ignored_columns.join('、')}`"
          type="warning"
          :closable="false"
          show-icon
        />
        <el-alert
          v-if="result.status === 'COMMITTED'"
          title="此批次已提交，再次确认不会重复写入。"
          type="success"
          :closable="false"
          show-icon
        />
        <el-alert
          v-else-if="!result.can_commit"
          title="存在冲突或错误，整批不会写入。请修正文件后重新预览。"
          type="error"
          :closable="false"
          show-icon
        />
        <el-table
          :data="visibleRows"
          row-key="line"
          max-height="380"
          aria-label="Excel 导入差异"
        >
          <el-table-column prop="line" label="Excel 行" width="85" />
          <el-table-column label="结果" width="85"
            ><template #default="{ row }">{{
              labels[row.status as RowStatus]
            }}</template></el-table-column
          >
          <el-table-column prop="student_number" label="学号" width="100" />
          <el-table-column prop="name" label="姓名" width="110" />
          <el-table-column label="原值 → 新值 / 问题" min-width="350"
            ><template #default="{ row }">
              <div v-for="change in row.changes" :key="change.field">
                {{ change.label }}：{{ display(change.before) }} →
                {{ display(change.after) }}
              </div>
              <span v-if="row.message">{{ row.message }}</span><span
                v-else-if="!row.changes.length"
                >无变化</span
              >
            </template></el-table-column
          >
        </el-table>
        <el-pagination
          v-model:current-page="page"
          :page-size="50"
          :total="result.rows.length"
          layout="prev, pager, next, total"
        />
      </template>
      <template #footer>
        <el-button :disabled="busy" @click="dialog = false">关闭</el-button>
        <el-button
          :disabled="!file || busy || !canImport"
          :loading="busy"
          @click="preview"
          >预览差异</el-button
        >
        <el-button
          type="primary"
          :disabled="!result?.can_commit || busy || !canImport"
          :loading="busy"
          @click="commit"
          >确认导入</el-button
        >
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.excel-transfer {
  margin-bottom: 14px;
}
.excel-buttons,
.excel-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.excel-help {
  color: var(--el-text-color-secondary);
}
.excel-clear {
  display: flex;
  margin: 12px 0;
}
.el-alert,
.el-pagination {
  margin-top: 12px;
}
</style>
