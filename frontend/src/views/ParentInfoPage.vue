<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  api,
  errorMessage,
  type ParentCollectionBatch,
  type ParentCollectionResponse,
  type Student,
} from "../api";
import { useWorkspace } from "../store";

import ExcelTransfer from "../components/ExcelTransfer.vue";

const workspace = useWorkspace();
let batchGeneration = 0;
let responseGeneration = 0;
let studentGeneration = 0;

const batches = ref<ParentCollectionBatch[]>([]);
const selectedBatchId = ref("");
const responses = ref<ParentCollectionResponse[]>([]);
const students = ref<Student[]>([]);
const loading = ref(false);
const loadError = ref("");
const search = ref("");
const filterGender = ref("");
const filterCommittee = ref("");
const filterPsych = ref("");
const initialized = ref(false);

const batchDialog = ref(false);
const batchSaving = ref(false);
const batchError = ref("");
const editingBatch = ref<ParentCollectionBatch | null>(null);
const batchForm = reactive({
  name: "",
  scenario: "",
  due_date: "",
  notes: "",
});

const responseDialog = ref(false);
const responseSaving = ref(false);
const responseError = ref("");
const editingResponse = ref<ParentCollectionResponse | null>(null);
const selectedStudentId = ref("");
const responseForm = reactive({
  source_sequence: "",
  fill_person: "",
  gender: "",
  id_number: "",
  birth_date_text: "",
  registered_address: "",
  current_address: "",
  community: "",
  father_name: "",
  father_phone: "",
  mother_name: "",
  mother_phone: "",
  primary_school_committee_experience: "",
  committee_willingness: "",
  allergy_history: "",
  physical_restriction: "",
  activity_eligible: "",
  recent_infectious_disease: "",
  family_structure: "",
  only_child: "",
  psychological_diagnosis: "",
  psychological_follow_up: "",
  nickname: "",
  filled_at_source: "",
  last_updated_source: "",
});

const currentBatch = computed(
  () => batches.value.find((item) => item.id === selectedBatchId.value) || null,
);

function resetFilters() {
  search.value = "";
  filterGender.value = "";
  filterCommittee.value = "";
  filterPsych.value = "";
}

async function fetchPages<T>(path: string) {
  const result: T[] = [];
  for (let page = 1; ; page += 1) {
    const { data } = await api.get<{ results: T[]; next: string | null }>(path, { params: { page } });
    result.push(...data.results);
    if (!data.next) return result;
  }
}

async function loadBatches() {
  const generation = ++batchGeneration;
  const classId = workspace.selectedId;
  if (!classId || !workspace.currentClass) {
    batches.value = [];
    selectedBatchId.value = "";
    responses.value = [];
    return;
  }
  loading.value = true;
  loadError.value = "";
  try {
    const data = await fetchPages<ParentCollectionBatch>(`classes/${classId}/parent-collections/`);
    if (generation !== batchGeneration || classId !== workspace.selectedId) return;
    batches.value = data;
    if (!batches.value.some((item) => item.id === selectedBatchId.value)) {
      selectedBatchId.value = batches.value[0]?.id || "";
    }
    await Promise.all([loadResponses(), loadStudents()]);
  } catch (error) {
    if (generation === batchGeneration) loadError.value = errorMessage(error);
  } finally {
    if (generation === batchGeneration) loading.value = false;
  }
}

async function loadStudents() {
  const generation = ++studentGeneration;
  const classId = workspace.selectedId;
  if (!classId) return;
  try {
    const data = await fetchPages<Student>(`classes/${classId}/students/`);
    if (generation === studentGeneration && classId === workspace.selectedId) students.value = data;
  } catch (error) {
    if (generation === studentGeneration && classId === workspace.selectedId) ElMessage.error(errorMessage(error));
  }
}

async function loadResponses() {
  const generation = ++responseGeneration;
  const batchId = selectedBatchId.value;
  responses.value = [];
  const classId = workspace.selectedId;
  if (!classId || !selectedBatchId.value) {
    responses.value = [];
    return;
  }
  const params = new URLSearchParams();
  if (search.value.trim()) params.set("search", search.value.trim());
  if (filterGender.value) params.set("gender", filterGender.value);
  if (filterCommittee.value)
    params.set("committee_willingness", filterCommittee.value);
  if (filterPsych.value)
    params.set("psychological_follow_up", filterPsych.value);
  try {
    const { data } = await api.get<{ count: number; results: ParentCollectionResponse[] }>(
      `classes/${classId}/parent-collections/${batchId}/responses/?${params}`,
    );
    if (generation === responseGeneration && classId === workspace.selectedId && batchId === selectedBatchId.value) responses.value = data.results;
  } catch (error) {
    if (generation === responseGeneration && classId === workspace.selectedId && batchId === selectedBatchId.value) ElMessage.error(errorMessage(error));
  }
}

