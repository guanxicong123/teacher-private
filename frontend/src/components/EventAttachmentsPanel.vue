<script setup lang="ts">
import { computed, nextTick, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  api,
  errorMessage,
  type AttachmentCategory,
  type AttachmentSource,
  type EventAttachment,
  type EventDetail,
} from "../api";

const props = defineProps<{ event: EventDetail; canWrite: boolean }>();
const emit = defineEmits<{ (event: "changed"): void }>();

const base = computed(
  () => `classes/${props.event.classroom}/events/${props.event.id}/attachments/`,
);
const categoryOptions = [
  { value: "all", label: "全部类型" },
  { value: "image", label: "图片" },
  { value: "document", label: "文档" },
  { value: "audio", label: "录音" },
  { value: "video", label: "视频" },
];
const sourceOptions = [
  { value: "all", label: "全部来源" },
  { value: "EVENT", label: "事件原始材料" },
  { value: "STUDENT_STATEMENT", label: "学生自述" },
  { value: "OTHER", label: "其他" },
];
const filterCategory = ref("all");
const filterSource = ref("all");
const filterStudent = ref("");
const filterRecord = ref("");

const filteredAttachments = computed(() =>
  props.event.attachments.filter((attachment) => {
    if (filterCategory.value !== "all" && attachment.category !== filterCategory.value)
      return false;
    if (filterSource.value !== "all" && attachment.source !== filterSource.value)
      return false;
    if (
      filterStudent.value &&
      !attachment.linked_student_ids.includes(filterStudent.value)
    )
      return false;
    if (filterRecord.value && !attachment.records.includes(filterRecord.value))
      return false;
    return true;
  }),
);

