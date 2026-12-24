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
const areaOptions: { value: DutyAssignment["area"]; label: string }[] = [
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
interface RolePositionGroup {
  key: string;
  category: ClassRole["category"];
  role_name: string;
  roles: ClassRole[];
}
const editingRoleGroup = ref<RolePositionGroup | null>(null);
const roleForm = reactive({
  category: "committee" as ClassRole["category"],
  role_name: "",
  student_ids: [] as string[],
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

const rolePositionGroups = computed<RolePositionGroup[]>(() => {
  const groups = new Map<string, RolePositionGroup>();
  for (const role of roles.value) {
    const key = `${role.category}::${role.role_name}`;
    let group = groups.get(key);
    if (!group) {
      group = {
        key,
        category: role.category,
        role_name: role.role_name,
        roles: [],
      };
      groups.set(key, group);
    }
    group.roles.push(role);
  }
  return Array.from(groups.values());
});

const roleGroups = computed(() =>
  categoryOptions
    .map((category) => ({
      ...category,
      positions: rolePositionGroups.value.filter(
        (position) => position.category === category.value,
      ),
    }))
    .filter((group) => group.positions.length > 0),
);

const dutyWeekdays = computed(() =>
  weekdayOptions.filter((day) =>
    duties.value.some((duty) => duty.weekday === day.value),
  ),
);

const dutyAreas = computed(() =>
  areaOptions
    .map((area) => {
      const rows = duties.value.filter((duty) => duty.area === area.value);
      return {
        ...area,
        tasks: Array.from(new Set(rows.map((duty) => duty.task))),
        total: rows.length,
      };
    })
    .filter((area) => area.total > 0),
);

function dutyEntries(
  area: DutyAssignment["area"],
  weekday: number,
  task: string,
) {
  return duties.value.filter(
    (duty) =>
      duty.area === area && duty.weekday === weekday && duty.task === task,
  );
}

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

function dutyStudentNames(duty: DutyAssignment) {
  return duty.student_details.map((item) => item.name).join("、");
}

function rolePersonText(group: RolePositionGroup) {
  return group.roles
    .map((role) => role.student_detail?.name)
    .filter((name): name is string => Boolean(name))
    .join("、");
}

function roleAssignmentCount(positions: RolePositionGroup[]) {
  return positions.reduce((sum, item) => sum + item.roles.length, 0);
}

/* Roles */
function openRole(group: RolePositionGroup | null = null) {
  editingRoleGroup.value = group;
  roleForm.category = group?.category || "committee";
  roleForm.role_name = group?.role_name || "";
  roleForm.student_ids = group
    ? group.roles
        .map((role) => role.student)
        .filter((studentId): studentId is string => Boolean(studentId))
    : [];
  roleForm.note = group?.roles[0]?.note || "";
  roleForm.order = group?.roles[0]?.order || 0;
  roleError.value = "";
  roleDialog.value = true;
}

async function saveRole() {
  if (!canWrite.value) return;
  roleSaving.value = true;
  roleError.value = "";
  const base = `classes/${classId.value}/class-affairs/roles/`;
  const roleName = roleForm.role_name.trim();
  if (!roleName) {
    roleError.value = "请填写职务名称。";
    roleSaving.value = false;
    return;
  }
  try {
    if (editingRoleGroup.value) {
      for (const role of editingRoleGroup.value.roles) {
        await api.delete(`${base}${role.id}/`, {
          data: { version: role.version },
        });
      }
    }
    const studentIds: (string | null)[] = roleForm.student_ids.length
      ? roleForm.student_ids
      : [null];
    for (const studentId of studentIds) {
      await api.post(base, {
        category: roleForm.category,
        role_name: roleName,
        student: studentId,
        note: roleForm.note,
        order: roleForm.order,
      });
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

async function removeRole(group: RolePositionGroup) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除“${group.role_name}”岗位及该岗位下的 ${group.roles.length} 条任职记录？`,
      "删除班干部",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
      },
    );
    for (const role of group.roles) {
      await api.delete(`classes/${classId.value}/class-affairs/roles/${role.id}/`, {
        data: { version: role.version },
      });
    }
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

    <div class="summary-grid">
      <button class="summary-card" type="button" @click="activeTab = 'roles'">
        <span class="summary-num">{{ rolePositionGroups.length }}</span>
        <span class="summary-label">班干部岗位</span>
        <span class="summary-hint">{{ roles.length }} 人次 · {{ roleGroups.length }} 个类别</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'items'">
        <span class="summary-num">{{ items.length }}</span>
        <span class="summary-label">物品购置</span>
        <span class="summary-hint">物品、规格、数量、用途</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'duties'">
        <span class="summary-num">{{ duties.length }}</span>
        <span class="summary-label">值日排班</span>
        <span class="summary-hint">按星期 × 清洁任务</span>
      </button>
    </div>

    <el-tabs v-model="activeTab">
      <el-tab-pane :label="`班干部（${rolePositionGroups.length}）`" name="roles">
        <div class="section-head">
          <span>班委、科代表、组长、舍长等岗位</span>
          <el-button type="primary" :disabled="!canWrite" @click="openRole()">新增岗位</el-button>
        </div>
        <el-empty v-if="!roles.length" description="暂无班干部" />
        <div v-else class="role-groups">
          <p class="duty-hint">双击岗位卡片可编辑；鼠标悬停时显示右上角删除图标。</p>
          <section v-for="group in roleGroups" :key="group.value" class="role-group">
            <div class="group-title">
              <span class="group-badge">{{ group.label }}</span>
              <span class="muted">{{ group.positions.length }} 个岗位 · {{ roleAssignmentCount(group.positions) }} 人次</span>
            </div>
            <div class="role-grid">
              <div
                v-for="position in group.positions"
                :key="position.key"
                class="role-card"
                :class="{ 'can-edit': canWrite }"
                :tabindex="canWrite ? 0 : -1"
                :title="canWrite ? '双击编辑；悬停显示删除' : ''"
                @dblclick="canWrite && openRole(position)"
                @keydown.enter="canWrite && openRole(position)"
              >
                <button
                  v-if="canWrite"
                  type="button"
                  class="role-delete"
                  title="删除"
                  aria-label="删除"
                  @click.stop="removeRole(position)"
                  @dblclick.stop
                >
                  <svg
                    viewBox="0 0 24 24"
                    width="14"
                    height="14"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M3 6h18" />
                    <path d="M8 6V4h8v2" />
                    <path d="M19 6l-1 14H6L5 6" />
                    <path d="M10 11v6M14 11v6" />
                  </svg>
                </button>
                <div class="role-main">
                  <span class="role-name">{{ position.role_name }}</span>
                  <span
                    class="role-person"
                    :class="{ 'unassigned': !rolePersonText(position) }"
                  >{{ rolePersonText(position) || "待指定" }}</span>
                </div>
                <p v-if="position.roles[0]?.note" class="role-note">{{ position.roles[0].note }}</p>
              </div>
            </div>
          </section>
        </div>
      </el-tab-pane>

      <el-tab-pane :label="`物品购置（${items.length}）`" name="items">
        <div class="section-head">
          <span>物品、规格、数量、用途清单</span>
          <el-button type="primary" :disabled="!canWrite" @click="openItem()">新增物品</el-button>
        </div>
        <el-empty v-if="!items.length" description="暂无物品" />
        <el-table v-else :data="items" row-key="id" aria-label="物品购置列表" class="items-table">
          <el-table-column type="index" label="序号" width="70" />
          <el-table-column label="物品" min-width="140">
            <template #default="{ row }"><strong>{{ row.name }}</strong></template>
          </el-table-column>
          <el-table-column prop="spec" label="规格" min-width="120" />
          <el-table-column label="数量" width="100">
            <template #default="{ row }">
              <el-tag v-if="row.quantity" effect="plain">{{ row.quantity }}</el-tag>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="purpose" label="用途" min-width="140" />
          <el-table-column label="操作" width="120" align="right">
            <template #default="{ row }">
              <el-button link type="primary" :disabled="!canWrite" @click="openItem(row)">编辑</el-button>
              <el-button link type="danger" :disabled="!canWrite" @click="removeItem(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane :label="`值日排班（${duties.length}）`" name="duties">
        <div class="section-head">
          <span>课室/公区清洁任务与学生</span>
          <el-button type="primary" :disabled="!canWrite" @click="openDuty()">新增排班</el-button>
        </div>
        <el-empty v-if="!duties.length" description="暂无值日排班" />
        <div v-else class="duty-sections">
          <p class="duty-hint">双击姓名可编辑；鼠标悬停时显示删除按钮。</p>
          <section v-for="area in dutyAreas" :key="area.value" class="duty-area">
            <div class="group-title">
              <span class="group-badge">{{ area.label }}</span>
              <span class="muted">{{ area.total }} 项安排</span>
            </div>
            <div class="duty-matrix-wrap">
              <table class="duty-matrix">
                <thead>
                  <tr>
                    <th class="task-col">清洁任务</th>
                    <th v-for="day in dutyWeekdays" :key="day.value">{{ day.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="task in area.tasks" :key="task">
                    <th class="task-col">{{ task }}</th>
                    <td v-for="day in dutyWeekdays" :key="day.value">
                      <template v-if="dutyEntries(area.value, day.value, task).length">
                        <div
                          v-for="entry in dutyEntries(area.value, day.value, task)"
                          :key="entry.id"
                          class="duty-entry"
                          :class="{ 'can-edit': canWrite }"
                          :tabindex="canWrite ? 0 : -1"
                          :title="canWrite ? '双击编辑；悬停显示删除' : ''"
                          @dblclick="canWrite && openDuty(entry)"
                          @keydown.enter="canWrite && openDuty(entry)"
                        >
                          <span class="duty-names">{{ dutyStudentNames(entry) || "待指定" }}</span>
                          <button
                            v-if="canWrite"
                            type="button"
                            class="duty-delete"
                            title="删除"
                            aria-label="删除"
                            @click.stop="removeDuty(entry)"
                            @dblclick.stop
                          >
                            <svg
                              viewBox="0 0 24 24"
                              width="14"
                              height="14"
                              fill="none"
                              stroke="currentColor"
                              stroke-width="2"
                              stroke-linecap="round"
                              stroke-linejoin="round"
                              aria-hidden="true"
                            >
                              <path d="M3 6h18" />
                              <path d="M8 6V4h8v2" />
                              <path d="M19 6l-1 14H6L5 6" />
                              <path d="M10 11v6M14 11v6" />
                            </svg>
                          </button>
                        </div>
                      </template>
                      <span v-else class="empty-cell">—</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="roleDialog" :title="editingRoleGroup ? '编辑岗位' : '新增岗位'" width="520px">
      <el-alert v-if="roleError" :title="roleError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <el-form-item label="类别"><el-select v-model="roleForm.category"><el-option v-for="item in categoryOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select></el-form-item>
        <el-form-item label="职务名称"><el-input id="role-name" v-model="roleForm.role_name" /></el-form-item>
        <el-form-item label="学生（可多选）"><el-select id="role-students" v-model="roleForm.student_ids" multiple filterable clearable placeholder="可多选学生；留空为待指定"><el-option v-for="student in students" :key="student.id" :label="studentLabel(student)" :value="student.id" /></el-select></el-form-item>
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
.muted {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.summary-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 14px 16px;
  text-align: left;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.summary-card:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: var(--el-box-shadow-light);
}
.summary-num {
  font-size: 26px;
  font-weight: 700;
  color: var(--el-color-primary);
  line-height: 1.2;
}
.summary-label {
  font-size: 14px;
  font-weight: 600;
}
.summary-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.role-groups,
.duty-sections {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.group-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.group-badge {
  padding: 2px 10px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
}
.role-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
.role-card {
  position: relative;
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  background: var(--el-fill-color-blank);
  outline: none;
}
.role-card.can-edit {
  cursor: pointer;
  user-select: none;
}
.role-card.can-edit:hover {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-7);
}
.role-card.can-edit:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.role-main {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  padding-right: 20px;
}
.role-name {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.role-person {
  flex: 1;
  min-width: 60px;
  text-align: right;
  font-size: 15px;
  font-weight: 600;
  word-break: break-all;
}
.role-person.unassigned {
  color: var(--el-text-color-placeholder);
  font-weight: normal;
}
.role-note {
  margin-top: 4px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.role-delete {
  position: absolute;
  top: 5px;
  right: 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  padding: 0;
  color: var(--el-color-danger);
  background: transparent;
  border: 0;
  border-radius: 4px;
  cursor: pointer;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transition: opacity 0.12s ease, background-color 0.12s ease;
}
.role-card:hover .role-delete,
.role-card:focus-within .role-delete {
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.role-delete:hover {
  background: var(--el-color-danger-light-9);
}
.role-delete:focus-visible {
  outline: 2px solid var(--el-color-danger);
  outline-offset: 1px;
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.role-delete svg {
  display: block;
}
.duty-matrix-wrap {
  overflow-x: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}
.duty-matrix {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
  table-layout: fixed;
  background: var(--el-bg-color);
}
.duty-matrix th,
.duty-matrix td {
  padding: 8px 10px;
  vertical-align: top;
  text-align: left;
  border-bottom: 1px solid var(--el-border-color-lighter);
  border-right: 1px solid var(--el-border-color-lighter);
  font-size: 13px;
}
.duty-matrix td:last-child,
.duty-matrix th:last-child {
  border-right: 0;
}
.duty-matrix tbody tr:last-child th,
.duty-matrix tbody tr:last-child td {
  border-bottom: 0;
}
.duty-matrix thead th {
  background: var(--el-fill-color-light);
  font-weight: 600;
  color: var(--el-text-color-regular);
  text-align: center;
}
.duty-matrix .task-col {
  width: 180px;
  background: var(--el-fill-color-blank);
  font-weight: 600;
  color: var(--el-text-color-regular);
}
.duty-entry {
  position: relative;
  display: block;
  margin: -4px -6px;
  padding: 4px 6px;
  border-radius: 4px;
  outline: none;
}
.duty-entry.can-edit {
  cursor: pointer;
  user-select: none;
}
.duty-entry.can-edit:hover {
  background: var(--el-color-primary-light-9);
}
.duty-entry.can-edit:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.duty-names {
  display: block;
  font-weight: 600;
  line-height: 1.5;
  word-break: break-all;
}
.duty-entry.can-edit .duty-names {
  padding-right: 20px;
}
.duty-delete {
  position: absolute;
  top: 1px;
  right: 1px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  padding: 0;
  color: var(--el-color-danger);
  background: transparent;
  border: 0;
  border-radius: 4px;
  cursor: pointer;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transition: opacity 0.12s ease, background-color 0.12s ease;
}
.duty-entry:hover .duty-delete,
.duty-entry:focus-within .duty-delete {
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.duty-delete:hover {
  background: var(--el-color-danger-light-9);
}
.duty-delete:focus-visible {
  outline: 2px solid var(--el-color-danger);
  outline-offset: 1px;
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.duty-delete svg {
  display: block;
}
.duty-hint {
  margin: -4px 0 0;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.empty-cell {
  color: var(--el-text-color-placeholder);
}
.items-table {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}
@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
