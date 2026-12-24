import { createRouter, createWebHistory } from "vue-router";
import LoginPage from "./views/LoginPage.vue";
import ClassesPage from "./views/ClassesPage.vue";
import ClassAffairsPage from "./views/ClassAffairsPage.vue";
import EventDetailPage from "./views/EventDetailPage.vue";
import EventsPage from "./views/EventsPage.vue";
import ParentInfoPage from "./views/ParentInfoPage.vue";
import StudentsPage from "./views/StudentsPage.vue";
import StudentHistoryPage from "./views/StudentHistoryPage.vue";
import TodosPage from "./views/TodosPage.vue";
import WorkbenchPage from "./views/WorkbenchPage.vue";
import { useWorkspace } from "./store";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/login", component: LoginPage },
    { path: "/workbench", component: WorkbenchPage },
    { path: "/classes", component: ClassesPage },
    { path: "/students", component: StudentsPage },
    {
      path: "/events",
      component: EventsPage,
      meta: { requiresAdmin: true },
    },
    {
      path: "/events/:eventId",
      component: EventDetailPage,
      meta: { requiresAdmin: true },
    },
    {
      path: "/todos",
      component: TodosPage,
      meta: { requiresAdmin: true },
    },
    {
      path: "/parent-info",
      component: ParentInfoPage,
      meta: { requiresAdmin: true },
    },
    {
      path: "/class-affairs",
      component: ClassAffairsPage,
      meta: { requiresAdmin: true },
    },
    {
      path: "/students/:studentId/history",
      component: StudentHistoryPage,
      meta: { requiresAdmin: true },
    },
    { path: "/:pathMatch(.*)*", redirect: "/classes" },
  ],
});

router.beforeEach((to) => {
  const workspace = useWorkspace();
  if (!workspace.account && to.path !== "/login") return "/login";
  if (workspace.account && to.path === "/login") return "/classes";
  if (to.meta.requiresAdmin && !workspace.isAdmin) return "/classes";
});
