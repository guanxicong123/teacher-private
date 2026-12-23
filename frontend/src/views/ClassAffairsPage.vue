<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  api,
  errorMessage,
  type ClassRole,
  type DutyAssignment,
  type ItemPurchase,
  type Student,
} from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const activeTab = ref("roles");
const students = ref<Student[]>([]);
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);

const roles = ref<ClassRole[]>([]);
const items = ref<ItemPurchase[]>([]);
const duties = ref<DutyAssignment[]>([]);

const categoryOptions = [
  { value: "committee", label: "班委" },
  { value: "subject_rep", label: "科代表" },
  { value: "group_leader", label: "组长" },
  { value: "dorm_leader", label: "舍长" },
  { value: "other", label: "其他" },
];
const areaOptions = [
  { value: "classroom", label: "课室" },
  { value: "public_area", label: "公区" },
];
const weekdayOptions = [
  { value: 1, label: "星期一" },
  { value: 2, label: "星期二" },
  { value: 3, label: "星期三" },
  { value: 4, label: "星期四" },
  { value: 5, label: "星期五" },
  { value: 7, label: "星期五/日" },
];

const roleDialog = ref(false);
const roleSaving = ref(false);
const roleError = ref("");
const editingRole = ref<ClassRole | null>(null);
const roleForm = reactive({
  category: "committee" as ClassRole["category"],
  role_name: "",
  student: "",
  note: "",
  order: 0,
});

const itemDialog = ref(false);
const itemSaving = ref(false);
const itemError = ref("");
const editingItem = ref<ItemPurchase | null>(null);
const itemForm = reactive({ name: "", spec: "", quantity: "", purpose: "", remark: "" });

const dutyDialog = ref(false);
const dutySaving = ref(false);
const dutyError = ref("");
const editingDuty = ref<DutyAssignment | null>(null);
const dutyForm = reactive({
  weekday: 1,
  area: "classroom" as DutyAssignment["area"],
  task: "",
  order: 0,
  students: [] as string[],
});

const canWrite = computed(() => workspace.isAdmin && !workspace.currentClass?.archived);
const classId = computed(() => workspace.selectedId || "");

async function loadStudents() {
  if (!classId.value) return;
  const { data } = await api.get<{ results: Student[] }>(
    `classes/${classId.value}/students/`,
  );
  students.value = data.results;
}

async function loadAll() {
  if (!classId.value || !workspace.currentClass) return;
  loading.value = true;
  loadError.value = "";
  try {
    const [rolesData, itemsData, dutiesData] = await Promise.all([
      api.get<{ results: ClassRole[] }>(`classes/${classId.value}/class-affairs/roles/`),
      api.get<{ results: ItemPurchase[] }>(`classes/${classId.value}/class-affairs/items/`),
      api.get<{ results: DutyAssignment[] }>(`classes/${classId.value}/class-affairs/duties/`),
    ]);
    roles.value = rolesData.data.results;
    items.value = itemsData.data.results;
    duties.value = dutiesData.data.results;
    await loadStudents();
  } catch (error) {
    loadError.value = errorMessage(error);
  } finally {
    loading.value = false;
  }
}

async function initialize() {
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadAll();
  } catch (error) {
    loadError.value = errorMessage(error);
  }
}

watch(
  () => workspace.selectedId,
  () => {
    if (initialized.value) void loadAll();
  },
);

onMounted(initialize);

function studentLabel(student: Student) {
  return `${student.name}（${student.student_number}）`;
}

function weekdayLabel(weekday: number) {
  return weekdayOptions.find((item) => item.value === weekday)?.label || String(weekday);
}

function dutyStudentNames(duty: DutyAssignment) {
  return duty.student_details.map((item) => item.name).join("、");
}

/* Roles */
function openRole(role: ClassRole | null = null) {
  editingRole.value = role;
  roleForm.category = role?.category || "committee";
  roleForm.role_name = role?.role_name || "";
  roleForm.student = role?.student || "";
  roleForm.note = role?.note || "";
  roleForm.order = role?.order || 0;
  roleError.value = "";
  roleDialog.value = true;
}

