<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, vLoading } from "element-plus";
import axios from "axios";
import "element-plus/es/components/loading/style/css";
import {
  api,
  errorMessage,
  type EventPeriod,
  type EventSummary,
  type EventType,
  type Student,
} from "../api";
import { EVENT_STATUS_OPTIONS, EVENT_TYPE_OPTIONS, PERIOD_OPTIONS } from "../eventMeta";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const router = useRouter();
const route = useRoute();

const events = ref<EventSummary[]>([]);
const students = ref<Student[]>([]);
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
const dialog = ref(false);
const saving = ref(false);
const formError = ref("");
const onlyUnknown = ref(false);
let generation = 0;

const filters = reactive({
  search: "",
  student: "",
  event_type: "",
  status: "",
  occurrence_from: "",
  occurrence_to: "",
  record_date_from: "",
  record_date_to: "",
});

const form = reactive({
  title: "",
  date_unknown: false,
  occurrence_date: "",
  occurrence_period: "UNKNOWN" as EventPeriod,
  event_type: "" as EventType | "",
  description: "",
  location: "",
  source: "",
  needs_follow_up: true,
  student_ids: [] as string[],
});

const canCreate = computed(
  () =>
    workspace.isAdmin &&
    Boolean(workspace.currentClass) &&
    !workspace.currentClass?.archived,
);

function queryObject() {
  const result: Record<string, string> = {};
  if (filters.search.trim()) result.search = filters.search.trim();
  if (filters.student) result.student = filters.student;
  if (filters.event_type) result.event_type = filters.event_type;
  if (filters.status) result.status = filters.status;
  if (filters.occurrence_from) result.occurrence_from = filters.occurrence_from;
  if (filters.occurrence_to) result.occurrence_to = filters.occurrence_to;
  if (filters.record_date_from)
    result.record_date_from = filters.record_date_from;
  if (filters.record_date_to) result.record_date_to = filters.record_date_to;
  if (onlyUnknown.value) result.date_unknown = "true";
  return result;
}

function applyRouteQuery() {
  for (const key of Object.keys(filters) as (keyof typeof filters)[]) {
    const value = route.query[key];
    filters[key] = typeof value === "string" ? value : "";
  }
  onlyUnknown.value = route.query.date_unknown === "true";
}

function occurrenceText(event: EventSummary) {
  if (event.date_unknown || !event.occurrence_date) return "日期待核实";
  return `${event.occurrence_date} ${event.occurrence_period_display}`;
}

async function loadStudents() {
  const classId = workspace.selectedId;
  if (!classId || !workspace.currentClass) {
    students.value = [];
    return;
  }
  const rows: Student[] = [];
  let page = 1;
  let next = true;
  while (next) {
    const { data } = await api.get(`classes/${classId}/students/`, {
      params: { page },
    });
    rows.push(...data.results);
    next = Boolean(data.next);
    page += 1;
  }
  students.value = rows;
}

async function loadEvents() {
  const requestGeneration = ++generation;
  const classId = workspace.selectedId;
  if (!classId || !workspace.currentClass) {
    events.value = [];
    loading.value = false;
    loadError.value = "";
    return;
  }
  loading.value = true;
  loadError.value = "";
  try {
    const result: EventSummary[] = [];
    const params = queryObject();
    let page = 1;
    let next = true;
    while (next) {
      const { data } = await api.get(`classes/${classId}/events/`, {
        params: { ...params, page },
      });
      if (requestGeneration !== generation) return;
      result.push(...data.results);
      next = Boolean(data.next);
      page += 1;
    }
    if (requestGeneration === generation) events.value = result;
  } catch (error) {
    if (requestGeneration === generation) {
      events.value = [];
      loadError.value = errorMessage(error);
    }
  } finally {
    if (requestGeneration === generation) loading.value = false;
  }
}

async function queryEvents() {
  await router.replace({ path: "/events", query: queryObject() });
  await loadEvents();
}

function resetFilters() {
  filters.search = "";
  filters.student = "";
  filters.event_type = "";
  filters.status = "";
  filters.occurrence_from = "";
  filters.occurrence_to = "";
  filters.record_date_from = "";
  filters.record_date_to = "";
  onlyUnknown.value = false;
  void queryEvents();
}

async function initialize() {
  loading.value = true;
  loadError.value = "";
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    applyRouteQuery();
    initialized.value = true;
    await Promise.all([loadStudents(), loadEvents()]);
  } catch (error) {
    if (!initialized.value) {
      loadError.value = errorMessage(error);
      loading.value = false;
    }
  }
}

