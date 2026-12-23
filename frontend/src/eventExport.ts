import axios from "axios";
import { ElMessage } from "element-plus";
import { api, errorMessage } from "./api";

function filenameFromDisposition(header: unknown, fallback: string) {
  if (typeof header !== "string") return fallback;
  const utf8 = header.match(/filename\*\s*=\s*([^;]+)/i);
  if (utf8) {
    const value = utf8[1].trim().replace(/^"|"$/g, "");
    const encoded = value.split("''").slice(1).join("''") || value;
    try {
      return decodeURIComponent(encoded);
    } catch {
      return encoded;
    }
  }
  const plain = header.match(/filename\s*=\s*"?([^";]+)"?/i);
  return plain ? plain[1] : fallback;
}

async function readableExportError(error: unknown) {
  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      const parsed = JSON.parse(await error.response.data.text());
      return parsed.message || "导出失败，请稍后重试。";
    } catch {
      return "导出失败，请稍后重试。";
    }
  }
  return errorMessage(error);
}

/** Download the whole event package: records, notifications, todos and originals. */
export async function downloadEventPackage(
  classId: string,
  eventId: string,
): Promise<string | null> {
  try {
    const response = await api.post(
      `classes/${classId}/events/${eventId}/exports/`,
      {},
      { responseType: "blob", timeout: 0 },
    );
    const filename = filenameFromDisposition(
      response.headers["content-disposition"],
      `${eventId}_事件完整材料.zip`,
    );
    const contentType = response.headers["content-type"];
    const blob =
      response.data instanceof Blob
        ? response.data
        : new Blob([response.data], {
            type:
              typeof contentType === "string"
                ? contentType
                : "application/octet-stream",
          });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    ElMessage.success(`已导出整件事件：${filename}`);
    return filename;
  } catch (error) {
    ElMessage.error(await readableExportError(error));
    return null;
  }
}
