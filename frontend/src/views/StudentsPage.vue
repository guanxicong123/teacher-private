<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox, vLoading } from "element-plus";
import "element-plus/es/components/loading/style/css";
import { api, errorMessage, type Boarding, type Student } from "../api";
import { useWorkspace } from "../store";

import ExcelTransfer from "../components/ExcelTransfer.vue";

const workspace = useWorkspace();
const router = useRouter();
const students = ref<Student[]>([]);
const search = ref("");
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
const dialog = ref(false);
const saving = ref(false);
const formError = ref("");
const editing = ref<Student | null>(null);
const form = reactive<{
  student_number: string;
  name: string;
  boarding: Boarding;
  snack_marker: boolean;
}>({
  student_number: "",
  name: "",
  boarding: "DAY",
  snack_marker: false,
});
let generation = 0;

const canEdit = computed(
  () =>
    workspace.isAdmin &&
    Boolean(workspace.currentClass) &&
    !workspace.currentClass?.archived,
);
const visibleStudents = computed(() => {
  const keyword = search.value.trim().toLowerCase();
  if (!keyword) return students.value;
  return students.value.filter(
    (item) =>
      item.name.toLowerCase().includes(keyword) ||
      item.student_number.toLowerCase().includes(keyword),
  );
});

function boardingLabel(value: Boarding) {
  if (value === "BOARDING") return "住宿";
  if (value === "HALF_DAY") return "半走读";
  return "走读";
}

function boardingTagType(value: Boarding) {
  if (value === "BOARDING") return "primary";
  if (value === "HALF_DAY") return "warning";
  return "info";
}

async function loadStudents() {
  const requestGeneration = ++generation;
  const classId = workspace.selectedId;
  if (!classId || !workspace.currentClass) {
    students.value = [];
    loading.value = false;
    loadError.value = "";
    return;
  }
  loading.value = true;
  loadError.value = "";
  try {
    const result: Student[] = [];
    let page = 1;
    let next = true;
    while (next) {
      const { data } = await api.get(`classes/${classId}/students/`, {
        params: { page },
      });
      if (requestGeneration !== generation) return;
      result.push(...data.results);
      next = Boolean(data.next);
      page += 1;
    }
    if (requestGeneration === generation) students.value = result;
  } catch (error) {
    if (requestGeneration === generation) {
      students.value = [];
      loadError.value = errorMessage(error);
    }
  } finally {
    if (requestGeneration === generation) loading.value = false;
  }
}

function clearClassState() {
  search.value = "";
  students.value = [];
  dialog.value = false;
  editing.value = null;
  formError.value = "";
}

async function initialize() {
  loading.value = true;
  loadError.value = "";
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadStudents();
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
    clearClassState();
    void loadStudents();
  },
);

onMounted(initialize);

function retryLoad() {
  if (!initialized.value) void initialize();
  else void loadStudents();
}

function openEditor(student: Student | null = null) {
  if (!canEdit.value) return;
  editing.value = student;
  form.student_number = student?.student_number || "";
  form.name = student?.name || "";
  form.boarding = student?.boarding || "DAY";
  form.snack_marker = Boolean(student?.snack_marker);
  formError.value = "";
  dialog.value = true;
}

async function save() {
  const classId = workspace.selectedId;
  if (!classId || !canEdit.value) return;
  saving.value = true;
  formError.value = "";
  try {
    if (editing.value) {
      await api.patch(
        `classes/${classId}/students/${editing.value.id}/`,
        { ...form, version: editing.value.version },
      );
    } else {
      await api.post(`classes/${classId}/students/`, form);
    }
    dialog.value = false;
    ElMessage.success("学生已保存");
    await loadStudents();
  } catch (error) {
    formError.value = errorMessage(error);
  } finally {
    saving.value = false;
  }
}

