<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import { errorMessage } from "./api";
import { useWorkspace } from "./store";

const workspace = useWorkspace();
const router = useRouter();
const signingOut = ref(false);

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
    <RouterView v-if="!workspace.account" />
    <div v-else class="workspace">
      <aside class="sidebar">
        <div class="brand">
          <span class="brand-mark">师</span><span>教师工作助手</span>
        </div>
        <div class="sidebar-section">工作空间</div>
        <RouterLink to="/classes" class="nav-link"
          ><span>▦</span>
          {{ workspace.isAdmin ? "班级管理" : "班级列表" }}</RouterLink
        >
        <div class="sidebar-bottom">
          <span class="role-dot"></span
          >{{ workspace.isAdmin ? "超级管理员" : "用户 · 只读" }}
        </div>
      </aside>
      <div class="workspace-main">
        <header class="topbar">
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
            <span>{{ workspace.account.username }}</span
            ><el-button text :loading="signingOut" @click="signOut"
              >退出登录</el-button
            >
          </div>
        </header>
        <main class="content"><RouterView /></main>
      </div>
    </div>
  </el-config-provider>
</template>
