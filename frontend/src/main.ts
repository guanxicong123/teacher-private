import { createApp } from "vue";
import { createPinia } from "pinia";
import { ElMessage } from "element-plus";
import "element-plus/es/components/message/style/css";
import "element-plus/es/components/message-box/style/css";
import "./style.css";
import App from "./App.vue";
import { router } from "./router";
import { useWorkspace } from "./store";

const app = createApp(App);
app.use(createPinia());
const workspace = useWorkspace();
window.addEventListener("auth-expired", () => {
  ElMessage.closeAll();
  workspace.clear();
  void router.replace("/login");
});

async function start() {
  try {
    await workspace.loadSession();
    app.use(router);
    await router.isReady();
    app.mount("#app");
  } catch {
    const root = document.getElementById("app")!;
    const message = document.createElement("p");
    message.textContent =
      "暂时无法连接教师工作助手。请确认服务已启动，再刷新页面。";
    const retry = document.createElement("button");
    retry.textContent = "重新连接";
    retry.onclick = () => window.location.reload();
    root.className = "connection-error";
    root.replaceChildren(message, retry);
  }
}
void start();
