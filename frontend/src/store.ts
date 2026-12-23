import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { api, setCsrfToken, type Account, type Classroom } from "./api";

export const useWorkspace = defineStore("workspace", () => {
  const account = ref<Account | null>(null);
  const ready = ref(false);
  const classes = ref<Classroom[]>([]);
  const selectedId = ref(localStorage.getItem("teacher.class") || "");
  const isAdmin = computed(() => account.value?.role === "SUPER_ADMIN");
  const currentClass = computed(() =>
    classes.value.find((item) => item.id === selectedId.value),
  );
  let generation = 0;

  function selectClass(id: string) {
    selectedId.value = id;
    localStorage.setItem("teacher.class", id);
  }

  function clear() {
    generation += 1;
    account.value = null;
    classes.value = [];
    selectClass("");
  }

  async function loadSession() {
    const { data } = await api.get("auth/session/");
    account.value = data.user;
    setCsrfToken(data.csrf_token);
    ready.value = true;
  }

  async function authenticate(payload: Record<string, string>) {
    const { data } = await api.post("auth/login/", payload);
    clear();
    account.value = data.user;
    setCsrfToken(data.csrf_token);
  }

  async function loadClasses() {
    const requestGeneration = ++generation;
    const result: Classroom[] = [];
    let page = 1;
    let next = true;
    while (next) {
      const { data } = await api.get("classes/", { params: { page } });
      result.push(...data.results);
      next = Boolean(data.next);
      page += 1;
    }
    if (requestGeneration !== generation) return;
    classes.value = result;
    if (!result.some((item) => item.id === selectedId.value)) {
      selectClass(
        result.find((item) => !item.archived)?.id || result[0]?.id || "",
      );
    }
  }

  async function signOut() {
    const { data } = await api.post("auth/logout/");
    clear();
    setCsrfToken(data.csrf_token);
  }

  async function changePassword(payload: Record<string, string>) {
    const { data } = await api.post("auth/password/", payload);
    setCsrfToken(data.csrf_token);
  }

  return {
    account,
    ready,
    classes,
    selectedId,
    isAdmin,
    currentClass,
    selectClass,
    clear,
    loadSession,
    authenticate,
    loadClasses,
    signOut,
    changePassword,
  };
});
