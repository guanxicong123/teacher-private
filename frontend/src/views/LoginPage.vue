<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { errorMessage } from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const router = useRouter();
const busy = ref(false);
const error = ref("");
const form = reactive({
  username: "",
  password: "",
  admin_username: "",
  admin_password: "",
  admin_confirm: "",
  user_username: "",
  user_password: "",
  user_confirm: "",
});

async function submit() {
  error.value = "";
  if (
    workspace.setupRequired &&
    (form.admin_password !== form.admin_confirm ||
      form.user_password !== form.user_confirm)
  ) {
    error.value = "请检查两个账号各自的确认密码是否一致。";
    return;
  }
  busy.value = true;
  try {
    const payload: Record<string, string> = workspace.setupRequired
      ? {
          admin_username: form.admin_username,
          admin_password: form.admin_password,
          user_username: form.user_username,
          user_password: form.user_password,
        }
      : { username: form.username, password: form.password };
    await workspace.authenticate(
      workspace.setupRequired ? "setup" : "login",
      payload,
    );
    await router.replace("/classes");
  } catch (reason) {
    error.value = errorMessage(reason);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <main class="login-shell">
    <section class="login-intro">
      <div class="brand">
        <span class="brand-mark">师</span><span>教师工作助手</span>
      </div>
      <div class="intro-copy">
        <p class="eyebrow">班主任与心理教师的工作空间</p>
        <h1>把班级事务<br />安放在一起。</h1>
        <p>从一个班级开始，整理学生资料，<br />衔接每天的工作。</p>
      </div>
      <div class="intro-footer">教师工作助手</div>
    </section>
    <section class="login-panel">
      <div class="login-form">
        <p class="eyebrow">
          {{ workspace.setupRequired ? "首次使用" : "欢迎回来" }}
        </p>
        <h2>{{ workspace.setupRequired ? "设置工作账号" : "登录工作空间" }}</h2>
        <p class="form-description">
          {{
            workspace.setupRequired
              ? "管理员用于日常维护，用户账号用于只读展示。密码至少 10 位，请分别妥善保存。"
              : "使用你的账号继续管理班级。"
          }}
        </p>
        <form @submit.prevent="submit">
          <template v-if="workspace.setupRequired">
            <h3>超级管理员</h3>
            <label for="admin-username">管理员用户名</label
            ><el-input
              id="admin-username"
              v-model="form.admin_username"
              autocomplete="username"
              maxlength="150"
              required
            />
            <label for="admin-password">管理员密码</label
            ><el-input
              id="admin-password"
              v-model="form.admin_password"
              type="password"
              show-password
              autocomplete="new-password"
              minlength="10"
              required
            />
            <label for="admin-confirm">确认管理员密码</label
            ><el-input
              id="admin-confirm"
              v-model="form.admin_confirm"
              type="password"
              autocomplete="new-password"
              required
            />
            <h3>用户账号</h3>
            <label for="user-username">用户账号用户名</label
            ><el-input
              id="user-username"
              v-model="form.user_username"
              autocomplete="off"
              maxlength="150"
              required
            />
            <label for="user-password">用户账号密码</label
            ><el-input
              id="user-password"
              v-model="form.user_password"
              type="password"
              show-password
              autocomplete="new-password"
              minlength="10"
              required
            />
            <label for="user-confirm">确认用户账号密码</label
            ><el-input
              id="user-confirm"
              v-model="form.user_confirm"
              type="password"
              autocomplete="new-password"
              required
            />
          </template>
          <template v-else>
            <label for="username">用户名</label
            ><el-input
              id="username"
              v-model="form.username"
              autocomplete="username"
              required
              maxlength="150"
            />
            <label for="password">密码</label
            ><el-input
              id="password"
              v-model="form.password"
              type="password"
              show-password
              autocomplete="current-password"
              required
            />
          </template>
          <el-alert
            v-if="error"
            :title="error"
            type="error"
            :closable="false"
            show-icon
            class="form-error"
          />
          <el-button
            class="submit-button"
            type="primary"
            native-type="submit"
            :loading="busy"
            >{{
              workspace.setupRequired ? "保存并进入系统" : "登录"
            }}</el-button
          >
        </form>
      </div>
    </section>
  </main>
</template>