async function initialize() {
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadBatches();
  } catch (error) {
    loadError.value = errorMessage(error);
  }
}

watch(
  () => workspace.selectedId,
  () => {
    if (!initialized.value) return;
    resetFilters();
    responseGeneration += 1;
    studentGeneration += 1;
    batches.value = [];
    students.value = [];
    responses.value = [];
    batchDialog.value = false;
    responseDialog.value = false;
    selectedBatchId.value = "";
    void loadBatches();
  },
);

onMounted(initialize);

function openBatch(batch: ParentCollectionBatch | null = null) {
  editingBatch.value = batch;
  batchForm.name = batch?.name || "";
  batchForm.scenario = batch?.scenario || "";
  batchForm.due_date = batch?.due_date || "";
  batchForm.notes = batch?.notes || "";
  batchError.value = "";
  batchDialog.value = true;
}

async function saveBatch() {
  const classId = workspace.selectedId;
  if (!classId) return;
  batchSaving.value = true;
  batchError.value = "";
  const base = `classes/${classId}/parent-collections/`;
  try {
    const payload = {
      name: batchForm.name,
      scenario: batchForm.scenario,
      due_date: batchForm.due_date || null,
      notes: batchForm.notes,
    };
    if (editingBatch.value) {
      await api.patch(`${base}${editingBatch.value.id}/`, {
        ...payload,
        version: editingBatch.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    batchDialog.value = false;
    ElMessage.success("收集批次已保存");
    await loadBatches();
  } catch (error) {
    batchError.value = errorMessage(error);
  } finally {
    batchSaving.value = false;
  }
}

async function removeBatch(batch: ParentCollectionBatch) {
  const classId = workspace.selectedId;
  if (!classId) return;
  try {
    await ElMessageBox.confirm(
      `确认删除批次“${batch.name}”？其下 ${batch.response_count} 条家长信息会一并删除。`,
      "删除收集批次",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(`classes/${classId}/parent-collections/${batch.id}/`, {
      data: { version: batch.version },
    });
    ElMessage.success("收集批次已删除");
    if (selectedBatchId.value === batch.id) selectedBatchId.value = "";
    await loadBatches();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

function assignResponse(response: ParentCollectionResponse) {
  const fields = Object.keys(responseForm) as (keyof typeof responseForm)[];
  for (const field of fields) {
    responseForm[field] = response[field] ?? "";
  }
}

function openResponse(response: ParentCollectionResponse | null = null) {
  editingResponse.value = response;
  selectedStudentId.value = response?.student || "";
  assignResponse(response || ({} as ParentCollectionResponse));
  responseError.value = "";
  responseDialog.value = true;
}

async function saveResponse() {
  const classId = workspace.selectedId;
  if (!classId || !selectedBatchId.value) return;
  const studentId = editingResponse.value?.student || selectedStudentId.value;
  if (!studentId) return;
  responseSaving.value = true;
  responseError.value = "";
  try {
    const payload: Record<string, unknown> = { ...responseForm };
    if (editingResponse.value) payload.version = editingResponse.value.version;
    await api.put(
      `classes/${classId}/parent-collections/${selectedBatchId.value}/responses/${studentId}/`,
      payload,
    );
    responseDialog.value = false;
    ElMessage.success("家长信息已保存");
    await Promise.all([loadResponses(), loadBatches()]);
  } catch (error) {
    responseError.value = errorMessage(error);
  } finally {
    responseSaving.value = false;
  }
}

async function selectBatch(batchId: string) {
  selectedBatchId.value = batchId;
  resetFilters();
  await loadResponses();
}
</script>

<template>
  <section v-loading="loading">
    <div class="page-heading">
      <div>
        <h1>家长信息</h1>
        <p class="page-description">
          按收集批次维护家长端填报信息；仅超级管理员可见，含敏感字段。
        </p>
      </div>
      <el-button type="primary" :disabled="!workspace.isAdmin" @click="openBatch()"
        >新建批次</el-button
      >
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadBatches">重新加载</el-button>
    </el-alert>

    <el-card shadow="never">
      <div class="batch-bar">
        <el-select
          v-model="selectedBatchId"
          placeholder="选择收集批次"
          class="batch-select"
          @change="selectBatch"
        >
          <el-option
            v-for="batch in batches"
            :key="batch.id"
            :label="`${batch.name}（${batch.response_count} 条）`"
            :value="batch.id"
          />
        </el-select>
        <template v-if="currentBatch">
          <el-button link @click="openBatch(currentBatch)">编辑批次</el-button>
          <el-button link type="danger" @click="removeBatch(currentBatch)"
            >删除批次</el-button
          >
        </template>
      </div>

      <ExcelTransfer
        :class-id="workspace.selectedId"
        :class-name="workspace.currentClass?.name || ''"
        kind="parents"
        :batch-id="selectedBatchId"
        :batch-name="currentBatch?.name"
        :can-import="workspace.isAdmin && !workspace.currentClass?.archived"
        @committed="loadBatches"
      />
      <div class="filter-row">
        <el-input
          v-model="search"
          placeholder="姓名、学号或填表人"
          clearable
          @keyup.enter="loadResponses"
          @clear="loadResponses"
        />
        <el-select
          id="parent-filter-gender"
          v-model="filterGender"
          placeholder="性别"
          clearable
          @change="loadResponses"
        >
          <el-option label="男" value="男" />
          <el-option label="女" value="女" />
          <el-option label="其他" value="其他" />
        </el-select>
        <el-select
          id="parent-filter-committee"
          v-model="filterCommittee"
          placeholder="家委意愿"
          clearable
          @change="loadResponses"
        >
          <el-option label="是" value="是" />
          <el-option label="否" value="否" />
        </el-select>
        <el-select
          id="parent-filter-psych"
          v-model="filterPsych"
          placeholder="心理跟进"
          clearable
          @change="loadResponses"
        >
          <el-option label="需要" value="需要" />
          <el-option label="不需要" value="不需要" />
        </el-select>
        <el-button @click="loadResponses">查询</el-button>
        <el-button text @click="resetFilters(); loadResponses()">重置</el-button>
        <el-button
          type="primary"
          :disabled="!currentBatch"
          @click="openResponse()"
          >新增家长信息</el-button
        >
      </div>

      <el-empty
        v-if="!currentBatch"
        :image-size="80"
        description="请先新建并选择收集批次"
      />
      <el-empty
        v-else-if="!responses.length"
        :image-size="64"
        description="该批次还没有家长信息"
      >
        <el-button type="primary" @click="openResponse()">新增家长信息</el-button>
      </el-empty>
      <el-table v-else :data="responses" row-key="id" aria-label="家长信息列表">
        <el-table-column prop="student_detail.student_number" label="学号" width="90" />
        <el-table-column label="学生" min-width="110">
          <template #default="{ row }">{{ row.student_detail.name }}</template>
        </el-table-column>
        <el-table-column prop="fill_person" label="填表人" min-width="100" />
        <el-table-column prop="gender" label="性别" width="70" />
        <el-table-column prop="family_structure" label="家庭结构" min-width="110" />
        <el-table-column
          prop="committee_willingness"
          label="家委意愿"
          width="100"
        />
        <el-table-column
          prop="activity_eligible"
          label="综合实践"
          width="100"
        />
        <el-table-column
          prop="psychological_follow_up"
          label="心理跟进"
          width="100"
        />
        <el-table-column label="操作" width="90" align="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openResponse(row)"
              >查看/编辑</el-button
            >
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog
      v-model="batchDialog"
      :title="editingBatch ? '编辑收集批次' : '新建收集批次'"
      width="560px"
    >
      <el-alert
        v-if="batchError"
        :title="batchError"
        type="error"
        :closable="false"
        show-icon
        class="dialog-error"
      />
      <el-form label-position="top" @submit.prevent="saveBatch">
        <el-form-item label="批次名称" for="parent-batch-name">
          <el-input id="parent-batch-name" v-model="batchForm.name" required />
        </el-form-item>
        <el-form-item label="活动场景" for="parent-batch-scenario">
          <el-input id="parent-batch-scenario" v-model="batchForm.scenario" />
        </el-form-item>
        <el-form-item label="截止日期" for="parent-batch-due">
          <el-date-picker
            id="parent-batch-due"
            v-model="batchForm.due_date"
            type="date"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item label="备注" for="parent-batch-notes">
          <el-input id="parent-batch-notes" v-model="batchForm.notes" type="textarea" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="batchSaving" @click="batchDialog = false">取消</el-button>
        <el-button type="primary" :loading="batchSaving" @click="saveBatch"
          >保存批次</el-button
        >
      </template>
    </el-dialog>

    <el-dialog
      v-model="responseDialog"
      :title="
        editingResponse
          ? `家长信息 · ${editingResponse.student_detail.name}`
          : '家长信息'
      "
      width="860px"
      top="4vh"
    >
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        class="sensitive-tip"
        title="此页含身份证、手机、住址、健康和心理关爱信息，仅超级管理员可见。"
      />
      <el-alert
        v-if="responseError"
        :title="responseError"
        type="error"
        :closable="false"
        show-icon
        class="dialog-error"
      />
      <el-form label-position="top" class="parent-form">
        <el-form-item v-if="!editingResponse" label="学生" for="parent-response-student">
          <el-select
            id="parent-response-student"
            v-model="selectedStudentId"
            placeholder="选择学生"
            filterable
          >
            <el-option
              v-for="student in students"
              :key="student.id"
              :label="`${student.name}（${student.student_number}）`"
              :value="student.id"
            />
          </el-select>
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="序号"><el-input v-model="responseForm.source_sequence" /></el-form-item>
          <el-form-item label="填表人"><el-input id="parent-response-fill-person" v-model="responseForm.fill_person" /></el-form-item>
          <el-form-item label="性别"><el-input id="parent-response-gender" v-model="responseForm.gender" /></el-form-item>
          <el-form-item label="身份证号码"><el-input v-model="responseForm.id_number" /></el-form-item>
          <el-form-item label="出生年月"><el-input v-model="responseForm.birth_date_text" /></el-form-item>
          <el-form-item label="家庭结构"><el-input v-model="responseForm.family_structure" /></el-form-item>
          <el-form-item label="是否独生子女"><el-input v-model="responseForm.only_child" /></el-form-item>
          <el-form-item label="小学家委经历"><el-input v-model="responseForm.primary_school_committee_experience" /></el-form-item>
          <el-form-item label="家委意愿"><el-input v-model="responseForm.committee_willingness" /></el-form-item>
          <el-form-item label="父亲姓名"><el-input v-model="responseForm.father_name" /></el-form-item>
          <el-form-item label="父亲手机"><el-input v-model="responseForm.father_phone" /></el-form-item>
          <el-form-item label="母亲姓名"><el-input v-model="responseForm.mother_name" /></el-form-item>
          <el-form-item label="母亲手机"><el-input v-model="responseForm.mother_phone" /></el-form-item>
          <el-form-item label="社区/村委"><el-input v-model="responseForm.community" /></el-form-item>
          <el-form-item label="昵称"><el-input v-model="responseForm.nickname" /></el-form-item>
          <el-form-item label="填写时间"><el-input v-model="responseForm.filled_at_source" /></el-form-item>
          <el-form-item label="最后更新时间"><el-input v-model="responseForm.last_updated_source" /></el-form-item>
        </div>
        <el-form-item label="户籍地址"><el-input v-model="responseForm.registered_address" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="现居住地址"><el-input v-model="responseForm.current_address" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="过敏史"><el-input v-model="responseForm.allergy_history" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="特殊体质"><el-input v-model="responseForm.physical_restriction" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="能否参加综合实践"><el-input v-model="responseForm.activity_eligible" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="近两周传染病"><el-input v-model="responseForm.recent_infectious_disease" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="心理疾病"><el-input v-model="responseForm.psychological_diagnosis" type="textarea" :rows="2" /></el-form-item>
        <el-form-item label="心理跟进"><el-input id="parent-response-psych" v-model="responseForm.psychological_follow_up" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="responseSaving" @click="responseDialog = false">取消</el-button>
        <el-button type="primary" :loading="responseSaving" @click="saveResponse"
          >保存家长信息</el-button
        >
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.page-description {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.batch-bar,
.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.batch-select {
  width: 320px;
}
.filter-row :deep(.el-input) {
  width: 180px;
}
.filter-row :deep(.el-select) {
  width: 145px;
}
.dialog-error,
.sensitive-tip {
  margin-bottom: 12px;
}
.parent-form .form-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0 16px;
}
@media (max-width: 1100px) {
  .parent-form .form-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
