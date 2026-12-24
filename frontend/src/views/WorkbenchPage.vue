<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { api, errorMessage, type CourseEntry, type DutyAssignment, type EventTodo, type TodoOverviewResponse } from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const router = useRouter();
const now = ref(new Date());
const loading = ref(false);
const loadError = ref("");
const initialized = ref(false);
const courses = ref<CourseEntry[]>([]);
const duties = ref<DutyAssignment[]>([]);
const todos = ref<EventTodo[]>([]);
const todoTotal = ref(0);
let generation = 0;

const periodOrder = ["早读", "1", "2", "3", "4", "5", "6", "7", "8", "晚修1", "晚修2", "晚修3"];
const morningPeriods = new Set(["早读", "1", "2", "3", "4"]);
const afternoonPeriods = new Set(["5", "6", "7", "8"]);
const eveningPeriods = new Set(["晚修1", "晚修2", "晚修3"]);

function localDateKey(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

const dateKey = computed(() => localDateKey(now.value));
const dateLabel = computed(() => `${now.value.getMonth() + 1}月${now.value.getDate()}日`);
const weekdayLabel = computed(() => ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"][now.value.getDay()]);
const todayDutyDay = computed(() => (now.value.getDay() === 0 ? 7 : now.value.getDay()));
const greeting = computed(() => {
  const hour = now.value.getHours();
  if (hour < 6) return "夜深了";
  if (hour < 11) return "早上好";
  if (hour < 13) return "中午好";
  if (hour < 18) return "下午好";
  return "晚上好";
});

function orderOf(course: CourseEntry) {
  const index = periodOrder.indexOf(course.period);
  return index >= 0 ? index : 999;
}

function normalizeWeekMode(value: string) {
  const normalized = value.replace(/[\s周]/g, "");
  if (normalized === "单" || normalized === "单数") return "单";
  if (normalized === "双" || normalized === "双数") return "双";
  return "";
}

const weekInfo = computed(() => {
  const start = workspace.currentClass?.semester_start_date;
  if (!start) return null;
  const [year, month, day] = start.split("-").map(Number);
  if (!year || !month || !day) return null;
  const today = now.value;
  const startTime = Date.UTC(year, month - 1, day);
  const todayTime = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  const week = Math.floor((todayTime - startTime) / 86400000 / 7) + 1;
  return { week, mode: week > 0 ? (week % 2 === 1 ? "单" : "双") : "" };
});

function isCourseActive(course: CourseEntry) {
  const mode = normalizeWeekMode(course.week_mode);
  const currentMode = weekInfo.value?.mode || "";
  return !mode || !currentMode || mode === currentMode;
}

const todayCourses = computed(() =>
  courses.value
    .filter((course) => course.weekday === now.value.getDay() && isCourseActive(course))
    .sort((a, b) => orderOf(a) - orderOf(b)),
);
const todayDuties = computed(() =>
  duties.value.filter((duty) => duty.weekday === todayDutyDay.value),
);
const todayCourseGroups = computed(() => {
  const known = new Set([...morningPeriods, ...afternoonPeriods, ...eveningPeriods]);
  const groups = [
    { label: "上午", courses: todayCourses.value.filter((course) => morningPeriods.has(course.period)) },
    { label: "下午", courses: todayCourses.value.filter((course) => afternoonPeriods.has(course.period)) },
    { label: "晚间", courses: todayCourses.value.filter((course) => eveningPeriods.has(course.period)) },
  ];
  const other = todayCourses.value.filter((course) => !known.has(course.period));
  if (other.length) groups.push({ label: "其他", courses: other });
  return groups.filter((group) => group.courses.length);
});
const todayClassroomDuties = computed(() => todayDuties.value.filter((duty) => duty.area === "classroom"));
const todayPublicDuties = computed(() => todayDuties.value.filter((duty) => duty.area === "public_area"));
const upcomingTodos = computed(() => todos.value.slice(0, 3));

const heroLine = computed(() => {
  if (!workspace.currentClass) return "请先选择一个班级。";
  if (!workspace.isAdmin) return "只读账号 · 只展示你有权查看的内容";
  if (workspace.currentClass.archived && !todayCourses.value.length && !todayDuties.value.length) return "这个班级已归档，今天没有安排。";
  if (!todayCourses.value.length && !todayDuties.value.length) return "今天没有课程和值日安排，留一点空白给自己。";
  const parts: string[] = [];
  if (todayCourses.value.length) parts.push(`${todayCourses.value.length} 节课程`);
  if (todayDuties.value.length) parts.push(`${todayDuties.value.length} 项值日`);
  return `今天有 ${parts.join("、")}，慢慢来。`;
});

function dutyNames(duty: DutyAssignment) {
  return duty.student_details.map((student) => student.name).join("、") || "待安排";
}

function todoDueText(todo: EventTodo) {
  if (!todo.due_date) return "无期限";
  if (todo.due_date < dateKey.value) return "已逾期";
  if (todo.due_date === dateKey.value) return "今天";
  const date = new Date(`${todo.due_date}T00:00:00`);
  return `${date.getMonth() + 1}月${date.getDate()}日`;
}

function todoDueTone(todo: EventTodo) {
  if (!todo.due_date) return "later";
  if (todo.due_date < dateKey.value) return "overdue";
  if (todo.due_date === dateKey.value) return "today";
  return "later";
}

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

async function loadWorkbench() {
  const requestGeneration = ++generation;
  const classId = workspace.selectedId;
  loadError.value = "";
  courses.value = [];
  duties.value = [];
  todos.value = [];
  todoTotal.value = 0;
  if (!classId || !workspace.currentClass) return;
  if (!workspace.isAdmin) return;
  loading.value = true;
  try {
    const [courseList, dutyList, todoResponse] = await Promise.all([
      fetchAll<CourseEntry>(`classes/${classId}/class-affairs/courses/`),
      fetchAll<DutyAssignment>(`classes/${classId}/class-affairs/duties/`),
      api.get<TodoOverviewResponse>(`classes/${classId}/todos/`, { params: { scope: "all" } }),
    ]);
    if (requestGeneration !== generation) return;
    courses.value = courseList;
    duties.value = dutyList;
    todos.value = todoResponse.data.results;
    todoTotal.value = todoResponse.data.count;
  } catch (error) {
    if (requestGeneration === generation) loadError.value = errorMessage(error);
  } finally {
    if (requestGeneration === generation) loading.value = false;
  }
}

onMounted(async () => {
  try {
    if (!workspace.classes.length) await workspace.loadClasses();
    initialized.value = true;
    await loadWorkbench();
  } catch (error) {
    loadError.value = errorMessage(error);
  }
});

watch(
  () => workspace.selectedId,
  () => {
    if (initialized.value) void loadWorkbench();
  },
);
</script>

<template>
  <section class="workbench" v-loading="loading">
    <header class="wb-hero">
      <div class="wb-hero-copy">
        <p class="wb-date"><span class="wb-date-dot"></span>{{ dateLabel }} · {{ weekdayLabel }}</p>
        <h1>{{ greeting }}，老师</h1>
        <p class="wb-summary">
          <span v-if="workspace.currentClass" class="wb-class-name">{{ workspace.currentClass.name }}</span>
          <span>{{ heroLine }}</span>
        </p>
      </div>
      <div class="wb-actions">
        <template v-if="workspace.isAdmin">
          <button type="button" class="wb-action" @click="router.push('/events')">记录事件</button>
          <button type="button" class="wb-action wb-action-primary" @click="router.push('/todos')">全部待办</button>
        </template>
        <template v-else>
          <button type="button" class="wb-action" @click="router.push('/students')">学生花名册</button>
          <button type="button" class="wb-action wb-action-primary" @click="router.push('/classes')">班级列表</button>
        </template>
      </div>
    </header>

    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" show-icon class="wb-error" />

    <section v-else-if="!workspace.isAdmin" class="wb-guest">
      <div class="wb-guest-mark">
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" />
          <path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z" />
        </svg>
      </div>
      <h2>今天没有需要你处理的班务</h2>
      <p>当前账号为只读用户，工作台只展示你有权限查看的内容。</p>
    </section>

    <div v-else class="wb-layout">
      <section class="wb-card wb-card-courses">
        <header class="wb-card-head">
          <div class="wb-card-title">
            <span class="wb-card-icon">
              <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <rect x="3" y="5" width="18" height="16" rx="3" />
                <path d="M8 3v4M16 3v4M3 10h18" />
              </svg>
            </span>
            <div>
              <h2>今日课程</h2>
              <p>知道今天会遇见什么，就够了。</p>
            </div>
          </div>
          <span v-if="todayCourses.length" class="wb-count">{{ todayCourses.length }} 节</span>
        </header>

        <div v-if="!todayCourses.length" class="wb-empty">
          <span class="wb-empty-mark"></span>
          <span>今天没有课程安排。</span>
        </div>
        <div v-else class="wb-course-groups">
          <div v-for="group in todayCourseGroups" :key="group.label" class="wb-course-group">
            <div class="wb-group-label">{{ group.label }}</div>
            <div v-for="course in group.courses" :key="course.id" class="wb-course-row">
              <span class="wb-course-time">{{ course.start_time || course.period }}</span>
              <span class="wb-course-subject">
                {{ course.subject || "—" }}
                <small v-if="course.teacher">{{ course.teacher }}</small>
              </span>
            </div>
          </div>
        </div>
      </section>

      <div class="wb-side">
        <section class="wb-card wb-card-duty">
          <header class="wb-card-head">
            <div class="wb-card-title">
              <span class="wb-card-icon wb-icon-duty">
                <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M9 11l3 3L22 4" />
                  <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
                </svg>
              </span>
              <div>
                <h2>今日值日</h2>
                <p>课室与公区，一眼看清。</p>
              </div>
            </div>
            <span v-if="todayDuties.length" class="wb-count">{{ todayDuties.length }} 项</span>
          </header>

          <div v-if="!todayDuties.length" class="wb-empty">
            <span class="wb-empty-mark"></span>
            <span>今天没有值日安排。</span>
          </div>
          <div v-else class="wb-duty-groups">
            <div v-if="todayClassroomDuties.length" class="wb-duty-group">
              <div class="wb-group-label">课室</div>
              <div v-for="duty in todayClassroomDuties" :key="duty.id" class="wb-duty-row">
                <span class="wb-duty-task">{{ duty.task }}</span>
                <span class="wb-duty-names">{{ dutyNames(duty) }}</span>
              </div>
            </div>
            <div v-if="todayPublicDuties.length" class="wb-duty-group">
              <div class="wb-group-label">公区</div>
              <div v-for="duty in todayPublicDuties" :key="duty.id" class="wb-duty-row">
                <span class="wb-duty-task">{{ duty.task }}</span>
                <span class="wb-duty-names">{{ dutyNames(duty) }}</span>
              </div>
            </div>
          </div>
        </section>

        <section class="wb-card wb-card-todos">
          <header class="wb-card-head">
            <div class="wb-card-title">
              <span class="wb-card-icon wb-icon-todo">
                <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M12 7v5l3 2" />
                </svg>
              </span>
              <div>
                <h2>近期事项</h2>
                <p>只留最先要记住的几件。</p>
              </div>
            </div>
            <span v-if="todoTotal" class="wb-count">{{ todoTotal }} 件</span>
          </header>

          <div v-if="!upcomingTodos.length" class="wb-empty">
            <span class="wb-empty-mark"></span>
            <span>目前没有待处理事项。</span>
          </div>
          <div v-else>
            <button v-for="todo in upcomingTodos" :key="todo.id" type="button" class="wb-todo" @click="router.push('/todos')">
              <span class="wb-todo-dot" :class="todoDueTone(todo)"></span>
              <span class="wb-todo-title">{{ todo.title || "待办事项" }}</span>
              <span class="wb-todo-due" :class="todoDueTone(todo)">{{ todoDueText(todo) }}</span>
            </button>
            <button v-if="todoTotal > upcomingTodos.length" type="button" class="wb-more" @click="router.push('/todos')">
              查看全部 {{ todoTotal }} 项
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M5 12h14M13 6l6 6-6 6" />
              </svg>
            </button>
          </div>
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.workbench {
  --wb-ink: #1e2b25;
  --wb-muted: #75817a;
  --wb-line: #e8ece8;
  --wb-accent: #2b715f;
  --wb-accent-soft: #eaf3ef;
  max-width: 1240px;
  margin: 0 auto;
  padding: 6px 2px 32px;
  color: var(--wb-ink);
}
.wb-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  padding: 6px 4px 26px;
}
.wb-hero-copy {
  min-width: 0;
}
.wb-date {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--wb-muted);
  font-size: 13px;
  letter-spacing: 0.02em;
}
.wb-date-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-accent);
}
.wb-hero h1 {
  margin: 12px 0 10px;
  font-size: clamp(28px, 3vw, 38px);
  font-weight: 650;
  letter-spacing: -0.035em;
  line-height: 1.12;
}
.wb-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  color: var(--wb-muted);
  font-size: 14px;
  line-height: 1.6;
}
.wb-class-name {
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--wb-accent-soft);
  color: var(--wb-accent);
  font-size: 12px;
  font-weight: 600;
}
.wb-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 10px;
  padding-bottom: 3px;
}
.wb-action {
  padding: 10px 17px;
  border: 1px solid var(--wb-line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.65);
  color: var(--wb-ink);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: transform 0.16s ease, background 0.16s ease, border-color 0.16s ease;
}
.wb-action:hover {
  border-color: #cbd8d1;
  background: #fff;
  transform: translateY(-1px);
}
.wb-action-primary {
  border-color: var(--wb-accent);
  background: var(--wb-accent);
  color: #fff;
}
.wb-action-primary:hover {
  border-color: #235e4e;
  background: #235e4e;
}
.wb-error {
  margin-bottom: 18px;
}
.wb-layout {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.wb-side {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(310px, 0.85fr);
  gap: 18px;
  align-items: start;
  min-width: 0;
}
.wb-card {
  padding: 22px 24px;
  border: 1px solid var(--wb-line);
  border-radius: 22px;
  background: #fff;
  box-shadow: 0 14px 40px rgba(39, 66, 52, 0.045);
  animation: wb-rise 0.42s ease both;
}
.wb-side .wb-card:nth-child(2) {
  animation-delay: 0.06s;
}
.wb-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 17px;
}
.wb-card-title {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}
.wb-card-icon {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  background: var(--wb-accent-soft);
  color: var(--wb-accent);
}
.wb-icon-duty {
  background: #f3eee4;
  color: #9a7538;
}
.wb-icon-todo {
  background: #eef1f6;
  color: #5d7191;
}
.wb-card-title h2 {
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.02em;
}
.wb-card-title p {
  margin-top: 2px;
  color: var(--wb-muted);
  font-size: 12px;
  line-height: 1.45;
}
.wb-count {
  flex: 0 0 auto;
  padding-top: 3px;
  color: var(--wb-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.wb-course-groups {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
}
.wb-course-group {
  min-width: 0;
}
.wb-group-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  color: var(--wb-muted);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.06em;
}
.wb-group-label::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--wb-line);
}
.wb-course-row {
  display: grid;
  grid-template-columns: 42px minmax(0, 1fr);
  column-gap: 9px;
  align-items: baseline;
  padding: 8px 0;
  border-bottom: 1px solid #f0f3f0;
}
.wb-course-row:last-child {
  border-bottom: 0;
}
.wb-course-time {
  color: var(--wb-muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.wb-course-subject {
  min-width: 0;
  color: var(--wb-ink);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.4;
  word-break: break-word;
}
.wb-course-subject small {
  display: block;
  margin-top: 1px;
  color: var(--wb-muted);
  font-size: 11px;
  font-weight: 400;
}
.wb-duty-groups {
  display: flex;
  flex-direction: column;
  gap: 13px;
}
.wb-duty-row {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 10px;
  align-items: start;
  padding: 7px 0;
  border-bottom: 1px solid #f0f3f0;
}
.wb-duty-row:last-child {
  border-bottom: 0;
}
.wb-duty-task {
  color: var(--wb-muted);
  font-size: 12px;
  line-height: 1.55;
  word-break: break-word;
}
.wb-duty-names {
  color: var(--wb-ink);
  font-size: 12.5px;
  font-weight: 500;
  line-height: 1.55;
  text-align: right;
  word-break: break-word;
}
.wb-todo {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 10px 0;
  border: 0;
  border-bottom: 1px solid #f0f3f0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.wb-todo:last-child {
  border-bottom: 0;
}
.wb-todo:hover .wb-todo-title {
  color: var(--wb-accent);
}
.wb-todo-dot {
  flex: 0 0 auto;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #a8b9ae;
}
.wb-todo-dot.overdue {
  background: #d77b62;
}
.wb-todo-dot.today {
  background: #d09a45;
}
.wb-todo-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--wb-ink);
  font-size: 12.5px;
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: color 0.15s ease;
}
.wb-todo-due {
  flex: 0 0 auto;
  color: var(--wb-muted);
  font-size: 11.5px;
  white-space: nowrap;
}
.wb-todo-due.overdue {
  color: #bd6047;
}
.wb-todo-due.today {
  color: #a7782b;
}
.wb-more {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 12px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--wb-accent);
  font: inherit;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}
