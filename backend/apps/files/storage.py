import hashlib
import mimetypes
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.utils.text import get_valid_filename


ALLOWED_EXTENSIONS = {
    "image": {"jpg", "jpeg", "png"},
    "document": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx"},
    "audio": {"mp3", "m4a", "wav"},
    "video": {"mp4"},
}
EXTENSION_CATEGORY = {
    extension: category
    for category, extensions in ALLOWED_EXTENSIONS.items()
    for extension in extensions
}
EXTENSION_CONTENT_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "wav": "audio/wav",
    "mp4": "video/mp4",
}


class AttachmentStorageError(Exception):
    pass


class UnsupportedAttachmentType(AttachmentStorageError):
    pass


class AttachmentTooLarge(AttachmentStorageError):
    pass


def attachments_root():
    root = settings.DATA_DIR / "attachments"
    root.mkdir(parents=True, exist_ok=True)
    return root


def attachment_path(relative_path):
    root = attachments_root().resolve()
    target = (root / relative_path).resolve()
    if target != root and root not in target.parents:
        raise AttachmentStorageError("附件路径无效。")
    return target


def safe_original_name(name):
    name = (name or "").replace("\\", "/").split("/")[-1].strip()
    name = "".join(ch for ch in name if ch not in "\x00\r\n")
    if not name:
        name = "未命名附件"
    if len(name) > 255:
        suffix = Path(name).suffix
        name = name[: 255 - len(suffix)] + suffix
    return name


def extension_of(name):
    suffix = Path(name).suffix.lower().lstrip(".")
    return suffix


def validate_upload_name(name):
    extension = extension_of(name)
    category = EXTENSION_CATEGORY.get(extension)
    if not category:
        raise UnsupportedAttachmentType(
            "不支持该附件格式；仅支持图片、PDF/Office、音频和 MP4 视频。"
        )
    return extension, category


def max_attachment_bytes():
    return int(
        getattr(settings, "MAX_ATTACHMENT_BYTES", 50 * 1024 * 1024)
    )


def save_upload(uploaded_file, event_id):
    original_name = safe_original_name(uploaded_file.name)
    extension, category = validate_upload_name(original_name)
    if uploaded_file.size is None:
        raise AttachmentStorageError("无法读取上传文件大小。")
    if uploaded_file.size <= 0:
        raise AttachmentStorageError("不能上传空文件。")
    if uploaded_file.size > max_attachment_bytes():
        limit_mb = max_attachment_bytes() // (1024 * 1024)
        raise AttachmentTooLarge(f"单个附件不能超过 {limit_mb} MB。")
    digest = hashlib.sha256()
    relative_path = f"events/{event_id}/{uuid.uuid4().hex}.{extension}"
    target = attachment_path(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    try:
        with partial.open("wb") as output:
            for chunk in uploaded_file.chunks():
                digest.update(chunk)
                output.write(chunk)
        os.replace(partial, target)
    except Exception:
        try:
            partial.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    content_type = EXTENSION_CONTENT_TYPES.get(
        extension, mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    )
    return {
        "original_name": original_name,
        "extension": extension,
        "relative_path": relative_path,
        "size": uploaded_file.size,
        "sha256": digest.hexdigest(),
        "content_type": content_type,
        "category": category,
    }


def delete_file(relative_path):
    try:
        attachment_path(relative_path).unlink(missing_ok=True)
    except OSError:
        pass


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
