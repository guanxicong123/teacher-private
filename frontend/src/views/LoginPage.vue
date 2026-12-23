<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { errorMessage } from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const router = useRouter();
const busy = ref(false);
const error = ref("");
const form = reactive({ username: "", password: "" });

async function submit() {
  error.value = "";
  busy.value = true;
  try {
    await workspace.authenticate(form);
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
      <template #header><h1>教师工作助手</h1></template>
      <h2>登录工作空间</h2>
      <p class="form-description">请输入账号和密码登录。</p>
      <el-form label-position="top" @submit.prevent="submit">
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
          >登录</el-button
        >
      </el-form>
    </el-card>
  </main>
</template>
