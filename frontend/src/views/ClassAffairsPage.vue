<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  api,
  errorMessage,
  type ClassRole,
  type CourseEntry,
  type DormBed,
  type DormRoom,
  type DutyAssignment,
  type ItemPurchase,
  type Seat,
  type SeatingPlan,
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
const seatingPlans = ref<SeatingPlan[]>([]);
const currentPlanId = ref("");
const seats = ref<Seat[]>([]);
const rooms = ref<DormRoom[]>([]);
const dormBeds = ref<DormBed[]>([]);
const courses = ref<CourseEntry[]>([]);
const calendarToday = ref(new Date());
const semesterSaving = ref(false);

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
const itemForm = reactive({
  name: "",
  spec: "",
  quantity: "",
  purpose: "",
  remark: "",
});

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

const seatDialog = ref(false);
const seatSaving = ref(false);
const seatError = ref("");
const editingSeat = ref<Seat | null>(null);
const seatForm = reactive({ row: "", column: "", student: "", note: "" });
const draggingSeat = ref<Seat | null>(null);
const dragOverKey = ref("");

const bedDialog = ref(false);
const bedSaving = ref(false);
const bedError = ref("");
const editingBed = ref<DormBed | null>(null);
const bedForm = reactive({ room: "", bed_label: "", student: "" });
const roomDialog = ref(false);
const roomSaving = ref(false);
const roomError = ref("");
const editingRoom = ref<DormRoom | null>(null);
const roomForm = reactive({
  room: "", leader: "", housekeeping_leader: "", duty_groups: "",
  duty_a: [] as string[], duty_b: [] as string[], cleaning: [] as string[],
});
const dutyColumns = ["周一", "周二", "周三", "周四", "周五", "请假替补"];
const cleaningColumns = ["室内及走廊地面", "阳台、洗手台和墙面", "厕所及墙面", "走廊扶手和瓷砖", "玻璃窗和花槽", "舍长监督"];
const dutyRows = [{ key: "duty_a", label: "A 组" }, { key: "duty_b", label: "B 组" }] as const;
const leaderFields = [{ key: "leader", label: "宿舍舍长" }, { key: "housekeeping_leader", label: "内务舍长" }] as const;

const courseDialog = ref(false);
const courseSaving = ref(false);
const courseError = ref("");
const editingCourse = ref<CourseEntry | null>(null);
const courseForm = reactive({
  weekday: 1,
  period: "",
  start_time: "",
  end_time: "",
  subject: "",
  teacher: "",
  week_mode: "",
  remark: "",
});

const canWrite = computed(
  () => workspace.isAdmin && !workspace.currentClass?.archived,
);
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

async function fetchAll<T>(path: string) {
  const results: T[] = [];
  let next: string | null = path;
  while (next) {
    const response = await api.get<{ results: T[]; next: string | null }>(next);
    const data: { results: T[]; next: string | null } = response.data;
    results.push(...data.results);
    if (data.next) {
      const parsed: URL = new URL(data.next, window.location.origin);
      next = `${parsed.pathname.replace(/^\/?api\//, "").replace(/^\//, "")}${parsed.search}`;
    } else {
      next = null;
    }
  }
  return results;
}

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

const SEAT_ROWS = [
  { value: "3", label: "第7排" },
  { value: "5", label: "第6排" },
  { value: "6", label: "第5排" },
  { value: "7", label: "第4排" },
  { value: "8", label: "第3排" },
  { value: "9", label: "第2排" },
  { value: "10", label: "第1排" },
  { value: "13", label: "讲台旁" },
];
const SEAT_COLUMNS = ["C", "E", "G", "H", "J", "K", "M", "O"];
const SEAT_CELLS = [
  "E3",
  "G13",
  ...SEAT_ROWS.filter((row) =>
    ["5", "6", "7", "8", "9", "10"].includes(row.value),
  ).flatMap((row) => SEAT_COLUMNS.map((column) => `${column}${row.value}`)),
];
const activePlan = computed(
  () =>
    seatingPlans.value.find((plan) => plan.id === currentPlanId.value) || null,
);
const seatByPosition = computed(() => {
  const map = new Map<string, Seat>();
  for (const seat of seats.value) map.set(`${seat.row}::${seat.column}`, seat);
  return map;
});
const seatRowOptions = computed(() => {
  const known = new Set(SEAT_ROWS.map((row) => row.value));
  const extras = Array.from(new Set(seats.value.map((seat) => seat.row)))
    .filter((row) => !known.has(row))
    .sort((a, b) => {
      const na = Number(a);
      const nb = Number(b);
      if (Number.isFinite(na) && Number.isFinite(nb)) return na - nb;
      return a.localeCompare(b, "zh");
    });
  return [
    ...SEAT_ROWS,
    ...extras.map((value) => ({ value, label: `第${value}排` })),
  ];
});
const seatGrid = computed(() =>
  seatRowOptions.value.map((row) => ({
    ...row,
    cells: SEAT_COLUMNS.map((column) => ({
      column,
      valid: isValidSeatCell(row.value, column),
      seat: seatByPosition.value.get(`${row.value}::${column}`) || null,
    })),
  })),
);
const seatMainRows = computed(() =>
  seatGrid.value.filter((row) => row.value !== "13"),
);
const podiumSeat = computed(() => seatByPosition.value.get("13::G") || null);

function seatColumnLabel(column: string) {
  const index = SEAT_COLUMNS.indexOf(column);
  return index >= 0 ? `第${index + 1}列` : column;
}

function isValidSeatCell(row: string, column: string) {
  return SEAT_CELLS.includes(`${column}${row}`);
}

function seatColumnsForRow(row: string) {
  return SEAT_COLUMNS.filter((column) => isValidSeatCell(row, column));
}

function handleSeatRowChange() {
  const columns = seatColumnsForRow(seatForm.row);
  if (!columns.includes(seatForm.column)) {
    seatForm.column = columns[0] || "";
  }
}

const DORM_BUNK_COLUMNS = [
  {
    key: "left",
    pairs: [
      ["6", "5"],
      ["4", "3"],
      ["2", "1"],
    ],
  },
  {
    key: "right",
    pairs: [
      ["12", "11"],
      ["10", "9"],
      ["8", "7"],
    ],
  },
];
const dormRooms = computed(() => {
  return rooms.value.map((item) => {
    const room = item.room;
    const beds = dormBeds.value.filter((bed) => bed.room === room);
    const findBed = (label: string) =>
      beds.find((bed) => bed.bed_label === label) || null;
    const slots = (label: string) => ({ label, bed: findBed(label) });
    const columns = DORM_BUNK_COLUMNS.map((column) => ({
      key: column.key,
      bunks: column.pairs.map(([upperLabel, lowerLabel]) => ({
        key: `${upperLabel}-${lowerLabel}`,
        upper: slots(upperLabel),
        lower: slots(lowerLabel),
      })),
    }));
    return {
      ...item,
      occupied: beds.filter((bed) => bed.student).length,
      capacity: 12,
      residents: beds.flatMap((bed) => bed.student_detail ? [bed.student_detail] : []),
      columns,
    };
  });
});

const occupiedCount = computed(() => dormBeds.value.filter((bed) => bed.student).length);
const roomResidents = computed(() =>
  dormRooms.value.find((item) => item.id === editingRoom.value?.id)?.residents || [],
);
const availableStudents = computed(() => {
  const taken = new Set(dormBeds.value.filter((bed) => bed.id !== editingBed.value?.id).map((bed) => bed.student));
  return students.value.filter((student) => !taken.has(student.id));
});

