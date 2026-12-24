<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import { errorMessage } from "./api";
import { useWorkspace } from "./store";

const workspace = useWorkspace();
const router = useRouter();
const route = useRoute();
const signingOut = ref(false);
const passwordDialog = ref(false);
const passwordBusy = ref(false);
const passwordError = ref("");
const passwordForm = reactive({
  old_password: "",
  new_password: "",
  new_password_confirm: "",
});
const activeMenu = computed(() => {
  if (route.path.startsWith("/events")) return "/events";
  if (route.path.startsWith("/todos")) return "/todos";
  if (route.path.startsWith("/students/")) return "/students";
  return route.path;
});

function resetPasswordForm() {
  passwordForm.old_password = "";
  passwordForm.new_password = "";
  passwordForm.new_password_confirm = "";
  passwordError.value = "";
}

watch(
  () => workspace.account?.id,
  () => {
    passwordDialog.value = false;
    resetPasswordForm();
  },
);

async function savePassword() {
  passwordError.value = "";
  if (passwordForm.new_password !== passwordForm.new_password_confirm) {
    passwordError.value = "两次输入的新密码不一致。";
    return;
  }
  passwordBusy.value = true;
  try {
    await workspace.changePassword(passwordForm);
    passwordDialog.value = false;
    resetPasswordForm();
    ElMessage.success("密码已修改");
  } catch (error) {
    passwordError.value = errorMessage(error);
  } finally {
    passwordBusy.value = false;
  }
}

async function signOut() {
  signingOut.value = true;
  try {
    await workspace.signOut();
    ElMessage.closeAll();
    await router.replace("/login");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  } finally {
    signingOut.value = false;
  }
}
</script>

<template>
  <el-config-provider :locale="zhCn">
    <RouterView v-if="!workspace.account && $route.path === '/login'" />
    <el-container
      v-else-if="workspace.account && $route.path !== '/login'"
      class="workspace"
    >
      <el-aside width="220px" class="sidebar">
        <div class="brand">教师工作助手</div>
        <el-menu router :default-active="activeMenu">
          <el-menu-item index="/workbench">工作台</el-menu-item>
          <el-menu-item index="/classes">
            {{ workspace.isAdmin ? "班级管理" : "班级列表" }}
          </el-menu-item>
          <el-menu-item index="/students">学生花名册</el-menu-item>
          <el-menu-item v-if="workspace.isAdmin" index="/events"
            >事件管理</el-menu-item
          >
          <el-menu-item v-if="workspace.isAdmin" index="/todos"
            >待办事项</el-menu-item
          >
          <el-menu-item v-if="workspace.isAdmin" index="/parent-info"
            >家长信息</el-menu-item
          >
          <el-menu-item v-if="workspace.isAdmin" index="/class-affairs"
            >班务管理</el-menu-item
          >
        </el-menu>
        <div class="sidebar-bottom">
          <el-tag :type="workspace.isAdmin ? 'primary' : 'info'">
            {{ workspace.isAdmin ? "超级管理员" : "用户 · 只读" }}
          </el-tag>
        </div>
      </el-aside>
      <el-container class="workspace-main">
        <el-header class="topbar">
          <div class="class-switch">
            <label for="class-switch">当前班级</label>
            <el-select
              id="class-switch"
              :model-value="workspace.selectedId"
              placeholder="请选择班级"
              @change="workspace.selectClass"
            >
              <el-option
                v-for="item in workspace.classes"
                :key="item.id"
                :value="item.id"
                :label="item.name + (item.archived ? ' · 已归档' : '')"
              />
            </el-select>
          </div>
          <div class="account-bar">
            <span>{{ workspace.account.username }}</span>
            <el-button
              text
              @click="
                resetPasswordForm();
                passwordDialog = true;
              "
              >修改密码</el-button
            >
            <el-button text :loading="signingOut" @click="signOut"
              >退出登录</el-button
            >
          </div>
        </el-header>
        <el-main class="content"><RouterView /></el-main>
      </el-container>
    </el-container>
    <el-dialog
      v-if="workspace.account"
      v-model="passwordDialog"
      title="修改密码"
      width="440px"
      :show-close="!passwordBusy"
      :close-on-click-modal="!passwordBusy"
      :close-on-press-escape="!passwordBusy"
      @closed="resetPasswordForm"
    >
      <el-form label-position="top" @submit.prevent="savePassword">
        <el-form-item label="原密码" for="old-password">
          <el-input
            id="old-password"
            v-model="passwordForm.old_password"
            type="password"
            show-password
            autocomplete="current-password"
            required
          />
        </el-form-item>
        <el-form-item label="新密码" for="new-password">
          <el-input
            id="new-password"
            v-model="passwordForm.new_password"
            type="password"
            show-password
            autocomplete="new-password"
            minlength="10"
            placeholder="至少 10 位"
            required
          />
        </el-form-item>
        <el-form-item label="确认新密码" for="confirm-password">
          <el-input
            id="confirm-password"
            v-model="passwordForm.new_password_confirm"
            type="password"
            show-password
            autocomplete="new-password"
            required
          />
        </el-form-item>
        <el-alert
          v-if="passwordError"
          :title="passwordError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="passwordBusy" @click="passwordDialog = false"
            >取消</el-button
          >
          <el-button type="primary" native-type="submit" :loading="passwordBusy"
            >保存密码</el-button
          >
        </div>
      </el-form>
    </el-dialog>
  </el-config-provider>
</template>
