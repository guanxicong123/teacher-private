import { createRouter, createWebHistory } from "vue-router";
import LoginPage from "./views/LoginPage.vue";
import ClassesPage from "./views/ClassesPage.vue";
import { useWorkspace } from "./store";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/login", component: LoginPage },
    { path: "/classes", component: ClassesPage },
    { path: "/:pathMatch(.*)*", redirect: "/classes" },
  ],
});

router.beforeEach((to) => {
  const workspace = useWorkspace();
  if (!workspace.account && to.path !== "/login") return "/login";
  if (workspace.account && to.path === "/login") return "/classes";
});