watch(
  () => workspace.selectedId,
  async () => {
    if (!initialized.value) return;
    Object.assign(filters, {
      search: "",
      student: "",
      event_type: "",
      status: "",
      occurrence_from: "",
      occurrence_to: "",
      record_date_from: "",
      record_date_to: "",
    });
    onlyUnknown.value = false;
    dialog.value = false;
    await router.replace({ path: "/events", query: {} });
    await Promise.all([loadStudents(), loadEvents()]);
  },
);

onMounted(initialize);

function resetForm() {
  form.title = "";
  form.date_unknown = false;
  form.occurrence_date = "";
  form.occurrence_period = "UNKNOWN";
  form.event_type = "";
  form.description = "";
  form.location = "";
  form.source = "";
  form.needs_follow_up = true;
  form.student_ids = [];
  formError.value = "";
}

function openCreate() {
  if (!canCreate.value) return;
  resetForm();
  dialog.value = true;
}

async function saveEvent() {
  const classId = workspace.selectedId;
  if (!classId || !canCreate.value) return;
  saving.value = true;
  formError.value = "";
  try {
    const payload = {
      title: form.title,
      date_unknown: form.date_unknown,
      occurrence_date: form.date_unknown ? null : form.occurrence_date || null,
      occurrence_period: form.occurrence_period,
      event_type: form.event_type,
      description: form.description,
      location: form.location,
      source: form.source,
      needs_follow_up: form.needs_follow_up,
      student_ids: form.student_ids,
    };
    const { data } = await api.post(`classes/${classId}/events/`, payload);
    dialog.value = false;
    ElMessage.success("事件已登记");
    await router.push(`/events/${data.id}`);
  } catch (error) {
    formError.value = errorMessage(error);
  } finally {
    saving.value = false;
  }
}

const batchDialog = ref(false);
const batchSelected = ref<string[]>([]);
const batchExporting = ref("");
const batchError = ref("");

function openBatchExport() {
  if (!events.value.length) return;
  batchSelected.value = events.value.map((item) => item.id);
  batchError.value = "";
  batchDialog.value = true;
}