async function remove(student: Student) {
  const classId = workspace.selectedId;
  if (!classId || !canEdit.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除“${student.name}”（学号 ${student.student_number}）？`,
      "删除学生",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(`classes/${classId}/students/${student.id}/`, {
      data: { version: student.version },
    });
    await loadStudents();
    ElMessage.success("学生已删除");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}
</script>

<template>
  <section>
    <div class="page-heading">
      <div>
        <h1>学生花名册</h1>
        <p class="page-description">
          {{
            workspace.currentClass
              ? `${workspace.currentClass.name} · 学号、姓名、住宿安排与课间餐标记`
              : "请先选择或创建班级，再维护本班学生。"
          }}
        </p>
      </div>
      <el-button
        v-if="workspace.isAdmin"
        type="primary"
        :disabled="!canEdit"
        @click="openEditor()"
        >新增学生</el-button
      >
    </div>

    <el-alert
      v-if="workspace.currentClass?.archived"
      title="当前班级已归档，花名册只读。恢复班级后才能新增、编辑或删除学生。"
      type="info"
      :closable="false"
      show-icon
      class="student-notice"
    />
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="retryLoad">重新加载</el-button>
    </el-alert>

    <ExcelTransfer
      :class-id="workspace.selectedId"
      :class-name="workspace.currentClass?.name || ''"
      kind="students"
      :can-import="canEdit"
      @committed="loadStudents"
    />
    <el-card shadow="never" class="roster-card">
      <template #header>
        <div class="roster-toolbar">
          <span class="roster-summary">
            {{
              workspace.currentClass
                ? `共 ${students.length} 名学生`
                : "尚未选择班级"
            }}
          </span>
          <el-input
            v-model="search"
            class="search"
            placeholder="按姓名或学号搜索"
            aria-label="按姓名或学号搜索"
            clearable
          />
        </div>
      </template>
      <div v-loading="loading" class="roster-body" aria-live="polite">
        <el-empty
          v-if="!loading && !loadError && !visibleStudents.length"
          :description="
            !workspace.currentClass
              ? '请先到班级管理选择或创建班级'
              : search
                ? '没有找到匹配的学生'
                : '本班还没有学生'
          "
        >
          <el-button
            v-if="!workspace.currentClass"
            @click="router.push('/classes')"
            >前往班级管理</el-button
          >
          <el-button
            v-else-if="canEdit && !search"
            type="primary"
            @click="openEditor()"
            >新增第一名学生</el-button
          >
        </el-empty>
        <el-table
          v-else
          :data="visibleStudents"
          row-key="id"
          aria-label="学生花名册"
        >
          <el-table-column prop="student_number" label="学号" min-width="140" />
          <el-table-column prop="name" label="姓名" min-width="140" />
          <el-table-column label="住宿安排" min-width="120">
            <template #default="{ row }">
              <el-tag
                :type="boardingTagType(row.boarding)"
                effect="plain"
              >
                {{ boardingLabel(row.boarding) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column
            v-if="workspace.isAdmin"
            label="课间餐"
            min-width="100"
          >
            <template #default="{ row }">
              {{ row.snack_marker ? "已标记" : "未标记" }}
            </template>
          </el-table-column>
          <el-table-column
            v-if="workspace.isAdmin"
            label="操作"
            width="240"
            align="right"
          >
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click="router.push(`/students/${row.id}/history`)"
                >事件历史</el-button
              >
              <el-button
                link
                type="primary"
                :disabled="!canEdit"
                @click="openEditor(row)"
                >编辑</el-button
              >
              <el-button
                link
                type="danger"
                :disabled="!canEdit"
                @click="remove(row)"
                >删除</el-button
              >
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>

    <el-dialog
      v-model="dialog"
      :title="editing ? '编辑学生' : '新增学生'"
      width="500px"
      :close-on-click-modal="!saving"
      :show-close="!saving"
      :close-on-press-escape="!saving"
    >
      <el-form label-position="top" @submit.prevent="save">
        <el-form-item label="学号" for="student-number">
          <el-input
            id="student-number"
            v-model="form.student_number"
            maxlength="64"
            placeholder="文本学号，保留前导零"
            required
          />
        </el-form-item>
        <el-form-item label="姓名" for="student-name">
          <el-input
            id="student-name"
            v-model="form.name"
            maxlength="80"
            required
          />
        </el-form-item>
        <el-form-item label="住宿安排" for="student-boarding">
          <el-radio-group id="student-boarding" v-model="form.boarding">
            <el-radio-button value="DAY">走读</el-radio-button>
            <el-radio-button value="BOARDING">住宿</el-radio-button>
            <el-radio-button value="HALF_DAY">半走读</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="课间餐" for="student-snack">
          <el-switch
            id="student-snack"
            v-model="form.snack_marker"
            aria-label="课间餐"
            active-text="已标记"
            inactive-text="未标记"
          />
        </el-form-item>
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
            >保存学生</el-button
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
.student-notice {
  margin-bottom: 18px;
}
.roster-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}
.roster-summary {
  color: var(--el-text-color-secondary);
  font-size: 14px;
}
.roster-body {
  min-height: 180px;
}
</style>