function resetFilters() {
  filterCategory.value = "all";
  filterSource.value = "all";
  filterStudent.value = "";
  filterRecord.value = "";
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function previewUrl(attachment: EventAttachment) {
  return `/api/${base.value}${attachment.id}/preview/`;
}

function downloadUrl(attachment: EventAttachment) {
  return `/api/${base.value}${attachment.id}/download/`;
}

function recordOptionLabel(record: EventDetail["records"][number]) {
  const date = record.date_unknown || !record.actual_date ? "日期待核实" : record.actual_date;
  return `${record.record_type_display} · ${date} · ${record.content.slice(0, 22)}${
    record.content.length > 22 ? "…" : ""
  }`;
}

/* Upload queue: one independent request per file so a failure never loses siblings. */
type UploadStatus = "queued" | "uploading" | "success" | "error";
interface UploadEntry {
  key: string;
  file: File;
  name: string;
  size: number;
  progress: number;
  status: UploadStatus;
  error: string;
  successMessage: string;
  source: AttachmentSource;
  student: string;
  recordId: string;
}

const fileInput = ref<HTMLInputElement | null>(null);
const uploadQueue = ref<UploadEntry[]>([]);
const uploadSource = ref<AttachmentSource>("EVENT");
const uploadStudent = ref("");
const uploadRecord = ref("");
let processingQueue = false;

function chooseFiles() {
  if (!props.canWrite) return;
  fileInput.value?.click();
}

function onFilePicked(event: Event) {
  const input = event.target as HTMLInputElement;
  enqueueFiles(Array.from(input.files || []));
  input.value = "";
}

function enqueueFiles(files: File[]) {
  if (!props.canWrite || !files.length) return;
  for (const file of files) {
    uploadQueue.value.push({
      key: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
      file,
      name: file.name || "粘贴的附件",
      size: file.size,
      progress: 0,
      status: "queued",
      error: "",
      successMessage: "",
      source: uploadSource.value,
      student:
        uploadSource.value === "STUDENT_STATEMENT" ? uploadStudent.value : "",
      recordId: uploadRecord.value,
    });
  }
  void processQueue();
}

async function processQueue() {
  if (processingQueue) return;
  processingQueue = true;
  try {
    while (true) {
      const entry = uploadQueue.value.find((item) => item.status === "queued");
      if (!entry) break;
      await uploadEntry(entry);
    }
  } finally {
    processingQueue = false;
  }
}

async function uploadEntry(entry: UploadEntry) {
  entry.status = "uploading";
  entry.progress = 0;
  entry.error = "";
  const form = new FormData();
  form.append("file", entry.file, entry.name);
  form.append("source", entry.source);
  if (entry.source === "STUDENT_STATEMENT" && entry.student)
    form.append("student", entry.student);
  if (entry.recordId) form.append("record_id", entry.recordId);
  try {
    const { data } = await api.post<EventAttachment>(base.value, form, {
      timeout: 0,
      onUploadProgress: (progress) => {
        if (progress.total)
          entry.progress = Math.min(
            99,
            Math.round((progress.loaded / progress.total) * 100),
          );
      },
    });
    entry.progress = 100;
    entry.status = "success";
    entry.successMessage = data.deduplicated
      ? "内容相同的原件已存在，已补充关联，不重复保存。"
      : "上传成功";
    ElMessage.success(entry.successMessage);
    emit("changed");
  } catch (error) {
    entry.status = "error";
    entry.error = errorMessage(error);
  }
}

function retryUpload(entry: UploadEntry) {
  if (!props.canWrite) return;
  entry.status = "queued";
  entry.error = "";
  entry.progress = 0;
  void processQueue();
}

function clearSuccessfulUploads() {
  uploadQueue.value = uploadQueue.value.filter((item) => item.status !== "success");
}

function onDrop(event: DragEvent) {
  if (!props.canWrite) return;
  enqueueFiles(Array.from(event.dataTransfer?.files || []));
}

function onPaste(event: ClipboardEvent) {
  if (!props.canWrite) return;
  const files = Array.from(event.clipboardData?.files || []);
  if (!files.length) return;
  event.preventDefault();
  enqueueFiles(files);
}

/* Rotate, reorder, edit links and delete. */
async function rotateAttachment(attachment: EventAttachment, delta: number) {
  if (!props.canWrite) return;
  try {
    const rotation = (attachment.rotation + delta + 360) % 360;
    await api.patch(`${base.value}${attachment.id}/`, {
      rotation,
      version: attachment.version,
    });
    emit("changed");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  }
}

async function moveAttachment(attachment: EventAttachment, delta: number) {
  if (!props.canWrite) return;
  const list = [...props.event.attachments];
  const index = list.findIndex((item) => item.id === attachment.id);
  const target = index + delta;
  if (index < 0 || target < 0 || target >= list.length) return;
  [list[index], list[target]] = [list[target], list[index]];
  try {
    await api.post(`${base.value}reorder/`, { ids: list.map((item) => item.id) });
    emit("changed");
  } catch (error) {
    ElMessage.error(errorMessage(error));
  }
}

const linkDialog = ref(false);
const linkSaving = ref(false);
const linkError = ref("");
const editingAttachment = ref<EventAttachment | null>(null);
const linkForm = reactive({
  records: [] as string[],
  source: "EVENT" as AttachmentSource,
  student: "",
});

function openLinkEditor(attachment: EventAttachment) {
  if (!props.canWrite) return;
  editingAttachment.value = attachment;
  linkForm.records = [...attachment.records];
  linkForm.source = attachment.source;
  linkForm.student = attachment.student || "";
  linkError.value = "";
  linkDialog.value = true;
}

async function saveLinks() {
  if (!props.canWrite || !editingAttachment.value) return;
  linkSaving.value = true;
  linkError.value = "";
  try {
    await api.patch(`${base.value}${editingAttachment.value.id}/`, {
      records: linkForm.records,
      source: linkForm.source,
      student: linkForm.student || null,
      version: editingAttachment.value.version,
    });
    linkDialog.value = false;
    ElMessage.success("附件关联已更新");
    emit("changed");
  } catch (error) {
    linkError.value = errorMessage(error);
  } finally {
    linkSaving.value = false;
  }
}

async function removeAttachment(attachment: EventAttachment) {
  if (!props.canWrite) return;
  try {
    await ElMessageBox.confirm(
      `确认删除附件“${attachment.number} ${attachment.original_name}”？对应的处理记录和事件文字不会被删除。`,
      "删除附件",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
    await api.delete(`${base.value}${attachment.id}/`, {
      data: { version: attachment.version },
    });
    ElMessage.success("附件已删除");
    emit("changed");
  } catch (error) {
    if (error !== "cancel" && error !== "close")
      ElMessage.error(errorMessage(error));
  }
}

/* Preview dialog: images, PDF, audio and video; Office shows info + download. */
const previewDialog = ref(false);
const previewId = ref<string | null>(null);
const previewMedia = ref<HTMLMediaElement | null>(null);
const playbackRate = ref(1);
const previewAttachment = computed(
  () => props.event.attachments.find((item) => item.id === previewId.value) || null,
);
const previewIsPdf = computed(
  () =>
    previewAttachment.value?.category === "document" &&
    previewAttachment.value?.extension.toLowerCase() === "pdf",
);
const previewIsOffice = computed(
  () =>
    previewAttachment.value?.category === "document" &&
    previewAttachment.value?.extension.toLowerCase() !== "pdf",
);

function openPreview(attachment: EventAttachment) {
  previewId.value = attachment.id;
  playbackRate.value = 1;
  previewDialog.value = true;
}

function stepPreview(delta: number) {
  if (!previewAttachment.value) return;
  const list = props.event.attachments;
  const index = list.findIndex((item) => item.id === previewAttachment.value?.id);
  const next = list[(index + delta + list.length) % list.length];
  if (!next) return;
  previewId.value = next.id;
  playbackRate.value = 1;
  void nextTick(() => {
    if (previewMedia.value) previewMedia.value.playbackRate = playbackRate.value;
  });
}

function applyPlaybackRate(value: number) {
  playbackRate.value = value;
  if (previewMedia.value) previewMedia.value.playbackRate = value;
}

function onMediaReady() {
  if (previewMedia.value) previewMedia.value.playbackRate = playbackRate.value;
}

defineExpose({ chooseFiles });
</script>

<template>
  <el-card shadow="never" class="attachments-card">
    <template #header>
      <div class="panel-head">
        <span>附件（{{ event.attachments.length }}）</span>
        <div class="attachment-head-actions">
          <el-button
            v-if="canWrite"
            size="small"
            type="primary"
            @click="chooseFiles"
            >上传附件</el-button
          >
          <span class="attachment-total">全部附件 {{ event.attachments.length }} 份</span>
        </div>
      </div>
    </template>

    <el-alert
      v-if="canWrite"
      type="info"
      :closable="false"
      show-icon
      class="attachment-tip"
      title="支持 JPG/JPEG/PNG、PDF/DOC/DOCX/XLS/XLSX/PPT/PPTX、MP3/M4A/WAV、MP4。可多选、拖入文件，或聚焦上传区域后 Ctrl+V 粘贴截图。"
    />

    <div v-if="canWrite" class="upload-options">
      <el-form-item label="材料来源" for="attachment-upload-source">
        <el-select id="attachment-upload-source" v-model="uploadSource">
          <el-option label="事件原始材料" value="EVENT" />
          <el-option label="学生自述" value="STUDENT_STATEMENT" />
          <el-option label="其他" value="OTHER" />
        </el-select>
      </el-form-item>
      <el-form-item
        v-if="uploadSource === 'STUDENT_STATEMENT'"
        label="自述学生"
        for="attachment-upload-student"
      >
        <el-select
          id="attachment-upload-student"
          v-model="uploadStudent"
          placeholder="可选，指定学生"
          clearable
        >
          <el-option
            v-for="student in event.students"
            :key="student.id"
            :label="`${student.name}（${student.student_number}）`"
            :value="student.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="关联处理记录（可选）" for="attachment-upload-record">
        <el-select
          id="attachment-upload-record"
          v-model="uploadRecord"
          placeholder="先传到事件，稍后再关联"
          clearable
        >
          <el-option
            v-for="record in event.records"
            :key="record.id"
            :label="recordOptionLabel(record)"
            :value="record.id"
          />
        </el-select>
      </el-form-item>
    </div>

    <div
      v-if="canWrite"
      class="attachment-dropzone"
      role="button"
      tabindex="0"
      aria-label="上传附件区域：点击选择文件、拖入文件，或聚焦后 Ctrl+V 粘贴截图"
      @click="chooseFiles"
      @keydown.enter.prevent="chooseFiles"
      @keydown.space.prevent="chooseFiles"
      @dragover.prevent
      @drop.prevent="onDrop"
      @paste="onPaste"
    >
      <span>点击选择文件、把文件拖到这里，或聚焦此处后按 Ctrl+V 粘贴微信截图。</span>
      <input
        ref="fileInput"
        class="hidden-file-input"
        type="file"
        multiple
        accept=".jpg,.jpeg,.png,.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.mp3,.m4a,.wav,.mp4"
        @change="onFilePicked"
      />
    </div>

    <div v-if="uploadQueue.length" class="upload-queue">
      <div class="upload-queue-head">
        <span>上传任务（{{ uploadQueue.length }}）</span>
        <el-button
          v-if="uploadQueue.some((item) => item.status === 'success')"
          link
          type="primary"
          @click="clearSuccessfulUploads"
          >清除已完成</el-button
        >
      </div>
      <div v-for="entry in uploadQueue" :key="entry.key" class="upload-entry">
        <div class="upload-entry-head">
          <span class="upload-entry-name">{{ entry.name }}</span>
          <span class="muted">{{ formatSize(entry.size) }}</span>
          <el-tag
            v-if="entry.status === 'success'"
            size="small"
            type="success"
            >已上传</el-tag
          >
          <el-tag
            v-else-if="entry.status === 'error'"
            size="small"
            type="danger"
            >失败</el-tag
          >
          <span v-else class="muted">{{ entry.progress }}%</span>
          <el-button
            v-if="entry.status === 'error' && canWrite"
            link
            type="primary"
            @click="retryUpload(entry)"
            >重试</el-button
          >
        </div>
        <el-progress
          v-if="entry.status === 'uploading' || entry.status === 'queued'"
          :percentage="entry.progress"
          :show-text="false"
          :stroke-width="5"
        />
        <p v-if="entry.status === 'error'" class="upload-error">{{ entry.error }}</p>
        <p v-if="entry.status === 'success'" class="muted">{{ entry.successMessage }}</p>
      </div>
    </div>

    <div class="attachment-filters">
      <el-form-item label="类型" for="attachment-filter-category">
        <el-select id="attachment-filter-category" v-model="filterCategory">
          <el-option
            v-for="item in categoryOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="材料来源" for="attachment-filter-source">
        <el-select id="attachment-filter-source" v-model="filterSource">
          <el-option
            v-for="item in sourceOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="学生" for="attachment-filter-student">
        <el-select
          id="attachment-filter-student"
          v-model="filterStudent"
          placeholder="全部学生"
          clearable
        >
          <el-option
            v-for="student in event.students"
            :key="student.id"
            :label="student.name"
            :value="student.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="处理记录" for="attachment-filter-record">
        <el-select
          id="attachment-filter-record"
          v-model="filterRecord"
          placeholder="全部记录"
          clearable
        >
          <el-option
            v-for="record in event.records"
            :key="record.id"
            :label="recordOptionLabel(record)"
            :value="record.id"
          />
        </el-select>
      </el-form-item>
      <el-button text @click="resetFilters">重置筛选</el-button>
    </div>

    <el-empty
      v-if="!event.attachments.length"
      :image-size="64"
      description="尚未上传附件"
    />
    <el-empty
      v-else-if="!filteredAttachments.length"
      :image-size="56"
      description="当前筛选条件下没有附件"
    >
      <el-button text @click="resetFilters">重置筛选</el-button>
    </el-empty>
    <div v-else class="attachment-grid">
      <div
        v-for="attachment in filteredAttachments"
        :key="attachment.id"
        class="attachment-item"
        :data-attachment-number="attachment.number"
      >
        <div class="attachment-preview">
          <img
            v-if="attachment.category === 'image'"
            :src="previewUrl(attachment)"
            :alt="`${attachment.number} ${attachment.original_name}`"
            :style="{ transform: `rotate(${attachment.rotation}deg)` }"
            loading="lazy"
            @click="openPreview(attachment)"
          />
          <div v-else class="attachment-kind">
            {{ attachment.category === "audio" ? "录音" : attachment.category === "video" ? "视频" : attachment.extension.toUpperCase() }}
          </div>
        </div>
        <div class="attachment-meta">
          <div class="attachment-title">
            <code>{{ attachment.number }}</code>
            <span>{{ attachment.original_name }}</span>
          </div>
          <p class="muted">
            {{ attachment.source_display }} · {{ formatSize(attachment.size) }}
            <template v-if="attachment.student_detail">
              · {{ attachment.student_detail.name }}
            </template>
          </p>
          <p v-if="attachment.record_details.length" class="attachment-links">
            关联：
            {{
              attachment.record_details
                .map(
                  (record) =>
                    `${record.record_type_display} ${
                      record.date_unknown || !record.actual_date
                        ? "日期待核实"
                        : record.actual_date
                    }`,
                )
                .join("；")
            }}
          </p>
          <p v-else class="muted">先挂在事件上，尚未关联处理记录</p>
          <div class="attachment-actions">
            <el-button
              link
              type="primary"
              @click="openPreview(attachment)"
              >预览</el-button
            >
            <a class="attachment-download" :href="downloadUrl(attachment)">下载原件</a>
            <template v-if="canWrite">
              <el-button link type="primary" @click="openLinkEditor(attachment)"
                >关联记录</el-button
              >
              <template v-if="attachment.category === 'image'">
                <el-button link type="primary" @click="rotateAttachment(attachment, -90)"
                  >左转</el-button
                >
                <el-button link type="primary" @click="rotateAttachment(attachment, 90)"
                  >右转</el-button
                >
              </template>
              <el-button link type="primary" @click="moveAttachment(attachment, -1)"
                >上移</el-button
              >
              <el-button link type="primary" @click="moveAttachment(attachment, 1)"
                >下移</el-button
              >
              <el-button link type="danger" @click="removeAttachment(attachment)"
                >删除</el-button
              >
            </template>
          </div>
        </div>
      </div>
    </div>

    <el-dialog
      v-model="linkDialog"
      title="编辑附件关联"
      width="560px"
      :close-on-click-modal="!linkSaving"
    >
      <el-alert
        v-if="linkError"
        :title="linkError"
        type="error"
        :closable="false"
        class="dialog-error"
      />
      <el-form label-position="top">
        <el-form-item label="材料来源" for="attachment-link-source">
          <el-select id="attachment-link-source" v-model="linkForm.source">
            <el-option label="事件原始材料" value="EVENT" />
            <el-option label="学生自述" value="STUDENT_STATEMENT" />
            <el-option label="其他" value="OTHER" />
          </el-select>
        </el-form-item>
        <el-form-item label="指定学生" for="attachment-link-student">
          <el-select
            id="attachment-link-student"
            v-model="linkForm.student"
            placeholder="可选"
            clearable
          >
            <el-option
              v-for="student in event.students"
              :key="student.id"
              :label="student.name"
              :value="student.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="关联处理记录">
          <el-checkbox-group v-model="linkForm.records">
            <el-checkbox
              v-for="record in event.records"
              :key="record.id"
              :value="record.id"
              class="record-checkbox"
              >{{ recordOptionLabel(record) }}</el-checkbox
            >
          </el-checkbox-group>
          <p v-if="!event.records.length" class="muted">当前事件尚无处理记录。</p>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="linkSaving" @click="linkDialog = false">取消</el-button>
        <el-button type="primary" :loading="linkSaving" @click="saveLinks"
          >保存关联</el-button
        >
      </template>
    </el-dialog>

    <el-dialog
      v-model="previewDialog"
      :title="
        previewAttachment
          ? `${previewAttachment.number} ${previewAttachment.original_name}`
          : '附件预览'
      "
      width="min(920px, 94vw)"
      top="4vh"
    >
      <div v-if="previewAttachment" class="preview-dialog-body">
        <img
          v-if="previewAttachment.category === 'image'"
          class="preview-image"
          :src="previewUrl(previewAttachment)"
          :alt="previewAttachment.original_name"
          :style="{ transform: `rotate(${previewAttachment.rotation}deg)` }"
        />
        <iframe
          v-else-if="previewIsPdf"
          class="preview-pdf"
          :src="previewUrl(previewAttachment)"
          :title="previewAttachment.original_name"
        />
        <div v-else-if="previewAttachment.category === 'audio' || previewAttachment.category === 'video'" class="preview-media-wrap">
          <audio
            v-if="previewAttachment.category === 'audio'"
            :key="previewAttachment.id"
            ref="previewMedia"
            controls
            :src="previewUrl(previewAttachment)"
            @loadedmetadata="onMediaReady"
          />
          <video
            v-else
            :key="previewAttachment.id"
            ref="previewMedia"
            controls
            :src="previewUrl(previewAttachment)"
            @loadedmetadata="onMediaReady"
          />
          <div class="media-speed">
            <span>播放速度</span>
            <el-button
              v-for="rate in [0.5, 1, 1.5, 2]"
              :key="rate"
              size="small"
              :type="playbackRate === rate ? 'primary' : 'default'"
              @click="applyPlaybackRate(rate)"
              >{{ rate }}×</el-button
            >
          </div>
          <p class="muted">如浏览器提示无法播放，可能是编码不受支持，请下载原件查看。</p>
        </div>
        <div v-else class="preview-office">
          <p>Office 文件暂不支持在线预览，可下载原件后用本机 Office 软件查看。</p>
          <p class="muted">
            格式：{{ previewAttachment.extension.toUpperCase() }} · 大小：{{
              formatSize(previewAttachment.size)
            }}
          </p>
        </div>
        <div class="preview-dialog-actions">
          <template v-if="previewAttachment.category === 'image' && canWrite">
            <el-button size="small" @click="rotateAttachment(previewAttachment, -90)"
              >左转</el-button
            >
            <el-button size="small" @click="rotateAttachment(previewAttachment, 90)"
              >右转</el-button
            >
          </template>
          <el-button size="small" :disabled="event.attachments.length < 2" @click="stepPreview(-1)"
            >上一份</el-button
          >
          <el-button size="small" :disabled="event.attachments.length < 2" @click="stepPreview(1)"
            >下一份</el-button
          >
          <a class="attachment-download" :href="downloadUrl(previewAttachment)"
            >下载原件</a
          >
        </div>
      </div>
    </el-dialog>
  </el-card>
</template>

<style scoped>
.attachments-card {
  margin-top: 16px;
}
.attachment-head-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.attachment-total {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.attachment-tip {
  margin-bottom: 12px;
}
.upload-options,
.attachment-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 8px 18px;
}
.upload-options :deep(.el-form-item),
.attachment-filters :deep(.el-form-item) {
  margin-bottom: 10px;
}
.upload-options :deep(.el-select) {
  width: 230px;
}
.attachment-filters :deep(.el-select) {
  width: 190px;
}
.attachment-dropzone {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 64px;
  margin-bottom: 12px;
  padding: 12px 18px;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px dashed var(--el-color-primary-light-5);
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  text-align: center;
}
.attachment-dropzone:focus-visible {
  outline: 2px solid var(--el-color-primary);
  outline-offset: 2px;
}
.hidden-file-input {
  display: none;
}
.upload-queue {
  margin-bottom: 14px;
  padding: 10px 12px;
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}
.upload-queue-head,
.upload-entry-head,
.upload-entry-head .muted {
  display: flex;
  align-items: center;
  gap: 10px;
}
.upload-queue-head {
  justify-content: space-between;
  font-size: 13px;
  font-weight: 600;
}
.upload-entry {
  margin-top: 8px;
}
.upload-entry-head {
  flex-wrap: wrap;
  font-size: 13px;
}
.upload-entry-name {
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.upload-error {
  margin-top: 4px;
  color: var(--el-color-danger);
  font-size: 12px;
}
.attachment-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 12px;
}
.attachment-item {
  display: flex;
  gap: 12px;
  min-width: 0;
  padding: 10px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
}
.attachment-preview {
  flex: 0 0 92px;
  width: 92px;
  height: 78px;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--el-fill-color-light);
  border-radius: 4px;
}
.attachment-preview img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  cursor: zoom-in;
  transition: transform 0.15s ease;
}
.attachment-kind {
  color: var(--el-text-color-secondary);
  font-size: 14px;
  font-weight: 600;
}
.attachment-meta {
  min-width: 0;
  flex: 1;
}
.attachment-title {
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  word-break: break-all;
}
.attachment-title code {
  color: var(--el-color-primary);
  white-space: nowrap;
}
.attachment-links {
  color: var(--el-text-color-regular);
  font-size: 12px;
  line-height: 1.45;
}
.attachment-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  margin-top: 6px;
}
.attachment-actions :deep(.el-button + .el-button) {
  margin-left: 0;
}
.attachment-download {
  color: var(--el-color-primary);
  font-size: 13px;
  text-decoration: none;
}
.attachment-download:hover {
  text-decoration: underline;
}
.record-checkbox {
  display: flex;
  width: 100%;
  margin-right: 0;
}
.preview-dialog-body {
  text-align: center;
}
.preview-image {
  display: block;
  max-width: 100%;
  max-height: 68vh;
  margin: 0 auto;
  object-fit: contain;
  transition: transform 0.15s ease;
}
.preview-pdf {
  width: 100%;
  height: 68vh;
  border: 1px solid var(--el-border-color-lighter);
}
.preview-media-wrap {
  padding: 12px 0;
}
.preview-media-wrap audio,
.preview-media-wrap video {
  width: 100%;
  max-height: 64vh;
}
.media-speed {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
}
.preview-office {
  padding: 28px 12px;
}
.preview-dialog-actions {
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}
@media (max-width: 900px) {
  .attachment-grid {
    grid-template-columns: 1fr;
  }
}
</style>