function bedPositionLabel(label: string) {
  const number = Number(label);
  if (Number.isFinite(number))
    return `${label}号床（${number % 2 === 0 ? "上" : "下"}）`;
  return `${label}号床`;
}

const COURSE_PERIOD_ORDER = [
  "早读",
  "1",
  "2",
  "3",
  "4",
  "5",
  "6",
  "7",
  "8",
  "晚修1",
  "晚修2",
  "晚修3",
];
const courseWeekdays = computed(() =>
  weekdayOptions.filter((day) => [1, 2, 3, 4, 5].includes(day.value)),
);
const coursePeriods = computed(() => {
  const present = new Set(courses.value.map((course) => course.period));
  const extras = Array.from(present)
    .filter((period) => !COURSE_PERIOD_ORDER.includes(period))
    .sort((a, b) => a.localeCompare(b, "zh"));
  return [
    ...COURSE_PERIOD_ORDER.filter((period) => present.has(period)),
    ...extras,
  ];
});

function courseTime(entry: CourseEntry) {
  return [entry.start_time, entry.end_time].filter(Boolean).join("-");
}

const periodTimes = computed(() => {
  const times = new Map<string, Set<string>>();
  for (const entry of courses.value) {
    if (!courseWeekdays.value.some((day) => day.value === entry.weekday)) continue;
    const row = times.get(entry.period) ?? new Set<string>();
    row.add(courseTime(entry));
    times.set(entry.period, row);
  }
  return Object.fromEntries(Array.from(times, ([period, row]) => [
    period, { labels: [...row].filter(Boolean).sort(), mixed: row.size > 1 },
  ]));
});

function normalizeWeekMode(value: string | undefined | null) {
  const normalized = (value || "").replace(/[\s周]/g, "");
  if (normalized === "单" || normalized === "单数") return "单";
  if (normalized === "双" || normalized === "双数") return "双";
  return "";
}

const weekInfo = computed(() => {
  const start = workspace.currentClass?.semester_start_date;
  if (!start) return null;
  const [year, month, day] = start.split("-").map(Number);
  if (!year || !month || !day) return null;
  const startTime = Date.UTC(year, month - 1, day);
  const today = calendarToday.value;
  const todayTime = Date.UTC(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
  );
  const week = Math.floor((todayTime - startTime) / 86400000 / 7) + 1;
  return {
    week,
    mode: week > 0 ? (week % 2 === 1 ? "单" : "双") : "",
  };
});

const courseWeekLabel = computed(() => {
  const info = weekInfo.value;
  if (!info) return "未设置开学日期";
  if (info.week < 1) return "尚未开学";
  return `第${info.week}周 · ${info.mode}周`;
});

function isCourseActive(course: CourseEntry) {
  const mode = normalizeWeekMode(course.week_mode);
  const currentMode = weekInfo.value?.mode || "";
  return !mode || !currentMode || mode === currentMode;
}

function courseEntries(weekday: number, period: string) {
  return courses.value
    .filter((course) => course.weekday === weekday && course.period === period)
    .sort((a, b) => Number(isCourseActive(b)) - Number(isCourseActive(a)));
}

async function saveSemesterStart(value: string | null) {
  if (!canWrite.value || !workspace.currentClass) return;
  semesterSaving.value = true;
  try {
    await api.patch(`classes/${workspace.currentClass.id}/`, {
      semester_start_date: value || null,
      version: workspace.currentClass.version,
    });
    await workspace.loadClasses();
    calendarToday.value = new Date();
    ElMessage.success(value ? "开学日期已保存" : "已清除开学日期");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  } finally {
    semesterSaving.value = false;
  }
}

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
  const requestedClass = classId.value;
  if (!requestedClass) return;
  const data = await fetchAll<Student>(
    "classes/" + requestedClass + "/students/",
  );
  if (requestedClass === classId.value) students.value = data;
}

let loadGeneration = 0;
let seatGeneration = 0;

async function loadAll() {
  const generation = ++loadGeneration;
  const requestedClass = classId.value;
  roles.value = [];
  items.value = [];
  duties.value = [];
  seatingPlans.value = [];
  rooms.value = [];
  dormBeds.value = [];
  courses.value = [];
  students.value = [];
  seats.value = [];
  currentPlanId.value = "";
  if (!classId.value || !workspace.currentClass) return;
  loading.value = true;
  loadError.value = "";
  try {
    const [rolesList, itemsList, dutiesList, plansList, roomList, bedsList, coursesList] =
      await Promise.all([
        fetchAll<ClassRole>(`classes/${requestedClass}/class-affairs/roles/`),
        workspace.isAdmin ? fetchAll<ItemPurchase>(
          `classes/${requestedClass}/class-affairs/items/`,
        ) : Promise.resolve([] as ItemPurchase[]),
        fetchAll<DutyAssignment>(
          `classes/${requestedClass}/class-affairs/duties/`,
        ),
        fetchAll<SeatingPlan>(
          `classes/${requestedClass}/class-affairs/seating-plans/`,
        ),
        fetchAll<DormRoom>(`classes/${requestedClass}/class-affairs/dorm-rooms/`),
        fetchAll<DormBed>(`classes/${requestedClass}/class-affairs/dorm-beds/`),
        fetchAll<CourseEntry>(
          `classes/${requestedClass}/class-affairs/courses/`,
        ),
      ]);
    if (generation !== loadGeneration || requestedClass !== classId.value)
      return;
    roles.value = rolesList;
    items.value = itemsList;
    duties.value = dutiesList;
    seatingPlans.value = plansList;
    rooms.value = roomList;
    dormBeds.value = bedsList;
    courses.value = coursesList;
    if (!seatingPlans.value.some((plan) => plan.id === currentPlanId.value)) {
      currentPlanId.value = seatingPlans.value[0]?.id || "";
    }
    await Promise.all([loadStudents(), loadSeats()]);
  } catch (error) {
    if (generation === loadGeneration) loadError.value = errorMessage(error);
  } finally {
    if (generation === loadGeneration) loading.value = false;
  }
}