function batchFilename(header: unknown, fallback: string) {
  if (typeof header !== "string") return fallback;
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

async function readableBatchError(error: unknown) {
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

async function runBatchExport(kind: "ledger_xlsx" | "full_zip") {
  const classId = workspace.selectedId;
  if (!classId || batchExporting.value) return;
  if (!batchSelected.value.length) {
    batchError.value = "请至少选择一个事件。";
    return;
  }
  batchExporting.value = kind;
  batchError.value = "";
  try {
    const response = await api.post(
      `classes/${classId}/exports/`,
      { kind, event_ids: [...batchSelected.value] },
      { responseType: "blob", timeout: 0 },
    );
    const filename = batchFilename(
      response.headers["content-disposition"],
      kind === "ledger_xlsx" ? "事件汇总台账.xlsx" : "事件材料包.zip",
    );
    const blob =
      response.data instanceof Blob
        ? response.data
        : new Blob([response.data], {
            type:
              typeof response.headers["content-type"] === "string"
                ? response.headers["content-type"]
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
    batchError.value = await readableBatchError(error);
  } finally {
    batchExporting.value = "";
  }
}
</script>

<template>
  <section>
    <div class="page-heading">
      <div>
        <h1>事件管理</h1>
        <p class="page-description">
          {{
            workspace.currentClass
              ? `${workspace.currentClass.name} · 登记事件、追加处理、跟踪通知与待办`
              : "请先选择或创建班级，再查看事件。"
          }}
        </p>
      </div>
      <div v-if="workspace.isAdmin" class="heading-actions">
        <el-button :disabled="!events.length" @click="openBatchExport"
          >导出班级材料</el-button
        >
        <el-button type="primary" :disabled="!canCreate" @click="openCreate"
          >记录事件</el-button
        >
      </div>
    </div>

    <el-alert
      v-if="workspace.currentClass?.archived"
      title="当前班级已归档，事件只读。恢复班级后才能新增或修改事件。"
      type="info"
      :closable="false"
      show-icon
      class="event-notice"
    />
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadEvents">重新加载</el-button>
    </el-alert>

    <el-card shadow="never" class="filter-card">
      <el-form label-position="top" class="filter-grid" @submit.prevent="queryEvents">
        <el-form-item label="搜索">
          <el-input
            v-model="filters.search"
            placeholder="姓名、学号、事件编号、标题或内容"
            aria-label="搜索事件"
            clearable
          />
        </el-form-item>
        <el-form-item label="事件类型">
          <el-select
            v-model="filters.event_type"
            clearable
            placeholder="全部类型"
            aria-label="事件类型筛选"
          >
            <el-option
              v-for="item in EVENT_TYPE_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="处理状态">
          <el-select
            v-model="filters.status"
            clearable
            placeholder="全部状态"
            aria-label="事件状态筛选"
          >
            <el-option
              v-for="item in EVENT_STATUS_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="涉及学生">
          <el-select
            v-model="filters.student"
            filterable
            clearable
            placeholder="全部学生"
            aria-label="涉及学生筛选"
          >
            <el-option
              v-for="item in students"
              :key="item.id"
              :label="`${item.name}（${item.student_number}）`"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="发生日期从">
          <el-date-picker
            v-model="filters.occurrence_from"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="发生日期从"
          />
        </el-form-item>
        <el-form-item label="发生日期到">
          <el-date-picker
            v-model="filters.occurrence_to"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="发生日期到"
          />
        </el-form-item>
        <el-form-item label="处理日期从">
          <el-date-picker
            v-model="filters.record_date_from"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="处理日期从"
          />
        </el-form-item>
        <el-form-item label="处理日期到">
          <el-date-picker
            v-model="filters.record_date_to"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="处理日期到"
          />
        </el-form-item>
        <el-form-item>
          <el-checkbox v-model="onlyUnknown">只看日期待核实</el-checkbox>
        </el-form-item>
        <el-form-item>
          <div class="filter-actions">
            <el-button type="primary" native-type="submit">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </div>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="never" class="event-table-card">
      <div v-loading="loading" class="event-table-body" aria-live="polite">
        <el-empty
          v-if="!loading && !loadError && !events.length"
          description="当前条件下没有事件"
        >
          <el-button
            v-if="canCreate"
            type="primary"
            @click="openCreate"
            >记录第一件事件</el-button
          >
        </el-empty>
        <el-table
          v-else
          :data="events"
          row-key="id"
          aria-label="事件列表"
        >
          <el-table-column label="事件编号" min-width="145">
            <template #default="{ row }">
              <code>{{ row.event_number }}</code>
            </template>
          </el-table-column>
          <el-table-column label="发生日期" min-width="130">
            <template #default="{ row }">{{ occurrenceText(row) }}</template>
          </el-table-column>
          <el-table-column label="事件" min-width="210">
            <template #default="{ row }">
              <strong>{{ row.title }}</strong>
              <div class="muted">{{ row.event_type_display }}</div>
            </template>
          </el-table-column>
          <el-table-column label="涉及学生" min-width="170">
            <template #default="{ row }">
              {{ row.students.map((item: Student) => item.name).join("、") }}
            </template>
          </el-table-column>
          <el-table-column label="最近处理" min-width="220">
            <template #default="{ row }">
              <template v-if="row.latest_record">
                <span class="muted">
                  {{ row.latest_record.period_display }} ·
                  {{ row.latest_record.record_type_display }}
                </span>
                <div class="latest-text">{{ row.latest_record.content }}</div>
              </template>
              <span v-else class="muted">尚未处理</span>
            </template>
          </el-table-column>
          <el-table-column label="记录 / 附件" width="105">
            <template #default="{ row }">
              {{ row.record_count }} / {{ row.attachment_count ?? 0 }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="95">
            <template #default="{ row }">
              <el-tag :type="row.status === 'OPEN' ? 'warning' : 'success'">
                {{ row.status_display }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="160" align="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click="router.push(`/events/${row.id}`)"
                >查看详情</el-button
              >
              <el-button
                link
                type="primary"
                @click="router.push({ path: `/events/${row.id}`, query: { export: '1' } })"
                >导出</el-button
              >
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <el-dialog v-model="batchDialog" title="导出班级材料" width="620px">
      <el-alert
        v-if="batchError"
        :title="batchError"
        type="error"
        :closable="false"
        show-icon
        class="batch-error"
      />
      <p class="muted">
        勾选本班要导出的事件。汇总台账每个事件一行；材料包顶层包含汇总台账，并按事件编号和标题建立目录。多人事件只按事件出现一次。
      </p>
      <div class="batch-selection">
        <el-checkbox-group v-model="batchSelected">
          <el-checkbox
            v-for="item in events"
            :key="item.id"
            :value="item.id"
            >{{ item.event_number }} · {{ item.title }}（{{ item.attachment_count ?? 0 }} 份附件）</el-checkbox
          >
        </el-checkbox-group>
      </div>
      <div class="batch-actions">
        <span class="muted">已选 {{ batchSelected.length }} / {{ events.length }} 个事件</span>
        <el-button
          :loading="batchExporting === 'ledger_xlsx'"
          :disabled="Boolean(batchExporting) && batchExporting !== 'ledger_xlsx'"
          @click="runBatchExport('ledger_xlsx')"
          >导出汇总台账 XLSX</el-button
        >
        <el-button
          type="primary"
          :loading="batchExporting === 'full_zip'"
          :disabled="Boolean(batchExporting) && batchExporting !== 'full_zip'"
          @click="runBatchExport('full_zip')"
          >导出多事件材料包 ZIP</el-button
        >
      </div>
    </el-dialog>

    <el-dialog
      v-model="dialog"
      title="登记事件"
      width="680px"
      :close-on-click-modal="!saving"
      :show-close="!saving"
      :close-on-press-escape="!saving"
    >
      <el-form label-position="top" @submit.prevent="saveEvent">
        <el-form-item label="事件标题" for="event-title">
          <el-input
            id="event-title"
            v-model="form.title"
            maxlength="200"
            placeholder="简述事情；待核实的说法不要写成已确认结论"
            required
          />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="发生日期" for="event-occurrence-date">
            <div class="date-with-unknown">
              <el-date-picker
                id="event-occurrence-date"
                v-model="form.occurrence_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择发生日期"
                :disabled="form.date_unknown"
              />
              <el-checkbox v-model="form.date_unknown"
                >日期待核实</el-checkbox
              >
            </div>
          </el-form-item>
          <el-form-item label="发生时段" for="event-period">
            <el-select id="event-period" v-model="form.occurrence_period">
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
          <el-form-item label="事件类型" for="event-type">
            <el-select
              id="event-type"
              v-model="form.event_type"
              placeholder="请选择"
              required
            >
              <el-option
                v-for="item in EVENT_TYPE_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="是否需要跟进" for="event-follow-up">
            <el-switch
              id="event-follow-up"
              v-model="form.needs_follow_up"
              aria-label="是否需要跟进"
            />
          </el-form-item>
        </div>
        <el-form-item label="涉及学生" for="event-students">
          <el-select
            id="event-students"
            v-model="form.student_ids"
            multiple
            filterable
            placeholder="从本班花名册选择一名或多名学生"
            style="width: 100%"
          >
            <el-option
              v-for="item in students"
              :key="item.id"
              :label="`${item.name}（${item.student_number}）`"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="事件描述" for="event-description">
          <el-input
            id="event-description"
            v-model="form.description"
            type="textarea"
            :rows="4"
            placeholder="记录谁反映了什么、已核实哪些情况"
            required
          />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="地点（可选）" for="event-location">
            <el-input id="event-location" v-model="form.location" />
          </el-form-item>
          <el-form-item label="信息来源（可选）" for="event-source">
            <el-input
              id="event-source"
              v-model="form.source"
              placeholder="如学生本人、家长、科任老师、现场观察"
            />
          </el-form-item>
        </div>
        <el-alert
          v-if="formError"
          :title="formError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="saving" @click="dialog = false">取消</el-button>
          <el-button type="primary" native-type="submit" :loading="saving"
            >保存事件</el-button
          >
        </div>
      </el-form>
    </el-dialog>
  </section>
</template>

<style scoped>
.page-description {
  margin-top: 6px;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}
.event-notice {
  margin-bottom: 18px;
}
.filter-card {
  margin-bottom: 18px;
}
.filter-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 4px 16px;
}
.filter-grid :deep(.el-form-item) {
  margin-bottom: 12px;
}
.filter-grid :deep(.el-select),
.filter-grid :deep(.el-date-editor) {
  width: 100%;
}
.filter-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  padding-top: 28px;
}
.event-table-card :deep(.el-card__body) {
  padding: 0;
}
.event-table-body {
  min-height: 180px;
}
.latest-text {
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 260px;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.form-row :deep(.el-select) {
  width: 100%;
}
.date-with-unknown {
  display: flex;
  gap: 12px;
  align-items: center;
}
.date-with-unknown :deep(.el-date-editor) {
  flex: 1;
}
.heading-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}
.batch-error {
  margin-bottom: 10px;
}
.batch-selection {
  max-height: 260px;
  overflow-y: auto;
  margin: 12px 0;
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}
.batch-selection :deep(.el-checkbox-group) {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}
.batch-selection :deep(.el-checkbox) {
  height: auto;
  margin-right: 0;
  white-space: normal;
  text-align: left;
}
.batch-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}
.batch-actions .muted {
  margin-right: auto;
}
@media (max-width: 1100px) {
  .filter-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