async function saveRole() {
  if (!canWrite.value) return;
  roleSaving.value = true;
  roleError.value = "";
  const base = `classes/${classId.value}/class-affairs/roles/`;
  try {
    const payload = {
      category: roleForm.category,
      role_name: roleForm.role_name,
      student: roleForm.student || null,
      note: roleForm.note,
      order: roleForm.order,
    };
    if (editingRole.value) {
      await api.patch(`${base}${editingRole.value.id}/`, {
        ...payload,
        version: editingRole.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    roleDialog.value = false;
    ElMessage.success("班干部已保存");
    await loadAll();
  } catch (error) {
    roleError.value = errorMessage(error);
  } finally {
    roleSaving.value = false;
  }
}

async function removeRole(role: ClassRole) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(`确认删除“${role.role_name}”？`, "删除班干部", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
    await api.delete(`classes/${classId.value}/class-affairs/roles/${role.id}/`, {
      data: { version: role.version },
    });
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close") ElMessage.error(errorMessage(error));
  }
}

/* Items */
function openItem(item: ItemPurchase | null = null) {
  editingItem.value = item;
  itemForm.name = item?.name || "";
  itemForm.spec = item?.spec || "";
  itemForm.quantity = item?.quantity || "";
  itemForm.purpose = item?.purpose || "";
  itemForm.remark = item?.remark || "";
  itemError.value = "";
  itemDialog.value = true;
}

async function saveItem() {
  if (!canWrite.value) return;
  itemSaving.value = true;
  itemError.value = "";
  const base = `classes/${classId.value}/class-affairs/items/`;
  try {
    const payload = { ...itemForm };
    if (editingItem.value) {
      await api.patch(`${base}${editingItem.value.id}/`, {
        ...payload,
        version: editingItem.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    itemDialog.value = false;
    ElMessage.success("物品已保存");
    await loadAll();
  } catch (error) {
    itemError.value = errorMessage(error);
  } finally {
    itemSaving.value = false;
  }
}

async function removeItem(item: ItemPurchase) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(`确认删除“${item.name}”？`, "删除物品", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
    await api.delete(`classes/${classId.value}/class-affairs/items/${item.id}/`, {
      data: { version: item.version },
    });
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close") ElMessage.error(errorMessage(error));
  }
}

/* Duties */
function openDuty(duty: DutyAssignment | null = null) {
  editingDuty.value = duty;
  dutyForm.weekday = duty?.weekday || 1;
  dutyForm.area = duty?.area || "classroom";
  dutyForm.task = duty?.task || "";
  dutyForm.order = duty?.order || 0;
  dutyForm.students = duty?.students ? [...duty.students] : [];
  dutyError.value = "";
  dutyDialog.value = true;
}

async function saveDuty() {
  if (!canWrite.value) return;
  dutySaving.value = true;
  dutyError.value = "";
  const base = `classes/${classId.value}/class-affairs/duties/`;
  try {
    const payload = {
      weekday: dutyForm.weekday,
      area: dutyForm.area,
      task: dutyForm.task,
      order: dutyForm.order,
      students: dutyForm.students,
    };
    if (editingDuty.value) {
      await api.patch(`${base}${editingDuty.value.id}/`, {
        ...payload,
        version: editingDuty.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    dutyDialog.value = false;
    ElMessage.success("值日排班已保存");
    await loadAll();
  } catch (error) {
    dutyError.value = errorMessage(error);
  } finally {
    dutySaving.value = false;
  }
}

async function removeDuty(duty: DutyAssignment) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(`确认删除“${duty.task}”？`, "删除值日排班", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
    await api.delete(`classes/${classId.value}/class-affairs/duties/${duty.id}/`, {
      data: { version: duty.version },
    });
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close") ElMessage.error(errorMessage(error));
  }
}

function exportSheet(sheet: string) {
  const anchor = document.createElement("a");
  anchor.href = `/api/classes/${classId.value}/class-affairs/exports/${encodeURIComponent(sheet)}/`;
  anchor.click();
}
</script>

<template>
  <section v-loading="loading">
    <div class="page-heading">
      <div>
        <h1>班务管理</h1>
        <p class="page-description">维护班干部、物品购置和值日排班，并按原表导出。</p>
      </div>
      <div class="heading-actions">
        <el-button :disabled="!classId" @click="exportSheet('班干部')">导出班干部表</el-button>
        <el-button :disabled="!classId" @click="exportSheet('物品购置')">导出物品清单</el-button>
        <el-button :disabled="!classId" @click="exportSheet('值日表x2')">导出值日表</el-button>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="loadAll">重新加载</el-button>
    </el-alert>

    <el-tabs v-model="activeTab">
      <el-tab-pane label="班干部" name="roles">
        <div class="section-head">
          <span>班委、科代表、组长、舍长等岗位</span>
          <el-button type="primary" :disabled="!canWrite" @click="openRole()">新增岗位</el-button>
        </div>
        <el-empty v-if="!roles.length" description="暂无班干部" />
        <el-table v-else :data="roles" row-key="id" aria-label="班干部列表">
          <el-table-column prop="category_display" label="类别" width="110" />
          <el-table-column prop="role_name" label="职务" min-width="140" />
          <el-table-column label="学生" min-width="120">
            <template #default="{ row }">{{ row.student_detail?.name || "—" }}</template>
          </el-table-column>
          <el-table-column prop="note" label="备注" min-width="140" />
          <el-table-column label="操作" width="120" align="right">
            <template #default="{ row }">
              <el-button link type="primary" :disabled="!canWrite" @click="openRole(row)">编辑</el-button>
              <el-button link type="danger" :disabled="!canWrite" @click="removeRole(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="物品购置" name="items">
        <div class="section-head">
          <span>物品、规格、数量、用途清单</span>
          <el-button type="primary" :disabled="!canWrite" @click="openItem()">新增物品</el-button>
        </div>
        <el-empty v-if="!items.length" description="暂无物品" />
        <el-table v-else :data="items" row-key="id" aria-label="物品购置列表">
          <el-table-column prop="name" label="物品" min-width="140" />
          <el-table-column prop="spec" label="规格" min-width="120" />
          <el-table-column prop="quantity" label="数量" width="100" />
          <el-table-column prop="purpose" label="用途" min-width="140" />
          <el-table-column label="操作" width="120" align="right">
            <template #default="{ row }">
              <el-button link type="primary" :disabled="!canWrite" @click="openItem(row)">编辑</el-button>
              <el-button link type="danger" :disabled="!canWrite" @click="removeItem(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="值日排班" name="duties">
        <div class="section-head">
          <span>课室/公区清洁任务与学生</span>
          <el-button type="primary" :disabled="!canWrite" @click="openDuty()">新增排班</el-button>
        </div>
        <el-empty v-if="!duties.length" description="暂无值日排班" />
        <el-table v-else :data="duties" row-key="id" aria-label="值日排班列表">
          <el-table-column label="星期" width="100">
            <template #default="{ row }">{{ weekdayLabel(row.weekday) }}</template>
          </el-table-column>
          <el-table-column prop="area_display" label="区域" width="100" />
          <el-table-column prop="task" label="清洁任务" min-width="180" />
          <el-table-column label="学生" min-width="180">
            <template #default="{ row }">{{ dutyStudentNames(row) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120" align="right">
            <template #default="{ row }">
              <el-button link type="primary" :disabled="!canWrite" @click="openDuty(row)">编辑</el-button>
              <el-button link type="danger" :disabled="!canWrite" @click="removeDuty(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="roleDialog" :title="editingRole ? '编辑岗位' : '新增岗位'" width="520px">
      <el-alert v-if="roleError" :title="roleError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <el-form-item label="类别"><el-select v-model="roleForm.category"><el-option v-for="item in categoryOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></el-form-item>
        <el-form-item label="职务名称"><el-input id="role-name" v-model="roleForm.role_name" /></el-form-item>
        <el-form-item label="学生"><el-select v-model="roleForm.student" clearable filterable><el-option v-for="student in students" :key="student.id" :label="studentLabel(student)" :value="student.id" /></el-select></el-form-item>
        <el-form-item label="备注"><el-input v-model="roleForm.note" /></el-form-item>
      </el-form>
      <template #footer><el-button :disabled="roleSaving" @click="roleDialog = false">取消</el-button><el-button type="primary" :loading="roleSaving" @click="saveRole">保存</el-button></template>
    </el-dialog>

    <el-dialog v-model="itemDialog" :title="editingItem ? '编辑物品' : '新增物品'" width="520px">
      <el-alert v-if="itemError" :title="itemError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <el-form-item label="物品"><el-input id="item-name" v-model="itemForm.name" /></el-form-item>
        <el-form-item label="规格"><el-input v-model="itemForm.spec" /></el-form-item>
        <el-form-item label="数量"><el-input v-model="itemForm.quantity" /></el-form-item>
        <el-form-item label="用途"><el-input v-model="itemForm.purpose" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="itemForm.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer><el-button :disabled="itemSaving" @click="itemDialog = false">取消</el-button><el-button type="primary" :loading="itemSaving" @click="saveItem">保存</el-button></template>
    </el-dialog>

    <el-dialog v-model="dutyDialog" :title="editingDuty ? '编辑排班' : '新增排班'" width="520px">
      <el-alert v-if="dutyError" :title="dutyError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <el-form-item label="星期"><el-select v-model="dutyForm.weekday"><el-option v-for="item in weekdayOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></el-form-item>
        <el-form-item label="区域"><el-select v-model="dutyForm.area"><el-option v-for="item in areaOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></el-form-item>
        <el-form-item label="清洁任务"><el-input id="duty-task" v-model="dutyForm.task" /></el-form-item>
        <el-form-item label="学生"><el-select id="duty-students" v-model="dutyForm.students" multiple filterable><el-option v-for="student in students" :key="student.id" :label="studentLabel(student)" :value="student.id" /></el-select></el-form-item>
      </el-form>
      <template #footer><el-button :disabled="dutySaving" @click="dutyDialog = false">取消</el-button><el-button type="primary" :loading="dutySaving" @click="saveDuty">保存</el-button></template>
    </el-dialog>
  </section>
</template>

<style scoped>
.page-description {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.heading-actions {
  display: flex;
  gap: 10px;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.dialog-error {
  margin-bottom: 12px;
}
</style>
