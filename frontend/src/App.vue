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
    <el-container v-else class="workspace">
      <el-aside width="220px" class="sidebar">
        <div class="brand">教师工作助手</div>
        <el-menu router :default-active="$route.path">
          <el-menu-item index="/classes">
            {{ workspace.isAdmin ? "班级管理" : "班级列表" }}
          </el-menu-item>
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
            <span>{{ workspace.account.username }}</span><el-button
              text
              :loading="signingOut"
              @click="signOut"
              >退出登录</el-button
            >
          </div>
        </el-header>
        <el-main class="content"><RouterView /></el-main>
      </el-container>
    </el-container>
  </el-config-provider>
</template>
