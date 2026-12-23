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
  <main class="login-page">
    <el-card class="login-card" shadow="never">
      <template #header>
        <h1>教师工作助手</h1>
      </template>
      <h2>{{ workspace.setupRequired ? "设置工作账号" : "登录工作空间" }}</h2>
      <p class="form-description">
        {{
          workspace.setupRequired
            ? "管理员用于日常维护，用户账号用于只读展示。密码至少 10 位，请分别妥善保存。"
            : "使用你的账号继续管理班级。"
        }}
      </p>
      <el-form label-position="top" @submit.prevent="submit">
        <template v-if="workspace.setupRequired">
          <el-divider content-position="left">超级管理员</el-divider>
          <el-form-item label="管理员用户名" for="admin-username">
            <el-input
              id="admin-username"
              v-model="form.admin_username"
              autocomplete="username"
              maxlength="150"
              required
            />
          </el-form-item>
          <el-form-item label="管理员密码" for="admin-password">
            <el-input
              id="admin-password"
              v-model="form.admin_password"
              type="password"
              show-password
              autocomplete="new-password"
              minlength="10"
              required
            />
          </el-form-item>
          <el-form-item label="确认管理员密码" for="admin-confirm">
            <el-input
              id="admin-confirm"
              v-model="form.admin_confirm"
              type="password"
              autocomplete="new-password"
              required
            />
          </el-form-item>
          <el-divider content-position="left">用户账号</el-divider>
          <el-form-item label="用户账号用户名" for="user-username">
            <el-input
              id="user-username"
              v-model="form.user_username"
              autocomplete="off"
              maxlength="150"
              required
            />
          </el-form-item>
          <el-form-item label="用户账号密码" for="user-password">
            <el-input
              id="user-password"
              v-model="form.user_password"
              type="password"
              show-password
              autocomplete="new-password"
              minlength="10"
              required
            />
          </el-form-item>
          <el-form-item label="确认用户账号密码" for="user-confirm">
            <el-input
              id="user-confirm"
              v-model="form.user_confirm"
              type="password"
              autocomplete="new-password"
              required
            />
          </el-form-item>
        </template>
        <template v-else>
          <el-form-item label="用户名" for="username">
            <el-input
              id="username"
              v-model="form.username"
              autocomplete="username"
              required
              maxlength="150"
            />
          </el-form-item>
          <el-form-item label="密码" for="password">
            <el-input
              id="password"
              v-model="form.password"
              type="password"
              show-password
              autocomplete="current-password"
              required
            />
          </el-form-item>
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
        >
          {{ workspace.setupRequired ? "保存并进入系统" : "登录" }}
        </el-button>
      </el-form>
    </el-card>
  </main>
</template>