.wb-more:hover {
  text-decoration: underline;
}
.wb-empty {
  display: flex;
  align-items: center;
  gap: 9px;
  min-height: 52px;
  color: var(--wb-muted);
  font-size: 13px;
}
.wb-empty-mark {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #c8d7ce;
}
.wb-guest {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  padding: 38px 28px;
  border: 1px solid var(--wb-line);
  border-radius: 22px;
  background: #fff;
  text-align: center;
  box-shadow: 0 14px 40px rgba(39, 66, 52, 0.045);
}
.wb-guest-mark {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  border-radius: 18px;
  background: var(--wb-accent-soft);
  color: var(--wb-accent);
}
.wb-guest h2 {
  margin-top: 16px;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
}
.wb-guest p {
  max-width: 360px;
  margin-top: 8px;
  color: var(--wb-muted);
  font-size: 13px;
  line-height: 1.7;
}
@keyframes wb-rise {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
@media (max-width: 1024px) {
  .wb-side {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 760px) {
  .wb-hero {
    align-items: flex-start;
    flex-direction: column;
    gap: 16px;
  }
  .wb-side {
    display: flex;
    flex-direction: column;
  }
  .wb-course-groups {
    grid-template-columns: 1fr;
    gap: 15px;
  }
  .wb-card {
    padding: 19px 18px;
    border-radius: 18px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .wb-card {
    animation: none;
  }
  .wb-action {
    transition: none;
  }
}
</style>