async function loadSeats() {
  const generation = ++seatGeneration;
  const requestedClass = classId.value;
  const requestedPlan = currentPlanId.value;
  seats.value = [];
  if (!requestedClass || !requestedPlan) return;
  const data = await fetchAll<Seat>(
    "classes/" +
      requestedClass +
      "/class-affairs/seating-plans/" +
      requestedPlan +
      "/seats/",
  );
  if (
    generation === seatGeneration &&
    requestedClass === classId.value &&
    requestedPlan === currentPlanId.value
  )
    seats.value = data;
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
    roomDialog.value = false;
    bedDialog.value = false;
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
      await api.delete(
        `classes/${classId.value}/class-affairs/roles/${role.id}/`,
        {
          data: { version: role.version },
        },
      );
    }
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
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
    await api.delete(
      `classes/${classId.value}/class-affairs/items/${item.id}/`,
      {
        data: { version: item.version },
      },
    );
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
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
    await api.delete(
      `classes/${classId.value}/class-affairs/duties/${duty.id}/`,
      {
        data: { version: duty.version },
      },
    );
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Seating */
async function createSeatingPlan() {
  if (!canWrite.value) return;
  try {
    const { value } = await ElMessageBox.prompt(
      "请输入座位表名称",
      "新建座位表",
      {
        confirmButtonText: "创建",
        cancelButtonText: "取消",
        inputPlaceholder: "例如：2026春季座位表",
        inputValidator: (input) =>
          input && input.trim() ? true : "请输入座位表名称",
      },
    );
    const { data } = await api.post<SeatingPlan>(
      `classes/${classId.value}/class-affairs/seating-plans/`,
      { name: value.trim() },
    );
    seatingPlans.value.unshift(data);
    currentPlanId.value = data.id;
    seats.value = [];
    ElMessage.success("座位表已创建");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

function openSeat(seat: Seat | null = null, row = "", column = "") {
  editingSeat.value = seat;
  seatForm.row = seat?.row || row;
  seatForm.column = seat?.column || column;
  seatForm.student = seat?.student || "";
  seatForm.note = seat?.note || "";
  seatError.value = "";
  seatDialog.value = true;
}

async function saveSeat() {
  if (!canWrite.value || !currentPlanId.value) return;
  const row = seatForm.row.trim();
  const column = seatForm.column.trim();
  if (!row || !column) {
    seatError.value = "请选择行和列。";
    return;
  }
  if (!isValidSeatCell(row, column)) {
    seatError.value = "该位置不在原表座位布局内，请重新选择行和列。";
    return;
  }
  seatSaving.value = true;
  seatError.value = "";
  try {
    const base = `classes/${classId.value}/class-affairs/seating-plans/${currentPlanId.value}/seats/`;
    const payload = {
      row,
      column,
      student: seatForm.student || null,
      note: seatForm.note,
    };
    if (editingSeat.value) {
      await api.patch(`${base}${editingSeat.value.id}/`, {
        ...payload,
        version: editingSeat.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    seatDialog.value = false;
    ElMessage.success("座位已保存");
    await loadSeats();
  } catch (error) {
    seatError.value = errorMessage(error);
  } finally {
    seatSaving.value = false;
  }
}

async function removeSeat(seat: Seat) {
  if (!canWrite.value || !currentPlanId.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除${seat.student_detail?.name || "待指定"}的座位？`,
      "删除座位",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${classId.value}/class-affairs/seating-plans/${currentPlanId.value}/seats/${seat.id}/`,
      { data: { version: seat.version } },
    );
    ElMessage.success("已删除");
    await loadSeats();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

function seatPositionKey(row: string, column: string) {
  return `${row}::${column}`;
}

function onSeatDragStart(seat: Seat, event: DragEvent) {
  if (!canWrite.value || !seat.student) return;
  draggingSeat.value = seat;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", seat.id);
  }
}

function onSeatDragOver(row: string, column: string, valid = true) {
  if (!draggingSeat.value || !valid) return;
  dragOverKey.value = seatPositionKey(row, column);
}

function onSeatDragLeave(row: string, column: string) {
  if (dragOverKey.value === seatPositionKey(row, column))
    dragOverKey.value = "";
}

function onSeatDragEnd() {
  draggingSeat.value = null;
  dragOverKey.value = "";
}

async function onSeatDrop(row: string, column: string) {
  const source = draggingSeat.value;
  draggingSeat.value = null;
  dragOverKey.value = "";
  if (
    !source ||
    !source.student ||
    !canWrite.value ||
    !currentPlanId.value ||
    !isValidSeatCell(row, column)
  ) {
    return;
  }
  if (source.row === row && source.column === column) return;

  const target = seatByPosition.value.get(seatPositionKey(row, column)) || null;
  const base = `classes/${classId.value}/class-affairs/seating-plans/${currentPlanId.value}/seats/`;
  try {
    await api.post(base + source.id + "/swap/", {
      row,
      column,
      version: source.version,
      target_version: target?.version ?? null,
    });
    ElMessage.success(target?.student ? "已交换座位" : "已移动座位");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  } finally {
    await loadSeats();
  }
}

/* Dorm rooms and assignments */
function openRoom(room: DormRoom | null = null) {
  editingRoom.value = room;
  roomForm.room = room?.room || "";
  roomForm.leader = room?.leader || "";
  roomForm.housekeeping_leader = room?.housekeeping_leader || "";
  roomForm.duty_groups = room?.duty_groups || "";
  for (const key of ["duty_a", "duty_b", "cleaning"] as const) {
    roomForm[key] = Array.from({ length: 6 }, (_, index) => room?.[key][index] || "");
  }
  roomError.value = "";
  roomDialog.value = true;
}

async function saveRoom() {
  if (!canWrite.value || roomSaving.value) return;
  const room = roomForm.room.trim().toUpperCase();
  if (!room) {
    roomError.value = "请填写宿舍号。";
    return;
  }
  roomSaving.value = true;
  roomError.value = "";
  try {
    const base = `classes/${classId.value}/class-affairs/dorm-rooms/`;
    if (editingRoom.value) {
      await api.patch(`${base}${editingRoom.value.id}/`, {
        ...roomForm, room, leader: roomForm.leader || null,
        housekeeping_leader: roomForm.housekeeping_leader || null,
        version: editingRoom.value.version,
      });
    } else {
      await api.post(base, { room });
    }
    roomDialog.value = false;
    ElMessage.success("宿舍已保存");
    await loadAll();
  } catch (error) {
    roomError.value = errorMessage(error);
  } finally {
    roomSaving.value = false;
  }
}

async function removeRoom(room: DormRoom) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(`确认删除空宿舍 ${room.room} 及其值日和大扫除安排？`, "删除宿舍", { type: "warning" });
    await api.delete(`classes/${classId.value}/class-affairs/dorm-rooms/${room.id}/`, {
      data: { version: room.version },
    });
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close") ElMessage.error(errorMessage(error));
  }
}

function openBed(bed: DormBed | null, room: string, label: string) {
  editingBed.value = bed;
  Object.assign(bedForm, { room, bed_label: label, student: bed?.student || "" });
  bedError.value = "";
  bedDialog.value = true;
}

async function saveBed() {
  if (!canWrite.value || bedSaving.value) return;
  const bed = editingBed.value;
  const student = bedForm.student || null;
  if (student === (bed?.student || null)) {
    bedDialog.value = false;
    return;
  }
  bedSaving.value = true;
  bedError.value = "";
  try {
    const base = `classes/${classId.value}/class-affairs/dorm-beds/`;
    if (bed) {
      await api.patch(`${base}${bed.id}/`, { student, version: bed.version });
    } else {
      await api.post(base, { room: bedForm.room, bed_label: bedForm.bed_label, student });
    }
    bedDialog.value = false;
    ElMessage.success(student ? "床位分配已保存" : "已清空床位");
    await loadAll();
  } catch (error) {
    bedError.value = errorMessage(error);
  } finally {
    bedSaving.value = false;
  }
}

/* Courses */
function openCourse(
  course: CourseEntry | null = null,
  weekday = 1,
  period = "",
) {
  editingCourse.value = course;
  courseForm.weekday = course?.weekday || weekday;
  courseForm.period = course?.period || period;
  courseForm.start_time = course?.start_time || "";
  courseForm.end_time = course?.end_time || "";
  courseForm.subject = course?.subject || "";
  courseForm.teacher = course?.teacher || "";
  courseForm.week_mode = normalizeWeekMode(course?.week_mode);
  courseForm.remark = course?.remark || "";
  courseError.value = "";
  courseDialog.value = true;
}

async function saveCourse() {
  if (!canWrite.value) return;
  const period = courseForm.period.trim();
  if (!period) {
    courseError.value = "请填写节次/时段。";
    return;
  }
  courseSaving.value = true;
  courseError.value = "";
  try {
    const base = `classes/${classId.value}/class-affairs/courses/`;
    const payload = {
      weekday: courseForm.weekday,
      period,
      start_time: courseForm.start_time,
      end_time: courseForm.end_time,
      subject: courseForm.subject,
      teacher: courseForm.teacher,
      week_mode: courseForm.week_mode,
      remark: courseForm.remark,
    };
    if (editingCourse.value) {
      await api.patch(`${base}${editingCourse.value.id}/`, {
        ...payload,
        version: editingCourse.value.version,
      });
    } else {
      await api.post(base, payload);
    }
    courseDialog.value = false;
    ElMessage.success("课程已保存");
    await loadAll();
  } catch (error) {
    courseError.value = errorMessage(error);
  } finally {
    courseSaving.value = false;
  }
}

async function removeCourse(course: CourseEntry) {
  if (!canWrite.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除${course.period}的“${course.subject || "课程"}”？`,
      "删除课程",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(
      `classes/${classId.value}/class-affairs/courses/${course.id}/`,
      {
        data: { version: course.version },
      },
    );
    ElMessage.success("已删除");
    await loadAll();
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

function exportSheet(sheet: string) {
  const anchor = document.createElement("a");
  anchor.href = `/api/classes/${classId.value}/class-affairs/exports/${encodeURIComponent(sheet)}/`;
  if (sheet === "座位表x3" && currentPlanId.value)
    anchor.href += `?plan_id=${encodeURIComponent(currentPlanId.value)}`;
  anchor.click();
}
</script>

<template>
  <section v-loading="loading">
    <div class="page-heading">
      <div>
        <h1>班务管理</h1>
        <p class="page-description">{{ workspace.isAdmin ? '维护班干部、物品购置、值日排班、座位表、宿舍床位和课程表，并按原表导出。' : '查看班干部、值日排班、座位表、宿舍和课程安排，并按原表导出。' }}</p>
      </div>
      <div class="heading-actions">
        <el-button :disabled="!classId" @click="exportSheet('班干部')">导出班干部表</el-button>
        <el-button v-if="workspace.isAdmin" :disabled="!classId" @click="exportSheet('物品购置')">导出物品清单</el-button>
        <el-button :disabled="!classId" @click="exportSheet('值日表x2')">导出值日表</el-button>
        <el-button :disabled="!classId" @click="exportSheet('清洁考勤')">导出清洁考勤</el-button>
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
      <button v-if="workspace.isAdmin" class="summary-card" type="button" @click="activeTab = 'items'">
        <span class="summary-num">{{ items.length }}</span>
        <span class="summary-label">物品购置</span>
        <span class="summary-hint">物品、规格、数量、用途</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'duties'">
        <span class="summary-num">{{ duties.length }}</span>
        <span class="summary-label">值日排班</span>
        <span class="summary-hint">按星期 × 清洁任务</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'seats'">
        <span class="summary-num">{{ seats.length }}</span>
        <span class="summary-label">座位表</span>
        <span class="summary-hint">{{ activePlan?.name || "尚未创建座位表" }}</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'dorms'">
        <span class="summary-num">{{ occupiedCount }}</span>
        <span class="summary-label">宿舍床位</span>
        <span class="summary-hint">{{ dormRooms.length }} 个房间</span>
      </button>
      <button class="summary-card" type="button" @click="activeTab = 'courses'">
        <span class="summary-num">{{ courses.length }}</span>
        <span class="summary-label">课程表</span>
        <span class="summary-hint">按星期 × 节次</span>
      </button>
    </div>

    <el-tabs v-model="activeTab">
      <el-tab-pane :label="`班干部（${rolePositionGroups.length}）`" name="roles">
        <div class="section-head">
          <span>班委、科代表、组长、舍长等岗位</span>
          <el-button v-if="workspace.isAdmin" type="primary" :disabled="!canWrite" @click="openRole()">新增岗位</el-button>
        </div>
        <el-empty v-if="!roles.length" description="暂无班干部" />
        <div v-else class="role-groups">
          <p v-if="canWrite" class="duty-hint">双击岗位卡片可编辑；鼠标悬停时显示右上角删除图标。</p>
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

      <el-tab-pane v-if="workspace.isAdmin" :label="`物品购置（${items.length}）`" name="items">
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
          <el-button v-if="workspace.isAdmin" type="primary" :disabled="!canWrite" @click="openDuty()">新增排班</el-button>
        </div>
        <el-empty v-if="!duties.length" description="暂无值日排班" />
        <div v-else class="duty-sections">
          <p v-if="canWrite" class="duty-hint">双击姓名可编辑；鼠标悬停时显示删除按钮。</p>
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

      <el-tab-pane :label="`座位表（${seats.length}）`" name="seats">
        <div class="section-head">
          <div class="seat-toolbar">
            <span>按原表行列查看座位</span>
            <el-select
              v-if="seatingPlans.length"
              v-model="currentPlanId"
              size="small"
              style="width: 200px"
              aria-label="选择座位表"
              @change="loadSeats"
            >
              <el-option
                v-for="plan in seatingPlans"
                :key="plan.id"
                :label="`${plan.name}（${plan.seat_count}座）`"
                :value="plan.id"
              />
            </el-select>
          </div>
          <div class="inline-actions">
            <el-button :disabled="!currentPlanId" @click="exportSheet('座位表x3')">导出座位表</el-button>
            <el-button
              v-if="workspace.isAdmin && !seatingPlans.length"
              type="primary"
              :disabled="!canWrite"
              @click="createSeatingPlan"
            >新建座位表</el-button>
          </div>
        </div>
        <el-empty v-if="!currentPlanId" description="暂无座位表" />
        <template v-else>
          <p v-if="canWrite" class="duty-hint">拖拽学生座位可交换；双击编辑；鼠标悬停显示右上角删除图标；点击空位可添加座位。</p>
          <div class="seat-scroll">
            <div class="seat-door-strip top">
              <span class="seat-door-side">阳台后门</span>
              <span class="seat-door-main">后门</span>
            </div>
            <table class="seat-grid" aria-label="座位表">
              <thead>
                <tr>
                  <th class="seat-axis">排 / 列</th>
                  <th v-for="column in SEAT_COLUMNS" :key="column">{{ seatColumnLabel(column) }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in seatMainRows" :key="row.value">
                  <th class="seat-axis">{{ row.label }}</th>
                  <td
                    v-for="cell in row.cells"
                    :key="cell.column"
                    class="seat-cell"
                    :data-seat-position="`${row.value}:${cell.column}`"
                    :class="{
                      'seat-gap': !cell.valid,
                      'seat-drop-hover': dragOverKey === seatPositionKey(row.value, cell.column),
                    }"
                    @dragover.prevent="onSeatDragOver(row.value, cell.column, cell.valid)"
                    @dragleave="onSeatDragLeave(row.value, cell.column)"
                    @drop.prevent.stop="onSeatDrop(row.value, cell.column)"
                  >
                    <template v-if="cell.valid">
                      <div
                        v-if="cell.seat"
                        class="seat-card"
                        :class="{
                          'seat-draggable': canWrite && Boolean(cell.seat.student),
                          'seat-dragging': draggingSeat?.id === cell.seat.id,
                        }"
                        :draggable="canWrite && Boolean(cell.seat.student)"
                        :tabindex="canWrite ? 0 : -1"
                        :title="canWrite ? '拖拽换位；双击编辑；悬停显示删除' : ''"
                        @dblclick="canWrite && openSeat(cell.seat)"
                        @keydown.enter="canWrite && openSeat(cell.seat)"
                        @dragstart="onSeatDragStart(cell.seat, $event)"
                        @dragend="onSeatDragEnd"
                      >
                        <button
                          v-if="canWrite"
                          type="button"
                          class="icon-delete seat-delete"
                          title="删除"
                          aria-label="删除"
                          @click.stop="removeSeat(cell.seat)"
                          @dblclick.stop
                        >
                          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <path d="M3 6h18" /><path d="M8 6V4h8v2" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" />
                          </svg>
                        </button>
                        <span class="seat-name" :class="{ unassigned: !cell.seat.student_detail }">{{ cell.seat.student_detail?.name || "待指定" }}</span>
                        <span v-if="cell.seat.note" class="seat-note">{{ cell.seat.note }}</span>
                      </div>
                      <button
                        v-else-if="canWrite"
                        type="button"
                        class="seat-empty"
                        title="添加座位"
                        @click="openSeat(null, row.value, cell.column)"
                      >＋</button>
                      <span v-else class="empty-cell">—</span>
                    </template>
                    <span v-else-if="row.value === '3' && cell.column === 'C'" class="seat-feature">空调</span>
                  </td>
                </tr>
                <tr class="seat-podium-row">
                  <th class="seat-axis">讲台旁</th>
                  <td class="seat-cell seat-gap"></td>
                  <td class="seat-cell seat-gap"></td>
                  <td
                    class="seat-cell"
                    data-seat-position="13:G"
                    :class="{ 'seat-drop-hover': dragOverKey === '13::G' }"
                    @dragover.prevent="onSeatDragOver('13', 'G', true)"
                    @dragleave="onSeatDragLeave('13', 'G')"
                    @drop.prevent.stop="onSeatDrop('13', 'G')"
                  >
                    <div
                      v-if="podiumSeat"
                      class="seat-card"
                      :class="{
                        'seat-draggable': canWrite && Boolean(podiumSeat.student),
                        'seat-dragging': draggingSeat?.id === podiumSeat.id,
                      }"
                      :draggable="canWrite && Boolean(podiumSeat.student)"
                      :tabindex="canWrite ? 0 : -1"
                      :title="canWrite ? '拖拽换位；双击编辑；悬停显示删除' : ''"
                      @dblclick="canWrite && openSeat(podiumSeat)"
                      @keydown.enter="canWrite && openSeat(podiumSeat)"
                      @dragstart="onSeatDragStart(podiumSeat, $event)"
                      @dragend="onSeatDragEnd"
                    >
                      <button
                        v-if="canWrite"
                        type="button"
                        class="icon-delete seat-delete"
                        title="删除"
                        aria-label="删除"
                        @click.stop="removeSeat(podiumSeat)"
                        @dblclick.stop
                      >
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                          <path d="M3 6h18" /><path d="M8 6V4h8v2" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" />
                        </svg>
                      </button>
                      <span class="seat-name" :class="{ unassigned: !podiumSeat.student_detail }">{{ podiumSeat.student_detail?.name || "待指定" }}</span>
                      <span v-if="podiumSeat.note" class="seat-note">{{ podiumSeat.note }}</span>
                    </div>
                    <button
                      v-else-if="canWrite"
                      type="button"
                      class="seat-empty"
                      title="添加座位"
                      @click="openSeat(null, '13', 'G')"
                    >＋</button>
                    <span v-else class="empty-cell">—</span>
                  </td>
                  <td colspan="3" class="seat-podium"><span>讲台</span></td>
                  <td class="seat-cell seat-gap"></td>
                  <td class="seat-cell seat-gap"></td>
                </tr>
                <tr class="seat-door-tr">
                  <td colspan="9">
                    <div class="seat-door-strip bottom">
                      <span class="seat-door-side">阳台前门</span>
                      <span class="seat-door-main">前门</span>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </el-tab-pane>

      <el-tab-pane :label="`宿舍床位（${occupiedCount}）`" name="dorms">
        <div class="section-head">
          <span>{{ canWrite ? '点击床位分配或更换学生，清空选择即可退宿。' : '查看床位、入住学生、舍长和值日安排。' }}</span>
          <el-button v-if="workspace.isAdmin" type="primary" :disabled="!canWrite" @click="openRoom()">新增宿舍</el-button>
        </div>
        <el-empty v-if="!dormRooms.length" description="暂无宿舍" />
        <div v-else class="dorm-rooms">
          <section v-for="room in dormRooms" :key="room.id" class="dorm-room">
            <div class="dorm-board">
              <div class="dorm-board-head">
                <div class="dorm-board-title">
                  <h3>
                    <span class="dorm-room-badge">{{ room.room }}</span>
                    <span class="dorm-board-meta">{{ workspace.currentClass?.name }}</span>
                    <span class="dorm-occupancy">{{ room.occupied }} 人 / {{ room.capacity }} 床</span>
                  </h3>
                </div>
                <div class="inline-actions">
                  <el-button v-if="canWrite && !room.occupied" type="danger" text @click="removeRoom(room)">删除宿舍</el-button>
                  <el-button @click="exportSheet(room.room + '宿舍')">导出 {{ room.room }}</el-button>
                  <el-button v-if="canWrite" type="primary" plain @click="openRoom(room)">编辑宿舍安排</el-button>
                </div>
              </div>
              <div class="dorm-leaders">
                <span v-for="field in leaderFields" :key="field.key">
                  {{ field.label }}：{{ students.find((person) => person.id === room[field.key])?.name || "待指定" }}
                </span>
                <span>值日组：{{ room.duty_groups || "待安排" }}</span>
              </div>
              <div class="dorm-bunk-layout">
                <div v-for="column in room.columns" :key="column.key" class="dorm-bunk-column">
                  <div v-for="bunk in column.bunks" :key="bunk.key" class="dorm-bunk">
                    <div
                      v-for="slot in [bunk.upper, bunk.lower]"
                      :key="slot.label"
                      class="dorm-bunk-row"
                      :class="{ 'dorm-bunk-upper': slot === bunk.upper, 'dorm-bunk-empty': !slot.bed?.student }"
                    >
                      <div class="dorm-bed-label">{{ bedPositionLabel(slot.label) }}</div>
                      <div class="dorm-bed-slot">
                        <button
                          type="button"
                          :class="slot.bed?.student ? 'bed-card' : 'bed-empty'"
                          :disabled="!canWrite"
                          :aria-label="room.room + ' ' + bedPositionLabel(slot.label) + ' ' + (slot.bed?.student_detail?.name || '空床')"
                          @click="openBed(slot.bed, room.room, slot.label)"
                        >
                          <span v-if="slot.bed?.student_detail" class="bed-person">{{ slot.bed.student_detail.name }}</span>
                          <span v-else>{{ canWrite ? '＋ 选择学生' : '空床' }}</span>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              <div class="dorm-door">门口</div>
              <h4 class="schedule-heading">日常值日安排</h4>
              <div class="schedule-scroll">
                <table class="room-schedule" :aria-label="room.room + '值日安排'">
                  <thead><tr><th>值日组</th><th v-for="day in dutyColumns" :key="day">{{ day }}</th></tr></thead>
                  <tbody>
                    <tr v-for="row in dutyRows" :key="row.key">
                      <th scope="row">{{ row.label }}</th>
                      <td v-for="(_, index) in dutyColumns" :key="index">{{ room[row.key][index] || '—' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <h4 class="schedule-heading">大扫除安排</h4>
              <dl class="cleaning-grid">
                <div v-for="(task, index) in cleaningColumns" :key="task">
                  <dt>{{ task }}</dt><dd>{{ room.cleaning[index] || '待安排' }}</dd>
                </div>
              </dl>
            </div>
          </section>
        </div>
      </el-tab-pane>

      <el-tab-pane :label="`课程表（${courses.length}）`" name="courses">
        <div class="section-head">
          <div class="course-heading">
            <span>按星期 × 节次查看课程与教师</span>
            <span class="course-week-pill" :class="{ 'course-week-off': !weekInfo || weekInfo.week < 1 }">{{ courseWeekLabel }}</span>
            <span class="course-start-label">开学日期</span>
            <el-date-picker
              v-if="workspace.isAdmin"
              :model-value="workspace.currentClass?.semester_start_date || ''"
              type="date"
              size="small"
              value-format="YYYY-MM-DD"
              placeholder="设置第1周开学日期"
              :disabled="!canWrite || semesterSaving"
              @change="saveSemesterStart"
            />
            <span v-else>{{ workspace.currentClass?.semester_start_date || '未设置' }}</span>
          </div>
          <div class="inline-actions">
            <el-button :disabled="!courses.length" @click="exportSheet('课程表X1')">导出课程表</el-button>
            <el-button v-if="workspace.isAdmin" type="primary" :disabled="!canWrite" @click="openCourse()">新增课程</el-button>
          </div>
        </div>
        <el-empty v-if="!courses.length" description="暂无课程表" />
        <template v-else>
          <p class="duty-hint">单周 / 双周从开学第 1 周起算。<template v-if="canWrite">双击课程格可编辑；鼠标悬停显示右上角删除图标；点击空格可添加课程。</template></p>
          <div class="course-matrix-wrap">
            <table class="course-matrix" aria-label="课程表">
              <thead>
                <tr>
                  <th class="course-period">上课时间</th>
                  <th v-for="day in courseWeekdays" :key="day.value">{{ day.label }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="period in coursePeriods" :key="period">
                  <th scope="row" class="course-period">
                    <span>{{ period }}</span>
                    <span v-for="time in periodTimes[period]?.labels" :key="time" class="period-time">{{ time }}</span>
                    <span v-if="!periodTimes[period]?.labels.length" class="period-time">时间待定</span>
                  </th>
                  <td v-for="day in courseWeekdays" :key="day.value">
                    <template v-if="courseEntries(day.value, period).length">
                      <div
                        v-for="entry in courseEntries(day.value, period)"
                        :key="entry.id"
                        class="course-entry"
                        :class="{ 'course-entry-off': !isCourseActive(entry) }"
                        :tabindex="canWrite ? 0 : -1"
                        :title="canWrite ? (isCourseActive(entry) ? '双击编辑；悬停显示删除' : '本周不上 · 双击编辑') : ''"
                        @dblclick="canWrite && openCourse(entry)"
                        @keydown.enter="canWrite && openCourse(entry)"
                      >
                        <button
                          v-if="canWrite"
                          type="button"
                          class="icon-delete course-delete"
                          title="删除"
                          aria-label="删除"
                          @click.stop="removeCourse(entry)"
                          @dblclick.stop
                        >
                          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <path d="M3 6h18" /><path d="M8 6V4h8v2" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" />
                          </svg>
                        </button>
                        <div class="course-subject">
                          {{ entry.subject || "—" }}
                          <span v-if="normalizeWeekMode(entry.week_mode)" class="course-week-tag">{{ normalizeWeekMode(entry.week_mode) === "单" ? "单周" : "双周" }}</span>
                        </div>
                        <div v-if="periodTimes[period]?.mixed" class="course-meta">{{ courseTime(entry) || "时间待定" }}</div>
                        <div v-if="entry.teacher" class="course-meta">{{ entry.teacher }}</div>
                        <div v-if="!isCourseActive(entry)" class="course-off-note">本周不上</div>
                        <div v-if="entry.remark" class="course-meta">{{ entry.remark }}</div>
                      </div>
                    </template>
                    <button
                      v-else-if="canWrite"
                      type="button"
                      class="course-empty"
                      title="添加课程"
                      @click="openCourse(null, day.value, period)"
                    >＋</button>
                    <span v-else class="empty-cell">—</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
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

    <el-dialog v-model="seatDialog" :title="editingSeat ? '编辑座位' : '新增座位'" width="520px">
      <el-alert v-if="seatError" :title="seatError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <div class="form-row-2">
          <el-form-item label="排">
            <el-select v-model="seatForm.row" @change="handleSeatRowChange">
              <el-option v-for="row in seatRowOptions" :key="row.value" :label="row.label" :value="row.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="列">
            <el-select v-model="seatForm.column">
              <el-option v-for="column in seatColumnsForRow(seatForm.row)" :key="column" :label="seatColumnLabel(column)" :value="column" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="学生">
          <el-select id="seat-student" v-model="seatForm.student" clearable filterable placeholder="留空为待指定">
            <el-option v-for="student in students" :key="student.id" :label="studentLabel(student)" :value="student.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="seatForm.note" /></el-form-item>
      </el-form>
      <template #footer><el-button :disabled="seatSaving" @click="seatDialog = false">取消</el-button><el-button type="primary" :loading="seatSaving" @click="saveSeat">保存</el-button></template>
    </el-dialog>

    <el-dialog v-model="roomDialog" :title="editingRoom ? '编辑宿舍安排' : '新增宿舍'" :width="editingRoom ? 'min(820px, 95vw)' : 'min(420px, 95vw)'" top="6vh">
      <el-alert v-if="roomError" :title="roomError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top" @submit.prevent="saveRoom">
        <el-form-item label="宿舍号">
          <el-input id="room-number" v-model="roomForm.room" maxlength="40" placeholder="例如 D507" />
        </el-form-item>
        <p v-if="!editingRoom">创建后将显示 12 个固定床位，点击床位即可选择学生。</p>
        <template v-else>
          <div class="form-row-2">
            <el-form-item v-for="field in leaderFields" :key="field.key" :label="field.label">
              <el-select v-model="roomForm[field.key]" clearable filterable :disabled="!students.length" :placeholder="students.length ? '选择本班学生' : '请先维护班级花名册'">
                <el-option v-for="person in students" :key="person.id" :label="person.name + '（' + person.student_number + '）'" :value="person.id" />
              </el-select>
            </el-form-item>
          </div>
          <el-form-item label="值日组">
            <el-input v-model="roomForm.duty_groups" maxlength="600" placeholder="例如 A 组负责室内和走廊，B 组负责阳台和厕所" />
          </el-form-item>
          <h4 class="schedule-heading">日常值日安排</h4>
          <datalist id="room-residents">
            <option v-for="person in roomResidents" :key="person.id" :value="person.name" />
          </datalist>
          <div class="schedule-scroll">
            <table class="room-schedule" aria-label="编辑值日安排">
              <thead><tr><th>值日组</th><th v-for="day in dutyColumns" :key="day">{{ day }}</th></tr></thead>
              <tbody>
                <tr v-for="row in dutyRows" :key="row.key">
                  <th scope="row">{{ row.label }}</th>
                  <td v-for="(day, index) in dutyColumns" :key="day">
                    <el-input v-model="roomForm[row.key][index]" :aria-label="row.label + day" list="room-residents" maxlength="80" placeholder="待安排" />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <h4 class="schedule-heading">大扫除安排</h4>
          <div class="cleaning-grid">
            <el-form-item v-for="(task, index) in cleaningColumns" :key="task" :label="task">
              <el-input v-model="roomForm.cleaning[index]" list="room-residents" maxlength="80" placeholder="姓名或轮值安排" />
            </el-form-item>
          </div>
        </template>
      </el-form>
      <template #footer>
        <el-button :disabled="roomSaving" @click="roomDialog = false">取消</el-button>
        <el-button type="primary" :loading="roomSaving" @click="saveRoom">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="bedDialog" :title="bedForm.room + ' · ' + bedPositionLabel(bedForm.bed_label)" width="min(420px, 95vw)">
      <el-alert v-if="bedError" :title="bedError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <el-form-item label="学生">
          <el-select id="bed-student" v-model="bedForm.student" clearable filterable placeholder="选择学生，留空即为空床">
            <el-option v-for="student in availableStudents" :key="student.id" :label="studentLabel(student)" :value="student.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button v-if="editingBed?.student" type="danger" text @click="bedForm.student = ''">清空选择</el-button>
        <el-button :disabled="bedSaving" @click="bedDialog = false">取消</el-button>
        <el-button type="primary" :loading="bedSaving" @click="saveBed">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="courseDialog" :title="editingCourse ? '编辑课程' : '新增课程'" width="560px">
      <el-alert v-if="courseError" :title="courseError" type="error" :closable="false" show-icon class="dialog-error" />
      <el-form label-position="top">
        <div class="form-row-2">
          <el-form-item label="星期">
            <el-select v-model="courseForm.weekday">
              <el-option v-for="day in courseWeekdays" :key="day.value" :label="day.label" :value="day.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="节次 / 时段">
            <el-select id="course-period" v-model="courseForm.period" filterable allow-create default-first-option>
              <el-option v-for="period in COURSE_PERIOD_ORDER" :key="period" :label="period" :value="period" />
            </el-select>
          </el-form-item>
        </div>
        <div class="form-row-2">
          <el-form-item label="开始时间"><el-input v-model="courseForm.start_time" placeholder="例如 08:00" /></el-form-item>
          <el-form-item label="结束时间"><el-input v-model="courseForm.end_time" placeholder="例如 08:45" /></el-form-item>
        </div>
        <el-form-item label="课程 / 活动"><el-input id="course-subject" v-model="courseForm.subject" /></el-form-item>
        <el-form-item label="教师"><el-input v-model="courseForm.teacher" /></el-form-item>
        <el-form-item label="单双周">
          <el-select v-model="courseForm.week_mode">
            <el-option label="每周" value="" />
            <el-option label="单周" value="单" />
            <el-option label="双周" value="双" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注"><el-input v-model="courseForm.remark" /></el-form-item>
      </el-form>
      <template #footer><el-button :disabled="courseSaving" @click="courseDialog = false">取消</el-button><el-button type="primary" :loading="courseSaving" @click="saveCourse">保存</el-button></template>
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
.inline-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.seat-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.form-row-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.seat-scroll {
  overflow-x: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}
.seat-door-strip {
  display: grid;
  grid-template-columns: 86px repeat(8, minmax(0, 1fr));
  align-items: stretch;
  width: 100%;
  min-width: 860px;
  background: #fbf7ef;
}
.seat-door-strip.top {
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.seat-door-side {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 5px 4px;
  border-right: 1px solid var(--el-border-color-lighter);
  color: #9a7a47;
  font-size: 11px;
  line-height: 1.3;
  text-align: center;
}
.seat-door-main {
  display: flex;
  grid-column: 2 / -1;
  align-items: center;
  justify-content: center;
  padding: 5px 10px;
  color: #9a7a47;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.22em;
}
.seat-door-tr td {
  padding: 0;
  border-right: 0;
  background: transparent;
}
.seat-grid {
  width: 100%;
  min-width: 860px;
  border-collapse: collapse;
  table-layout: fixed;
  background: var(--el-bg-color);
}
.seat-grid th,
.seat-grid td {
  padding: 6px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  border-right: 1px solid var(--el-border-color-lighter);
  vertical-align: middle;
}
.seat-grid tr:last-child th,
.seat-grid tr:last-child td {
  border-bottom: 0;
}
.seat-grid th:last-child,
.seat-grid td:last-child {
  border-right: 0;
}
.seat-grid thead th {
  background: var(--el-fill-color-light);
  color: var(--el-text-color-regular);
  font-size: 13px;
  font-weight: 600;
  text-align: center;
}
.seat-grid .seat-axis {
  width: 86px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-regular);
  font-size: 13px;
  font-weight: 600;
  text-align: center;
}
.seat-cell {
  height: 68px;
  text-align: center;
}
.seat-cell.seat-gap {
  background: transparent;
}
.seat-cell.seat-drop-hover {
  background: var(--el-color-primary-light-9);
  box-shadow: inset 0 0 0 2px var(--el-color-primary-light-5);
}
.seat-feature {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 40px;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  letter-spacing: 0.08em;
}
.seat-podium-row td {
  height: 66px;
  vertical-align: middle;
}
.seat-podium {
  background: #f6f1e7 !important;
  color: #9a7a47 !important;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.3em;
  text-align: center !important;
}
.seat-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 54px;
  padding: 6px 20px;
  border-radius: 6px;
  background: var(--el-color-primary-light-9);
  cursor: pointer;
  outline: none;
  user-select: none;
}
.seat-card:hover {
  background: var(--el-color-primary-light-8);
}
.seat-card:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.seat-card.seat-draggable {
  cursor: grab;
}
.seat-card.seat-draggable:active {
  cursor: grabbing;
}
.seat-card.seat-dragging {
  opacity: 0.38;
}
.seat-name {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  word-break: break-all;
}
.seat-name.unassigned {
  color: var(--el-text-color-placeholder);
  font-weight: normal;
}
.seat-note {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.seat-empty,
.course-empty {
  width: 100%;
  min-height: 52px;
  border: 1px dashed var(--el-border-color);
  border-radius: 6px;
  background: transparent;
  color: var(--el-text-color-placeholder);
  cursor: pointer;
  font-size: 18px;
}
.seat-empty:hover,
.course-empty:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
.icon-delete {
  position: absolute;
  top: 3px;
  right: 3px;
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
.seat-card:hover .icon-delete,
.seat-card:focus-within .icon-delete,
.course-entry:hover .icon-delete,
.course-entry:focus-within .icon-delete {
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.icon-delete:hover {
  background: var(--el-color-danger-light-9);
}
.icon-delete:focus-visible {
  outline: 2px solid var(--el-color-danger);
  outline-offset: 1px;
  opacity: 1;
  visibility: visible;
  pointer-events: auto;
}
.icon-delete svg {
  display: block;
}
.dorm-rooms {
  display: flex;
  flex-direction: column;
  gap: 22px;
}
.dorm-room {
  min-width: 0;
}
.dorm-board {
  padding: 20px 24px 18px;
  border: 1px solid #e6ece7;
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 8px 26px rgba(39, 66, 52, 0.035);
}
.dorm-board-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}
.dorm-board-title {
  min-width: 0;
}
.dorm-board-title h3 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 19px;
  font-weight: 650;
}
.dorm-room-badge {
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-size: 14px;
  font-weight: 600;
}
.dorm-board-meta {
  color: #75817a;
  font-size: 12.5px;
  font-weight: 400;
}
.dorm-occupancy {
  flex: 0 0 auto;
  padding-top: 4px;
  color: #75817a;
  font-size: 12px;
  white-space: nowrap;
}
.dorm-leaders {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 20px;
  margin-top: 14px;
  overflow-wrap: anywhere;
  color: var(--el-text-color-regular);
  font-size: 14px;
}
.schedule-heading {
  margin: 20px 0 10px;
  font-size: 14px;
}
.schedule-scroll { overflow-x: auto; }
.room-schedule {
  width: 100%;
  min-width: 630px;
  table-layout: fixed;
  border-collapse: collapse;
  text-align: center;
  font-size: 13px;
}
.room-schedule :is(th, td) {
  border: 1px solid var(--el-border-color-lighter);
  padding: 8px 4px;
  overflow-wrap: anywhere;
}
.room-schedule th {
  background: var(--el-fill-color-light);
  font-weight: 500;
}
.room-schedule th:first-child { width: 68px; }
.cleaning-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 175px), 1fr));
  gap: 10px;
  margin: 0;
}
.cleaning-grid > div {
  padding: 10px 12px;
  background: var(--el-fill-color-light);
  border-radius: 6px;
  overflow-wrap: anywhere;
}
.cleaning-grid dt { color: var(--el-text-color-secondary); font-size: 12px; }
.cleaning-grid dd { margin: 6px 0 0; font-size: 14px; }
.dorm-bunk-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 26px;
  margin-top: 16px;
}
.dorm-bunk-column {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.dorm-bunk {
  overflow: hidden;
  border: 1px solid #dfe7e2;
  border-radius: 10px;
  background: #fff;
}
.dorm-bunk-row {
  display: grid;
  grid-template-columns: 112px minmax(0, 1fr);
  min-height: 56px;
  border-bottom: 1px solid #edf0ee;
}
.dorm-bunk-row:last-child {
  border-bottom: 0;
}
.dorm-bunk-upper {
  background: #f7faf8;
}
.dorm-bed-label {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 6px 8px;
  border-right: 1px solid #edf0ee;
  background: #f4f8f5;
  color: #65756b;
  font-size: 12px;
  text-align: center;
}
.dorm-bed-slot {
  display: flex;
  align-items: center;
  min-width: 0;
  padding: 4px 6px;
}
.bed-card {
  border: 0;
  background: var(--el-color-primary-light-9);
  color: var(--el-text-color-primary);
  justify-content: center;
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 46px;
  padding: 6px 10px;
  border-radius: 6px;
  cursor: pointer;
}
.bed-card:hover {
  background: var(--el-color-primary-light-8);
}
.bed-card:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.bed-person {
  font-size: 14px;
  font-weight: 600;
  word-break: break-all;
}
.bed-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 46px;
  border: 1px dashed #d8e2dc;
  border-radius: 6px;
  background: transparent;
  color: #9aa8a0;
  cursor: pointer;
  font-size: 12px;
}
.bed-empty:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
.dorm-door {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 112px;
  margin-top: 12px;
  padding: 5px 10px;
  border: 1px dashed #d8c9a1;
  border-radius: 6px;
  background: #fbf7ef;
  color: #9a7a47;
  font-size: 12px;
  letter-spacing: 0.2em;
}
@media (max-width: 760px) {
  .dorm-bunk-layout {
    grid-template-columns: 1fr;
    gap: 14px;
  }
  .dorm-board {
    padding: 16px 14px;
  }
  .dorm-board-head {
    flex-direction: column;
    gap: 4px;
  }
  .dorm-occupancy {
    padding-top: 0;
  }
}
.course-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  min-width: 0;
}
.course-heading :deep(.el-date-editor.el-input) {
  width: 152px;
}
.course-week-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.course-week-pill.course-week-off {
  background: var(--el-fill-color-light);
  color: var(--el-text-color-secondary);
  font-weight: 500;
}
.course-week-tag {
  display: inline-block;
  margin-left: 5px;
  padding: 0 5px;
  border-radius: 6px;
  background: rgba(43, 113, 95, 0.1);
  color: #2b715f;
  font-size: 10px;
  font-weight: 500;
  line-height: 1.5;
  vertical-align: 1px;
}
.course-entry.course-entry-off {
  border: 1px dashed #e1e8e3;
  background: transparent;
}
.course-entry.course-entry-off:hover {
  background: #f8faf8;
}
.course-entry-off .course-subject {
  color: #7f9188;
  font-weight: 500;
}
.course-entry-off .course-meta {
  opacity: 0.72;
}
.course-off-note {
  margin-top: 2px;
  color: #a5765a;
  font-size: 11px;
}
.course-start-label {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.course-matrix-wrap {
  overflow-x: auto;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
}
.course-matrix {
  width: 100%;
  min-width: 900px;
  border-collapse: collapse;
  table-layout: fixed;
  background: var(--el-bg-color);
}
.course-matrix th,
.course-matrix td {
  padding: 7px 8px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  border-right: 1px solid var(--el-border-color-lighter);
  vertical-align: top;
  text-align: left;
}
.course-matrix thead th {
  background: var(--el-fill-color-light);
  color: var(--el-text-color-regular);
  font-size: 13px;
  font-weight: 600;
  text-align: center;
}
.course-matrix tbody tr:last-child th,
.course-matrix tbody tr:last-child td {
  border-bottom: 0;
}
.course-matrix th:last-child,
.course-matrix td:last-child {
  border-right: 0;
}
.period-time {
  display: block;
  margin-top: 4px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  font-size: 12px;
}
.course-matrix .course-period {
  width: 116px;
  position: sticky;
  left: 0;
  z-index: 1;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-regular);
  font-size: 13px;
  font-weight: 600;
  text-align: center;
  vertical-align: middle;
}
.course-entry {
  position: relative;
  margin-bottom: 4px;
  padding: 6px 22px 6px 8px;
  border-radius: 6px;
  background: var(--el-color-primary-light-9);
  cursor: pointer;
  outline: none;
  user-select: none;
}
.course-entry:last-child {
  margin-bottom: 0;
}
.course-entry:hover {
  background: var(--el-color-primary-light-8);
}
.course-entry:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 1px;
}
.course-subject {
  font-size: 13px;
  font-weight: 600;
  word-break: break-all;
}
.course-meta {
  margin-top: 2px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
  word-break: break-all;
}
.course-matrix .course-empty {
  min-height: 36px;
  font-size: 16px;
}
@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
