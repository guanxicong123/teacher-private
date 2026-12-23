<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox, vLoading } from "element-plus";
import "element-plus/es/components/loading/style/css";
import { api, errorMessage, type Classroom } from "../api";
import { useWorkspace } from "../store";

const workspace = useWorkspace();
const search = ref("");
const tab = ref("active");
const loading = ref(false);
const loadError = ref("");
const dialog = ref(false);
const saving = ref(false);
const formError = ref("");
const editing = ref<Classroom | null>(null);
const form = reactive({ name: "", description: "" });
const visibleClasses = computed(() =>
  workspace.classes.filter(
    (item) =>
      item.archived === (tab.value === "archived") &&
      item.name.includes(search.value.trim()),
  ),
);
const activeCount = computed(
  () => workspace.classes.filter((item) => !item.archived).length,
);

async function load() {
  loading.value = true;
  loadError.value = "";
  try {
    await workspace.loadClasses();
  } catch (error) {
    loadError.value = errorMessage(error);
  } finally {
    loading.value = false;
  }
}

function openEditor(item: Classroom | null = null) {
  editing.value = item;
  form.name = item?.name || "";
  form.description = item?.description || "";
  formError.value = "";
  dialog.value = true;
}

async function save() {
  saving.value = true;
  formError.value = "";
  try {
    if (editing.value)
      await api.patch(`classes/${editing.value.id}/`, {
        ...form,
        version: editing.value.version,
      });
    else {
      const { data } = await api.post("classes/", form);
      workspace.selectClass(data.id);
      tab.value = "active";
    }
    dialog.value = false;
    ElMessage.success("班级已保存");
    await load();
  } catch (error) {
    formError.value = errorMessage(error);
  } finally {
    saving.value = false;
  }
}

async function archive(item: Classroom) {
  try {
    await ElMessageBox.confirm(
      item.archived
        ? `恢复“${item.name}”后可以继续维护。`
        : `归档“${item.name}”后可随时恢复和查阅。`,
      item.archived ? "恢复班级" : "归档班级",
      { confirmButtonText: "确认", cancelButtonText: "取消" },
    );
    await api.patch(`classes/${item.id}/`, {
      archived: !item.archived,
      version: item.version,
    });
    await load();
    ElMessage.success(item.archived ? "班级已恢复" : "班级已归档");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

async function remove(item: Classroom) {
  try {
    if (item.student_count) {
      await ElMessageBox.alert(
        `“${item.name}”下仍有 ${item.student_count} 名学生，不能直接删除。请先到“学生花名册”移除学生，或将班级归档。`,
        "无法删除班级",
        { confirmButtonText: "知道了", type: "warning" },
      );
      return;
    }
    await ElMessageBox.confirm(
      `确认删除“${item.name}”？删除后将从班级列表移除。`,
      "删除班级",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(`classes/${item.id}/`, {
      data: { version: item.version },
    });
    await load();
    ElMessage.success("班级已删除");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

onMounted(load);
</script>

<template>
  <section>
    <div class="page-heading">
      <h1>{{ workspace.isAdmin ? "班级管理" : "班级列表" }}</h1>
      <el-button v-if="workspace.isAdmin" type="primary" @click="openEditor()"
        >新建班级</el-button
      >
    </div>
    <el-card class="current-panel" shadow="never">
      <el-descriptions title="当前班级" :column="2">
        <el-descriptions-item label="班级名称">
          <h2>{{ workspace.currentClass?.name || "尚未选择班级" }}</h2>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag
            v-if="workspace.currentClass"
            :type="workspace.currentClass.archived ? 'info' : 'primary'"
          >
            {{ workspace.currentClass.archived ? "已归档" : "使用中" }}
          </el-tag>
          <span v-else>请选择班级</span>
        </el-descriptions-item>
        <el-descriptions-item label="使用中班级"
          >{{ activeCount }} 个</el-descriptions-item
        >
      </el-descriptions>
    </el-card>
    <div class="list-toolbar">
      <el-tabs v-model="tab">
        <el-tab-pane label="使用中" name="active" />
        <el-tab-pane label="已归档" name="archived" />
      </el-tabs>
      <el-input
        v-model="search"
        placeholder="搜索班级名称"
        clearable
        aria-label="搜索班级名称"
        class="search"
      />
    </div>
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    >
      <el-button text @click="load">重新加载</el-button>
    </el-alert>
    <div v-loading="loading" class="class-list" aria-live="polite">
      <el-empty
        v-if="!loading && !loadError && !visibleClasses.length"
        :description="
          search
            ? '没有找到匹配的班级'
            : tab === 'archived'
              ? '暂无已归档班级'
              : '还没有班级'
        "
      >
        <el-button
          v-if="workspace.isAdmin && !search && tab === 'active'"
          type="primary"
          @click="openEditor()"
          >创建第一个班级</el-button
        >
      </el-empty>
      <el-card
        v-for="item in visibleClasses"
        :key="item.id"
        class="class-card"
        shadow="never"
      >
        <template #header>
          <div class="class-card-heading">
            <h3>{{ item.name }}</h3>
            <el-tag v-if="workspace.selectedId === item.id">当前班级</el-tag>
          </div>
        </template>
        <p class="class-description">
          {{
            workspace.isAdmin
              ? item.description || "暂无班级备注"
              : item.archived
                ? "已归档"
                : "使用中"
          }}
        </p>
        <div class="card-actions">
          <el-button
            :disabled="workspace.selectedId === item.id"
            @click="workspace.selectClass(item.id)"
          >
            {{ workspace.selectedId === item.id ? "已选择" : "选择班级" }}
          </el-button>
          <el-dropdown v-if="workspace.isAdmin" trigger="click">
            <el-button :aria-label="item.name + '的更多操作'">更多</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-if="!item.archived"
                  @click="openEditor(item)"
                  >编辑</el-dropdown-item
                >
                <el-dropdown-item @click="archive(item)">{{
                  item.archived ? "恢复" : "归档"
                }}</el-dropdown-item>
                <el-dropdown-item divided @click="remove(item)"
                  >删除</el-dropdown-item
                >
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-card>
    </div>
    <el-dialog
      v-model="dialog"
      :title="editing ? '编辑班级' : '新建班级'"
      width="500px"
      :close-on-click-modal="!saving"
      :show-close="!saving"
      :close-on-press-escape="!saving"
    >
      <el-form label-position="top" @submit.prevent="save">
        <el-form-item label="班级名称" for="class-name">
          <el-input
            id="class-name"
            v-model="form.name"
            placeholder="例如：717 班"
            maxlength="80"
            required
          />
        </el-form-item>
        <el-form-item label="班级备注" for="class-description">
          <el-input
            id="class-description"
            v-model="form.description"
            type="textarea"
            :rows="4"
            maxlength="1000"
            placeholder="可选，记录便于自己识别的信息"
          />
        </el-form-item>
        <el-alert
          v-if="formError"
          :title="formError"
          type="error"
          :closable="false"
          class="form-error"
        />
        <div class="dialog-actions">
          <el-button :disabled="saving" @click="dialog = false">取消</el-button>
          <el-button type="primary" native-type="submit" :loading="saving"
            >保存班级</el-button
          >
        </div>
      </el-form>
    </el-dialog>
  </section>
</template>
