import { readFileSync, statSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve } from "node:path";
import { expect, test, type Locator, type Route } from "@playwright/test";

test("default login, class lifecycle, password changes and read-only account", async ({
  page,
}) => {
  test.setTimeout(60_000);
  const unauthorizedResponses: string[] = [];
  page.on("response", (response) => {
    if (response.status() === 401) unauthorizedResponses.push(response.url());
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "登录工作空间" }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "设置工作账号" })).toHaveCount(
    0,
  );
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page.getByLabel("密码", { exact: true }).fill("admin123456");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("button", { name: "新建班级" }).click();
  await page.getByLabel("班级名称", { exact: true }).fill("测试一班");
  await page.getByLabel("班级备注", { exact: true }).fill("仅管理员可见的备注");
  await page.getByRole("button", { name: "保存班级" }).click();
  await expect(
    page.getByRole("heading", { name: "测试一班", level: 3 }),
  ).toBeVisible();
  await page.getByRole("button", { name: "新建班级" }).click();
  await page.getByLabel("班级名称", { exact: true }).fill("测试二班");
  await page.getByRole("button", { name: "保存班级" }).click();
  await expect(
    page.getByRole("heading", { name: "测试二班", level: 2 }),
  ).toBeVisible();
  const first = page
    .locator(".class-card")
    .filter({ has: page.getByRole("heading", { name: "测试一班" }) });
  await first.getByRole("button", { name: "选择班级" }).click();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "测试一班", level: 2 }),
  ).toBeVisible();
  await first.getByRole("button", { name: "更多" }).click();
  await page.getByRole("menuitem", { name: "编辑", exact: true }).click();
  await page.getByLabel("班级名称", { exact: true }).fill("测试一班改名");
  await page.getByRole("button", { name: "保存班级" }).click();
  await expect(
    page.getByRole("heading", { name: "测试一班改名", level: 3 }),
  ).toBeVisible();
  const renamed = page.locator(".class-card").filter({
    has: page.getByRole("heading", { name: "测试一班改名", level: 3 }),
  });
  await renamed.getByRole("button", { name: "更多" }).click();
  await page.getByRole("menuitem", { name: "归档", exact: true }).click();
  await page.getByRole("button", { name: "确认", exact: true }).click();
  await page.getByRole("tab", { name: "已归档" }).click();
  await expect(renamed).toBeVisible();
  await renamed.getByRole("button", { name: "更多" }).click();
  await page.getByRole("menuitem", { name: "恢复", exact: true }).click();
  await page.getByRole("button", { name: "确认", exact: true }).click();
  await page.getByRole("tab", { name: "使用中" }).click();
  await expect(renamed).toBeVisible();

  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  await expect(
    page.getByRole("heading", { name: "学生花名册", level: 1 }),
  ).toBeVisible();
  await page.getByRole("button", { name: "新增学生", exact: true }).click();
  await page.getByLabel("学号", { exact: true }).fill("00123");
  await page.getByLabel("姓名", { exact: true }).fill("张三");
  await page
    .getByRole("dialog", { name: "新增学生" })
    .getByText("半走读", { exact: true })
    .click();
  await page
    .getByRole("dialog", { name: "新增学生" })
    .locator(".el-switch")
    .click();
  await page.getByRole("button", { name: "保存学生", exact: true }).click();
  const studentRow = page
    .getByRole("row")
    .filter({ hasText: "00123" });
  await expect(studentRow).toContainText("张三");
  await expect(studentRow).toContainText("半走读");
  await expect(studentRow).toContainText("已标记");
  await page.getByLabel("按姓名或学号搜索").fill("张");
  await expect(studentRow).toBeVisible();
  await page.getByLabel("按姓名或学号搜索").fill("不存在");
  await expect(page.getByText("没有找到匹配的学生")).toBeVisible();
  await page.getByLabel("按姓名或学号搜索").fill("");
  await studentRow.getByRole("button", { name: "编辑", exact: true }).click();
  await page.getByLabel("姓名", { exact: true }).fill("张三丰");
  await page.getByRole("button", { name: "保存学生", exact: true }).click();
  await expect(studentRow).toContainText("张三丰");

  await page.getByRole("menuitem", { name: "班级管理" }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  const protectedClass = page.locator(".class-card").filter({
    has: page.getByRole("heading", { name: "测试一班改名", level: 3 }),
  });
  await protectedClass.getByRole("button", { name: "更多" }).click();
  await page.getByRole("menuitem", { name: "删除", exact: true }).click();
  await expect(page.getByText("无法删除班级", { exact: true })).toBeVisible();
  await expect(page.getByText(/仍有 1 名学生/)).toBeVisible();
  await page.getByRole("button", { name: "知道了", exact: true }).click();
  await expect(protectedClass).toBeVisible();

  await page.getByRole("button", { name: "修改密码", exact: true }).click();
  await page.getByLabel("原密码", { exact: true }).fill("admin123456");
  await page
    .getByLabel("新密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page
    .getByLabel("确认新密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "保存密码", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "修改密码" })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("button", { name: "退出登录" }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page.getByLabel("密码", { exact: true }).fill("user123456");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
  await expect(page.getByText("用户 · 只读", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "新建班级" })).toHaveCount(0);
  await expect(page.getByText("仅管理员可见的备注")).toHaveCount(0);
  await renamed.getByRole("button", { name: "选择班级", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "测试一班改名", level: 2 }),
  ).toBeVisible();
  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  await expect(page.getByRole("heading", { name: "学生花名册" })).toBeVisible();
  const publicStudentRow = page.getByRole("row").filter({ hasText: "00123" });
  await expect(publicStudentRow).toContainText("张三丰");
  await expect(publicStudentRow).toContainText("半走读");
  await expect(page.getByRole("button", { name: "新增学生" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "编辑", exact: true })).toHaveCount(
    0,
  );
  await expect(page.getByRole("columnheader", { name: "课间餐" })).toHaveCount(0);
  const rejected = await page.evaluate(async () => {
    const session = await fetch("/api/auth/session/").then((response) =>
      response.json(),
    );
    return fetch("/api/classes/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": session.csrf_token,
      },
      body: JSON.stringify({ name: "越权班级" }),
    }).then((response) => response.status);
  });
  expect(rejected).toBe(403);
  const rejectedStudent = await page.evaluate(async () => {
    const session = await fetch("/api/auth/session/").then((response) =>
      response.json(),
    );
    const classes = await fetch("/api/classes/").then((response) =>
      response.json(),
    );
    return fetch(`/api/classes/${classes.results[0].id}/students/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": session.csrf_token,
      },
      body: JSON.stringify({
        student_number: "999",
        name: "越权学生",
        boarding: "DAY",
      }),
    }).then((response) => response.status);
  });
  expect(rejectedStudent).toBe(403);
  await page.screenshot({
    path: "test-results/classes-user.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("button", { name: "修改密码", exact: true }).click();
  await page.getByLabel("原密码", { exact: true }).fill("user123456");
  await page
    .getByLabel("新密码", { exact: true })
    .fill("New-User-Password-852!");
  await page
    .getByLabel("确认新密码", { exact: true })
    .fill("New-User-Password-852!");
  await page.getByRole("button", { name: "保存密码", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "修改密码" })).toHaveCount(0);
  await page.getByRole("button", { name: "退出登录" }).click();
  await expect(page).toHaveURL(/login$/);
  await page.goto("/classes");
  await expect(
    page.getByRole("heading", { name: "登录工作空间" }),
  ).toBeVisible();
  expect(unauthorizedResponses).toEqual([]);
});

test("both roles can sign in again with their changed passwords", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("button", { name: "退出登录" }).click();
  await expect(page).toHaveURL(/login$/);
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page.getByLabel("密码", { exact: true }).fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
});

test("event core: register, timeline, four-state notification, todos and close guidance", async ({
  page,
}) => {
  test.setTimeout(120_000);
  async function chooseOption(text: string) {
    await page
      .locator(".el-select-dropdown__item:visible")
      .filter({ hasText: text })
      .first()
      .click({ timeout: 5000 });
  }
  function selectRoot(dialog: Locator, inputId: string) {
    return dialog
      .locator(`.el-form-item:has(label[for="${inputId}"]) .el-select__wrapper`)
      .first();
  }
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();

  await page.getByRole("button", { name: "新建班级" }).click();
  await page.getByLabel("班级名称", { exact: true }).fill("事件测试班");
  await page.getByRole("button", { name: "保存班级" }).click();
  await expect(
    page.getByRole("heading", { name: "事件测试班", level: 2 }),
  ).toBeVisible();

  const ids = await page.evaluate(async () => {
    const session = await fetch("/api/auth/session/").then((response) =>
      response.json(),
    );
    const classes = await fetch("/api/classes/").then((response) =>
      response.json(),
    );
    const classroom = classes.results.find(
      (item: { name: string }) => item.name === "事件测试班",
    );
    const headers = {
      "Content-Type": "application/json",
      "X-CSRFToken": session.csrf_token,
    };
    const first = await fetch(
      `/api/classes/${classroom.id}/students/`,
      {
        method: "POST",
        headers,
        body: JSON.stringify({
          student_number: "E001",
          name: "事件学生甲",
          boarding: "DAY",
        }),
      },
    ).then((response) => response.json());
    const second = await fetch(
      `/api/classes/${classroom.id}/students/`,
      {
        method: "POST",
        headers,
        body: JSON.stringify({
          student_number: "E002",
          name: "事件学生乙",
          boarding: "BOARDING",
        }),
      },
    ).then((response) => response.json());
    return { classId: classroom.id, first: first.id, second: second.id };
  });
  expect(ids.first).toBeTruthy();
  expect(ids.second).toBeTruthy();

  await page.getByRole("menuitem", { name: "事件管理" }).click();
  await expect(
    page.getByRole("heading", { name: "事件管理", level: 1 }),
  ).toBeVisible();
  await page.getByRole("button", { name: "记录事件", exact: true }).click();
  const eventDialog = page.getByRole("dialog", { name: "登记事件" });
  await eventDialog.locator("#event-title").fill("课间同学矛盾事件");
  await eventDialog.getByText("日期待核实", { exact: true }).click();
  await selectRoot(eventDialog, "event-period").click();
  await chooseOption("下午");
  await selectRoot(eventDialog, "event-type").click();
  await chooseOption("同学矛盾");
  await selectRoot(eventDialog, "event-students").click();
  await chooseOption("事件学生甲（E001）");
  await chooseOption("事件学生乙（E002）");
  await eventDialog.getByRole("heading", { name: "登记事件" }).click();
  await eventDialog
    .locator("#event-description")
    .fill("事件学生甲反映与事件学生乙发生争执，老师到场了解情况。");
  await eventDialog.getByRole("button", { name: "保存事件", exact: true }).click();
  await expect(page.getByRole("heading", { name: "事件详情" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "课间同学矛盾事件", level: 2 }),
  ).toBeVisible();
  await expect(page.locator(".summary-card")).toContainText("跟进中");
  await expect(page.locator(".summary-card")).toContainText("日期待核实");

  await page
    .getByRole("button", { name: "追加记录", exact: true })
    .first()
    .click();
  const recordDialog = page.getByRole("dialog", { name: "追加处理记录" });
  await recordDialog.getByText("日期待核实", { exact: true }).click();
  await selectRoot(recordDialog, "record-students").click();
  await chooseOption("事件学生甲（E001）");
  await recordDialog.getByRole("heading", { name: "追加处理记录" }).click();
  await recordDialog
    .locator("#record-content")
    .fill("老师与事件学生甲谈话，了解情况");
  await recordDialog
    .locator("#record-feedback")
    .fill("学生愿意说明经过，并同意向同学道歉");
  await recordDialog.getByRole("button", { name: "保存记录", exact: true }).click();
  await expect(
    page
      .locator(".timeline-card")
      .getByText("老师与事件学生甲谈话，了解情况", { exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: "添加通知", exact: true }).click();
  const notificationDialog = page.getByRole("dialog", { name: "添加通知对象" });
  await selectRoot(notificationDialog, "notification-student").click();
  await chooseOption("事件学生甲（E001）");
  await notificationDialog
    .locator("#notification-content")
    .fill("尚未联系家长");
  await notificationDialog
    .getByRole("button", { name: "保存通知", exact: true })
    .click();
  const notificationItem = page
    .locator(".side-item")
    .filter({ hasText: "事件学生甲 · 父亲" });
  await expect(notificationItem).toContainText("待通知");
  await notificationItem
    .getByRole("button", { name: "编辑", exact: true })
    .click();
  const editNotificationDialog = page.getByRole("dialog", {
    name: "编辑通知对象",
  });
  await selectRoot(editNotificationDialog, "notification-state").click();
  await chooseOption("已尝试联系");
  await editNotificationDialog
    .locator("#notification-content")
    .fill("电话未接通，准备明天再联系");
  await editNotificationDialog
    .getByRole("button", { name: "保存通知", exact: true })
    .click();
  await expect(notificationItem).toContainText("已尝试联系");
  await expect(notificationItem).toContainText("电话未接通，准备明天再联系");
  await expect(page.locator(".summary-card")).toContainText("跟进中");

  async function addTodo(title: string) {
    await page.getByRole("button", { name: "新增待办", exact: true }).click();
    const todoDialog = page.getByRole("dialog", { name: "新增待办" });
    await todoDialog.locator("#todo-title").fill(title);
    await todoDialog.getByRole("button", { name: "保存待办", exact: true }).click();
    await expect(
      page.locator(".side-item.todo-item").filter({ hasText: title }),
    ).toContainText("无期限");
  }
  async function completeTodo(title: string) {
    const item = page
      .locator(".side-item.todo-item")
      .filter({ hasText: title });
    await item.getByRole("button", { name: "完成", exact: true }).click();
  }

  await addTodo("跟进家长反馈");
  await addTodo("回访学生情况");
  await page.getByRole("menuitem", { name: "待办事项" }).click();
  await expect(
    page.getByRole("heading", { name: "待办事项", level: 1 }),
  ).toBeVisible();
  const overviewTodo = page
    .getByRole("row")
    .filter({ hasText: "跟进家长反馈" });
  await expect(overviewTodo).toContainText("无期限");
  await overviewTodo.getByRole("button", { name: "完成", exact: true }).click();
  await expect(overviewTodo).toHaveCount(0);
  const otherOverviewTodo = page
    .getByRole("row")
    .filter({ hasText: "回访学生情况" });
  await otherOverviewTodo
    .getByRole("button", { name: "事件详情", exact: true })
    .click();
  await expect(page.getByRole("heading", { name: "事件详情" })).toBeVisible();
  await expect(
    page.locator(".side-item.todo-item").filter({ hasText: "跟进家长反馈" }),
  ).toContainText("已完成");
  await expect(page.getByRole("dialog", { name: "待办已全部完成" })).toHaveCount(
    0,
  );
  await completeTodo("回访学生情况");
  let processDialog = page.getByRole("dialog", { name: "待办已全部完成" });
  await expect(processDialog).toBeVisible();
  await expect(processDialog).toContainText("老师与事件学生甲谈话，了解情况");
  await expect(processDialog).toContainText("跟进家长反馈");
  await processDialog
    .getByRole("button", { name: "暂不结案，查看事件详情", exact: true })
    .click();
  await expect(processDialog).toHaveCount(0);
  await expect(page.locator(".summary-card")).toContainText("跟进中");

  await addTodo("最终复核");
  await completeTodo("最终复核");
  processDialog = page.getByRole("dialog", { name: "待办已全部完成" });
  await expect(processDialog).toBeVisible();
  await processDialog.getByLabel("处理结果").fill("已与家长确认，事件处理完毕");
  await processDialog
    .getByRole("button", { name: "直接结案", exact: true })
    .click();
  await expect(processDialog).toHaveCount(0);
  await expect(page.locator(".summary-card")).toContainText("已结案");
  await expect(page.locator(".summary-card")).toContainText(
    "已与家长确认，事件处理完毕",
  );

  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  await expect(
    page.getByRole("heading", { name: "学生花名册", level: 1 }),
  ).toBeVisible();
  const studentRow = page.getByRole("row").filter({ hasText: "E001" });
  await studentRow.getByRole("button", { name: "事件历史", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "学生历史事件", level: 1 }),
  ).toBeVisible();
  await expect(page.getByText("课间同学矛盾事件")).toBeVisible();
  await page.getByText("按时间", { exact: true }).click();
  await expect(
    page.getByText("老师与事件学生甲谈话，了解情况"),
  ).toBeVisible();

  await page.getByRole("button", { name: "退出登录", exact: true }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "事件管理" })).toHaveCount(0);
  await expect(page.getByRole("menuitem", { name: "待办事项" })).toHaveCount(0);
  await page.goto("/events");
  await expect(page).toHaveURL(/classes$/);
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
});

test("layout keeps the top bar and sidebar fixed while only content scrolls", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width: 1280, height: 520 });
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("menuitem", { name: "事件管理" }).click();
  await expect(page.getByRole("heading", { name: "事件管理", level: 1 })).toBeVisible();
  const eventRow = page.getByRole("row").filter({ hasText: "课间同学矛盾事件" });
  await expect(eventRow).toBeVisible();
  await eventRow.getByRole("button", { name: "查看详情", exact: true }).click();
  await expect(page.getByRole("heading", { name: "事件详情" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "课间同学矛盾事件", level: 2 }),
  ).toBeVisible();

  await page.evaluate(() => {
    const content = document.querySelector<HTMLElement>(".content");
    if (content) content.scrollTop = 0;
  });
  await page.waitForFunction(() => {
    const content = document.querySelector<HTMLElement>(".content");
    return Boolean(content && content.scrollHeight > content.clientHeight + 80);
  });
  const measure = () =>
    page.evaluate(() => {
      const topbar = document.querySelector<HTMLElement>(".topbar")!;
      const sidebar = document.querySelector<HTMLElement>(".sidebar")!;
      const content = document.querySelector<HTMLElement>(".content")!;
      const topRect = topbar.getBoundingClientRect();
      const sideRect = sidebar.getBoundingClientRect();
      const contentRect = content.getBoundingClientRect();
      return {
        topTop: topRect.top,
        sideTop: sideRect.top,
        sideHeight: sideRect.height,
        contentTop: contentRect.top,
        contentScrollTop: content.scrollTop,
        contentScrollHeight: content.scrollHeight,
        contentClientHeight: content.clientHeight,
        docScrollHeight: document.documentElement.scrollHeight,
        windowHeight: window.innerHeight,
        windowScrollY: window.scrollY,
        contentOverflowY: getComputedStyle(content).overflowY,
      };
    });
  const before = await measure();
  expect(before.contentScrollHeight).toBeGreaterThan(before.contentClientHeight + 80);
  expect(before.contentOverflowY).toBe("auto");
  expect(before.docScrollHeight).toBeLessThanOrEqual(before.windowHeight);
  expect(before.contentScrollTop).toBe(0);

  await page.evaluate(() => {
    const content = document.querySelector<HTMLElement>(".content")!;
    content.scrollTop = content.scrollHeight;
  });
  await page.waitForTimeout(100);
  const after = await measure();
  expect(after.contentScrollTop).toBeGreaterThan(0);
  expect(after.windowScrollY).toBe(0);
  expect(after.topTop).toBe(before.topTop);
  expect(after.sideTop).toBe(before.sideTop);
  expect(after.sideHeight).toBe(before.sideHeight);
  expect(after.contentTop).toBe(before.contentTop);
  expect(after.docScrollHeight).toBeLessThanOrEqual(after.windowHeight);
});

test("attachments: upload, retry, rotate, preview, link record and direct whole-event export", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const png = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2n7sAAAAASUVORK5CYII=",
    "base64",
  );
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("menuitem", { name: "事件管理" }).click();
  await expect(page.getByRole("heading", { name: "事件管理", level: 1 })).toBeVisible();
  const row = page.getByRole("row").filter({ hasText: "课间同学矛盾事件" });
  await row.getByRole("button", { name: "查看详情", exact: true }).click();
  await expect(page.getByRole("heading", { name: "事件详情" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "课间同学矛盾事件", level: 2 }),
  ).toBeVisible();

  const fileInput = page.locator(".attachments-card input[type=file]");
  await fileInput.setInputFiles([
    { name: "现场照片.png", mimeType: "image/png", buffer: png },
    {
      name: "家长沟通.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"),
    },
  ]);
  await expect(page.locator(".attachment-item")).toHaveCount(2, { timeout: 15000 });
  const card1 = page.locator('.attachment-item[data-attachment-number="A001"]');
  const card2 = page.locator('.attachment-item[data-attachment-number="A002"]');
  await expect(card1).toContainText("现场照片.png");
  await expect(card2).toContainText("家长沟通.pdf");
  await expect(card1.locator("img")).toBeVisible();

  await fileInput.setInputFiles([
    { name: "程序.exe", mimeType: "application/octet-stream", buffer: Buffer.from("bad") },
  ]);
  const badEntry = page.locator(".upload-entry").filter({ hasText: "程序.exe" });
  await expect(badEntry).toContainText("失败");
  await expect(badEntry).toContainText("不支持该附件格式");
  await expect(badEntry.getByRole("button", { name: "重试", exact: true })).toBeVisible();

  let aborted = false;
  const routePattern = "**/attachments/";
  const abortFirst = async (route: Route) => {
    if (route.request().method() === "POST" && !aborted) {
      aborted = true;
      await route.abort();
    } else {
      await route.continue();
    }
  };
  await page.route(routePattern, abortFirst);
  await fileInput.setInputFiles([
    {
      name: "回访截图.png",
      mimeType: "image/png",
      buffer: Buffer.concat([png, Buffer.from("retry")]),
    },
  ]);
  const retryEntry = page.locator(".upload-entry").filter({ hasText: "回访截图.png" });
  await expect(retryEntry).toContainText("失败", { timeout: 10000 });
  await page.unroute(routePattern, abortFirst);
  await retryEntry.getByRole("button", { name: "重试", exact: true }).click();
  await expect(page.locator(".attachment-item")).toHaveCount(3, { timeout: 15000 });
  const card3 = page.locator('.attachment-item[data-attachment-number="A003"]');
  await expect(card3).toContainText("回访截图.png");

  await card1.getByRole("button", { name: "右转", exact: true }).click();
  await expect(card1.locator("img")).toHaveAttribute("style", /rotate\(90deg\)/, {
    timeout: 10000,
  });
  await card1.getByRole("button", { name: "预览", exact: true }).click();
  const previewDialog = page.getByRole("dialog", { name: /A001 现场照片\.png/ });
  await expect(previewDialog).toBeVisible();
  await expect(previewDialog.locator(".preview-image")).toHaveAttribute(
    "style",
    /rotate\(90deg\)/,
  );
  await page.keyboard.press("Escape");
  await expect(previewDialog).toHaveCount(0);

  await card2.getByRole("button", { name: "预览", exact: true }).click();
  const pdfDialog = page.getByRole("dialog", { name: /A002 家长沟通\.pdf/ });
  await expect(pdfDialog.locator("iframe.preview-pdf")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(pdfDialog).toHaveCount(0);

  await card1.getByRole("button", { name: "关联记录", exact: true }).click();
  const linkDialog = page.getByRole("dialog", { name: "编辑附件关联" });
  await linkDialog.locator(".record-checkbox").first().click();
  await linkDialog.getByRole("button", { name: "保存关联", exact: true }).click();
  await expect(linkDialog).toHaveCount(0);
  await expect(card1).toContainText("学生谈话");
  await expect(card1).toContainText("现场照片.png");

  await expect(page.getByRole("button", { name: "导出材料", exact: true })).toHaveCount(0);
  await expect(page.getByText("选定材料", { exact: true })).toHaveCount(0);
  const exportWait = page.waitForEvent("download");
  await page.getByRole("button", { name: "导出整件事件", exact: true }).click();
  const packageDownload = await exportWait;
  expect(packageDownload.suggestedFilename()).toContain("完整材料");
  expect(packageDownload.suggestedFilename()).toMatch(/\.zip$/);
  expect(statSync(await packageDownload.path()).size).toBeGreaterThan(500);
  await expect(page.getByRole("dialog", { name: "导出材料" })).toHaveCount(0);

  await page.getByRole("menuitem", { name: "事件管理" }).click();
  await expect(page.getByRole("heading", { name: "事件管理", level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "导出班级材料", exact: true })).toHaveCount(0);
  const rowExportWait = page.waitForEvent("download");
  await page
    .getByRole("row")
    .filter({ hasText: "课间同学矛盾事件" })
    .getByRole("button", { name: "导出", exact: true })
    .click();
  const rowPackage = await rowExportWait;
  expect(rowPackage.suggestedFilename()).toContain("完整材料");
  expect(rowPackage.suggestedFilename()).toMatch(/\.zip$/);
  expect(statSync(await rowPackage.path()).size).toBeGreaterThan(500);
});

test("parent info: create collection batch and edit one student response", async ({
  page,
}) => {
  test.setTimeout(90_000);
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("menuitem", { name: "家长信息" }).click();
  await expect(page.getByRole("heading", { name: "家长信息", level: 1 })).toBeVisible();
  await page.getByRole("button", { name: "新建批次", exact: true }).click();
  await page.getByLabel("批次名称", { exact: true }).fill("家长信息收集");
  await page.getByRole("button", { name: "保存批次", exact: true }).click();
  await expect(page.getByText("家长信息收集（0 条）").first()).toBeVisible();

  await page.getByRole("button", { name: "新增家长信息", exact: true }).first().click();
  const dialog = page.getByRole("dialog", { name: "家长信息" });
  await dialog.locator("#parent-response-student").click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生甲" })
    .first()
    .click();
  await dialog.locator("#parent-response-fill-person").fill("家长甲");
  await dialog.locator("#parent-response-gender").fill("女");
  await dialog.locator("#parent-response-psych").fill("不需要");
  await dialog.getByRole("button", { name: "保存家长信息", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByText("家长甲")).toBeVisible();
  await expect(
    page.locator(".el-table__body").getByText("事件学生甲", { exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: "新增家长信息", exact: true }).first().click();
  const secondDialog = page.getByRole("dialog", { name: "家长信息" });
  await secondDialog.locator("#parent-response-student").click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生乙" })
    .first()
    .click();
  await secondDialog.locator("#parent-response-fill-person").fill("家长乙");
  await secondDialog.locator("#parent-response-gender").fill("男");
  await secondDialog.locator("#parent-response-psych").fill("需要");
  await secondDialog
    .getByRole("button", { name: "保存家长信息", exact: true })
    .click();
  await expect(secondDialog).toHaveCount(0);
  await expect(page.locator(".el-table__body tbody tr")).toHaveCount(2);

  await page
    .locator("#parent-filter-psych")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: /^需要$/ })
    .first()
    .click();
  await expect(page.locator(".el-table__body tbody tr")).toHaveCount(1);
  await expect(page.locator(".el-table__body")).toContainText("家长乙");
  await expect(page.locator(".el-table__body")).not.toContainText("家长甲");

  await page
    .locator("#parent-filter-psych")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: /^不需要$/ })
    .first()
    .click();
  await expect(page.locator(".el-table__body tbody tr")).toHaveCount(1);
  await expect(page.locator(".el-table__body")).toContainText("家长甲");

  await page.getByRole("button", { name: "退出登录", exact: true }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
  await expect(page.getByRole("menuitem", { name: "家长信息" })).toHaveCount(0);
  await page.goto("/parent-info");
  await expect(page).toHaveURL(/classes$/);
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
});

test("class affairs: maintain roles, items, duty, seats, dorm beds and courses then export original sheets", async ({
  page,
}) => {
  test.setTimeout(90_000);
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("menuitem", { name: "班务管理" }).click();
  await expect(page.getByRole("heading", { name: "班务管理", level: 1 })).toBeVisible();

  await page.getByRole("button", { name: "新增岗位", exact: true }).click();
  const roleDialog = page.getByRole("dialog", { name: "新增岗位" });
  await roleDialog.locator("#role-name").fill("班长");
  await roleDialog
    .locator("#role-students")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生甲" })
    .first()
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生乙" })
    .first()
    .click();
  await roleDialog.getByRole("heading", { name: "新增岗位" }).click();
  await roleDialog.locator(".el-form-item").filter({ hasText: "备注" }).locator("input").fill("管理员私有班干备注");
  await roleDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(roleDialog).toHaveCount(0);
  const roleCard = page.locator(".role-card").filter({ hasText: "班长" });
  await expect(roleCard).toHaveCount(1);
  await expect(roleCard).toContainText("事件学生甲");
  await expect(roleCard).toContainText("事件学生乙");
  const roleDelete = roleCard.getByRole("button", { name: "删除", exact: true });
  const roleBeforeHover = await roleCard.boundingBox();
  await expect(roleDelete).toBeHidden();
  await roleCard.hover();
  await expect(roleDelete).toBeVisible();
  const roleAfterHover = await roleCard.boundingBox();
  expect(roleAfterHover!.height).toBe(roleBeforeHover!.height);
  const roleDeleteBox = await roleDelete.boundingBox();
  expect(roleDeleteBox!.width).toBeLessThanOrEqual(24);
  expect((await roleDelete.innerText()).trim()).toBe("");
  expect(roleDeleteBox!.x).toBeGreaterThan(
    roleAfterHover!.x + roleAfterHover!.width / 2,
  );
  await roleCard.dblclick();
  const editRoleDialog = page.getByRole("dialog", { name: "编辑岗位" });
  await expect(editRoleDialog).toBeVisible();
  await expect(editRoleDialog.locator("#role-name")).toHaveValue("班长");
  await expect(editRoleDialog.getByText("事件学生甲（E001）", { exact: true })).toBeVisible();
  await expect(editRoleDialog.getByText("事件学生乙（E002）", { exact: true })).toBeVisible();
  await editRoleDialog.getByRole("button", { name: "取消", exact: true }).click();
  await expect(editRoleDialog).toHaveCount(0);

  await page.getByRole("tab", { name: "物品购置" }).click();
  await page.getByRole("button", { name: "新增物品", exact: true }).click();
  const itemDialog = page.getByRole("dialog", { name: "新增物品" });
  await itemDialog.locator("#item-name").fill("拖把");
  await itemDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(itemDialog).toHaveCount(0);
  await expect(page.locator(".el-table__body").getByText("拖把", { exact: true })).toBeVisible();

  await page.getByRole("tab", { name: "值日排班" }).click();
  await page.getByRole("button", { name: "新增排班", exact: true }).click();
  const dutyDialog = page.getByRole("dialog", { name: "新增排班" });
  await dutyDialog.locator("#duty-task").fill("黑板");
  await dutyDialog
    .locator("#duty-students")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生甲" })
    .first()
    .click();
  await dutyDialog.getByRole("heading", { name: "新增排班" }).click();
  await dutyDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(dutyDialog).toHaveCount(0);
  await expect(page.locator(".duty-matrix").getByText("黑板", { exact: true })).toBeVisible();
  const dutyEntry = page
    .locator(".duty-entry")
    .filter({ hasText: "事件学生甲" })
    .first();
  const deleteButton = dutyEntry.getByRole("button", { name: "删除", exact: true });
  const entryBeforeHover = await dutyEntry.boundingBox();
  await expect(deleteButton).toBeHidden();
  await dutyEntry.hover();
  await expect(deleteButton).toBeVisible();
  const entryAfterHover = await dutyEntry.boundingBox();
  expect(entryAfterHover!.height).toBe(entryBeforeHover!.height);
  const deleteButtonBox = await deleteButton.boundingBox();
  expect(deleteButtonBox!.width).toBeLessThanOrEqual(24);
  expect((await deleteButton.innerText()).trim()).toBe("");
  expect(deleteButtonBox!.x).toBeGreaterThan(
    entryAfterHover!.x + entryAfterHover!.width / 2,
  );
  expect(deleteButtonBox!.y).toBeLessThan(
    entryAfterHover!.y + entryAfterHover!.height / 2,
  );
  await dutyEntry.dblclick();
  const editDutyDialog = page.getByRole("dialog", { name: "编辑排班" });
  await expect(editDutyDialog).toBeVisible();
  await expect(editDutyDialog.locator("#duty-task")).toHaveValue("黑板");
  await editDutyDialog.getByRole("button", { name: "取消", exact: true }).click();
  await expect(editDutyDialog).toHaveCount(0);

  const exportWait = page.waitForEvent("download");
  await page.getByRole("button", { name: "导出值日表", exact: true }).click();
  const download = await exportWait;
  expect(download.suggestedFilename()).toContain("值日表x2");
  expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
  expect(statSync(await download.path()).size).toBeGreaterThan(1000);

  await page.getByRole("tab", { name: /^座位表/ }).click();
  await page.getByRole("button", { name: "新建座位表", exact: true }).click();
  const planPrompt = page.getByRole("dialog", { name: "新建座位表" });
  await planPrompt.locator("input").fill("2026春季座位表");
  await planPrompt.getByRole("button", { name: "创建", exact: true }).click();
  await expect(planPrompt).toHaveCount(0);
  await expect(page.locator(".seat-grid")).toBeVisible();
  await expect(page.locator(".seat-door-strip.top")).toContainText("后门");
  await expect(page.locator(".seat-door-strip.bottom")).toContainText("前门");
  await expect(page.locator(".seat-podium")).toContainText("讲台");
  await expect(page.locator(".seat-podium-row + .seat-door-tr")).toContainText("前门");
  const seatAxes = await page.locator(".seat-grid tbody .seat-axis").allInnerTexts();
  expect(seatAxes[0]).toBe("第7排");
  expect(seatAxes[6]).toBe("第1排");
  expect(seatAxes[7]).toBe("讲台旁");
  await page.locator(".seat-empty").first().click();
  const seatDialog = page.getByRole("dialog", { name: "新增座位" });
  await seatDialog
    .locator("#seat-student")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生甲" })
    .first()
    .click();
  await seatDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(seatDialog).toHaveCount(0);
  await expect(page.locator(".seat-card")).toContainText("事件学生甲");
  await page.locator('[data-seat-position="5:E"] .seat-empty').click();
  const secondSeatDialog = page.getByRole("dialog", { name: "新增座位" });
  await secondSeatDialog
    .locator("#seat-student")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: "事件学生乙" })
    .first()
    .click();
  await secondSeatDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(secondSeatDialog).toHaveCount(0);
  await expect(page.locator(".seat-card")).toHaveCount(2);
  await expect(page.locator('[data-seat-position="3:E"] .seat-card')).toContainText("事件学生甲");
  await expect(page.locator('[data-seat-position="5:E"] .seat-card')).toContainText("事件学生乙");
  await page
    .locator('[data-seat-position="3:E"] .seat-card')
    .dragTo(page.locator('[data-seat-position="5:E"] .seat-card'));
  await expect(page.locator('[data-seat-position="3:E"] .seat-card')).toContainText("事件学生乙");
  await expect(page.locator('[data-seat-position="5:E"] .seat-card')).toContainText("事件学生甲");

  await page.getByRole("tab", { name: /^宿舍床位/ }).click();
  await page.getByRole("button", { name: "新增宿舍", exact: true }).click();
  const roomDialog = page.getByRole("dialog", { name: "新增宿舍" });
  await roomDialog.locator("#room-number").fill("D508");
  await roomDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(roomDialog).toHaveCount(0);
  await expect(page.locator(".dorm-occupancy")).toContainText("0 人 / 12 床");
  await expect(page.locator(".dorm-bunk-column")).toHaveCount(2);
  await expect(page.locator(".dorm-bunk-row")).toHaveCount(12);
  const bedLabels = await page.locator(".dorm-bed-label").allInnerTexts();
  expect(bedLabels[0]).toBe("6号床（上）");
  expect(bedLabels[6]).toBe("12号床（上）");
  await page.getByRole("button", { name: "编辑宿舍安排" }).click();
  const nonresidentLeader = page.getByRole("dialog", { name: "编辑宿舍安排" });
  await nonresidentLeader.locator(".el-select").first().click();
  await page.getByRole("option", { name: /事件学生甲/ }).click();
  await nonresidentLeader.getByRole("button", { name: "保存", exact: true }).click();
  await expect(nonresidentLeader).toHaveCount(0);
  await expect(page.locator(".dorm-leaders")).toContainText("宿舍舍长：事件学生甲");
  await expect(page.locator(".dorm-occupancy")).toContainText("0 人 / 12 床");
  await expect(page.locator(".bed-card")).toHaveCount(0);
  await page.getByRole("button", { name: "D508 2号床（上） 空床" }).click();
  const bedDialog = page.getByRole("dialog", { name: "D508 · 2号床（上）" });
  await expect(bedDialog.locator(".el-form-item")).toHaveCount(1);
  await bedDialog.locator(".el-select").click();
  await page.getByRole("option", { name: /事件学生乙/ }).click();
  await bedDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(page.locator(".bed-card")).toContainText("事件学生乙");
  await page.getByRole("button", { name: "编辑宿舍安排" }).click();
  const editRoom = page.getByRole("dialog", { name: "编辑宿舍安排" });
  await editRoom.locator(".el-select").first().click();
  await page.getByRole("option", { name: /事件学生乙/ }).click();
  await editRoom.locator(".room-schedule input").first().fill("轮值");
  await editRoom.locator(".cleaning-grid input").first().fill("全体");
  await editRoom.getByRole("button", { name: "保存", exact: true }).click();
  await expect(page.locator(".dorm-leaders")).toContainText("宿舍舍长：事件学生乙");
  await expect(page.locator(".dorm-board .room-schedule")).toContainText("轮值");
  await expect(page.locator(".dorm-board .cleaning-grid")).toContainText("全体");
  await page.locator(".bed-card").click();
  await bedDialog.getByRole("button", { name: "清空选择" }).click();
  await bedDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(page.locator(".dorm-occupancy")).toContainText("0 人 / 12 床");
  await expect(page.locator(".dorm-leaders")).toContainText("宿舍舍长：待指定");
  await expect(page.locator(".dorm-board .room-schedule")).toContainText("轮值");

  await page.getByRole("tab", { name: /^课程表/ }).click();
  await page.getByRole("button", { name: "新增课程", exact: true }).click();
  const courseDialog = page.getByRole("dialog", { name: "新增课程" });
  await courseDialog
    .locator("#course-period")
    .locator("xpath=ancestor::div[contains(@class,'el-select__wrapper')]")
    .click();
  await page
    .locator(".el-select-dropdown__item:visible")
    .filter({ hasText: /^1$/ })
    .first()
    .click();
  await courseDialog.getByPlaceholder("例如 08:00").fill("08:00");
  await courseDialog.getByPlaceholder("例如 08:45").fill("08:45");
  await courseDialog.locator("#course-subject").fill("数学");
  await courseDialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(courseDialog).toHaveCount(0);
  await expect(page.locator(".course-matrix")).toContainText("数学");
  await expect(page.locator(".course-period .period-time")).toHaveText("08:00-08:45");
  await expect(page.locator(".course-entry")).not.toContainText("08:00");

  await page.getByRole("button", { name: "退出登录", exact: true }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
  const readOnlyRequests: string[] = [];
  page.on("request", request => { if (request.url().includes("/class-affairs/")) readOnlyRequests.push(request.url()); });
  await expect(page.getByRole("menuitem", { name: "班务管理" })).toBeVisible();
  await page.goto("/class-affairs");
  await expect(page.getByRole("heading", { name: "班务管理", exact: true })).toBeVisible();
  await expect(page.locator(".role-card").first()).toBeVisible();
  await expect(page.locator(".role-note")).toHaveCount(0);
  await expect(page.getByRole("tab", { name: /物品购置/ })).toHaveCount(0);
  await expect(page.getByRole("button", { name: /新增|新建|编辑|删除/ })).toHaveCount(0);
  await expect(page.locator(".role-delete")).toHaveCount(0);
  await page.locator(".role-card").first().dblclick();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  for (const [tab, button] of [
    [null, "导出班干部表"], [null, "导出值日表"],
    [/值日排班/, "导出清洁考勤"], [/座位表/, "导出座位表"],
    [/宿舍床位/, "导出 D508"], [/课程表/, "导出课程表"],
  ] as const) {
    if (tab) await page.getByRole("tab", { name: tab }).click();
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: button, exact: true }).click();
    expect((await pending).suggestedFilename()).toMatch(/\.xlsx$/);
    if (button === "导出座位表") {
      expect(await page.locator(".seat-draggable").count()).toBe(0);
      await expect(page.locator(".seat-delete")).toHaveCount(0);
    }
    if (button === "导出 D508") {
      await expect(page.locator(".dorm-bunk-row")).toHaveCount(12);
      await expect(page.locator(".bed-card, .bed-empty").first()).toBeDisabled();
    }
  }
  await expect(page.locator(".el-date-editor")).toHaveCount(0);
  expect(readOnlyRequests.some(url => url.includes("/items/"))).toBe(false);
  for (const route of ["/events", "/parent-info", "/todos"]) {
    await page.goto(route);
    await expect(page).toHaveURL(/classes$/);
  }
});

test("workbench: quiet daily overview for admin and read-only role boundary", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.clock.setFixedTime(new Date("2026-12-21T09:00:00+08:00"));
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  await page.getByRole("menuitem", { name: "工作台" }).click();
  await expect(page.getByRole("heading", { name: "早上好，老师" })).toBeVisible();
  await expect(page.locator(".wb-card-courses")).toContainText("数学");
  await expect(page.locator(".wb-card-duty")).toContainText("黑板");
  await expect(page.locator(".wb-card-duty")).toContainText("事件学生甲");
  await expect(page.locator(".wb-card-todos")).toBeVisible();
  expect(await page.locator(".wb-todo").count()).toBeLessThanOrEqual(3);

  await page.getByRole("button", { name: "退出登录", exact: true }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page
    .getByLabel("密码", { exact: true })
    .fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级列表" })).toBeVisible();
  await page.getByRole("menuitem", { name: "工作台" }).click();
  await expect(page.locator(".wb-guest")).toContainText("只读用户");
  await expect(page.locator(".wb-card-courses")).toHaveCount(0);
  await expect(page.locator(".wb-card-duty")).toHaveCount(0);
  await expect(page.locator(".wb-card-todos")).toHaveCount(0);
});

test("class affairs: a delayed previous class response cannot replace current class", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page.getByLabel("密码", { exact: true }).fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "班级管理" })).toBeVisible();
  const result = await page.request.get("/api/classes/");
  const classes = (await result.json()).results;
  const first = classes.find((item: { archived: boolean }) => !item.archived);
  const second = classes.find((item: { id: string; archived: boolean }) => !item.archived && item.id !== first.id);
  expect(second).toBeTruthy();
  await page.evaluate((id) => localStorage.setItem("teacher.class", id), first.id);
  let release!: () => void;
  const gate = new Promise<void>((resolve) => { release = resolve; });
  let arrived!: () => void;
  const waiting = new Promise<void>((resolve) => { arrived = resolve; });
  await page.route(`**/api/classes/${first.id}/class-affairs/roles/`, async (route) => {
    const response = await route.fetch();
    arrived();
    await gate;
    await route.fulfill({ response, json: { count: 1, next: null, results: [{ id: "old-role", category: "committee", role_name: "旧班延迟职务", student: null }] } });
  });
  await page.goto("/class-affairs");
  await waiting;
  await page.locator(".class-switch .el-select").click();
  await page.getByRole("option", { name: second.name, exact: true }).click();
  await expect(page.locator(".class-switch")).toContainText(second.name);
  release();
  await page.unrouteAll({ behavior: "wait" });
  await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  await expect(page.getByText("旧班延迟职务", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "班务管理" })).toBeVisible();
});

test("Excel UI: roster and parent preview, stable roundtrip, role export and class reset", async ({ page }) => {
  test.setTimeout(90_000);
  function makeExcel(headers: string[], rows: string[][]) {
    return execFileSync(resolve("../.venv/Scripts/python.exe"), ["-c", "import sys,json,io; from openpyxl import Workbook; d=json.load(sys.stdin); w=Workbook(); w.active.append(d['headers']); [w.active.append(r) for r in d['rows']]; b=io.BytesIO(); w.save(b); sys.stdout.buffer.write(b.getvalue())"], { input: JSON.stringify({ headers, rows }), env: { ...process.env, PYTHONUTF8: "1" } });
  }
  function modifyExcel(content: Buffer, python: string) {
    return execFileSync(resolve("../.venv/Scripts/python.exe"), ["-c", `import sys,io; from openpyxl import load_workbook; w=load_workbook(io.BytesIO(sys.stdin.buffer.read())); s=w.active; ${python}; b=io.BytesIO(); w.save(b); sys.stdout.buffer.write(b.getvalue())`], { input: content, env: { ...process.env, PYTHONUTF8: "1" } });
  }
  async function downloadBook() {
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: "导出 Excel", exact: true }).click();
    const path = await (await pending).path();
    expect(path).toBeTruthy();
    return readFileSync(path!);
  }
  async function upload(content: Buffer, name: string) {
    await page.getByRole("button", { name: "导入 / 回导 Excel", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: `${name}导入预览`, exact: true });
    await dialog.getByLabel("选择 Excel 文件").setInputFiles({ name: "虚构回归.xlsx", mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", buffer: content });
    await dialog.getByRole("button", { name: "预览差异", exact: true }).click();
    await expect(dialog.locator(".excel-summary")).toBeVisible();
    return dialog;
  }
  async function confirm(dialog: Locator) {
    await dialog.getByRole("button", { name: "确认导入", exact: true }).click();
    await expect(dialog.getByText("此批次已提交，再次确认不会重复写入。", { exact: true })).toBeVisible();
    await expect(dialog.getByRole("button", { name: "确认导入", exact: true })).toBeDisabled();
    await dialog.getByRole("button", { name: "关闭", exact: true }).click();
    await expect(dialog).toBeHidden();
  }
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill("admin");
  await page.getByLabel("密码", { exact: true }).fill("New-Admin-Password-592!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await page.getByRole("button", { name: "新建班级", exact: true }).click();
  await page.getByLabel("班级名称", { exact: true }).fill("Excel验证班");
  await page.getByRole("button", { name: "保存班级", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Excel验证班", level: 2 })).toBeVisible();
  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  const templateDownload = page.waitForEvent("download");
  await page.getByRole("button", { name: "下载填写模板", exact: true }).click();
  expect((await templateDownload).suggestedFilename()).toContain("填写模板");
  const original = makeExcel(["学号", "姓名", "住宿安排", "课间餐标记"], [["00071", "回导学生甲", "半走读", "是"], ["00072", "回导学生乙", "住宿", "否"]]);
  let dialog = await upload(original, "学生花名册");
  await expect(dialog.locator(".excel-summary")).toContainText("新增 2");
  await confirm(dialog);
  await expect(page.getByRole("row").filter({ hasText: "00071" })).toContainText("回导学生甲");
  const exported = await downloadBook();
  const updated = modifyExcel(exported, "s.cell(2,1,'00079'); s.cell(2,2,'回导甲改名'); a=[c.value for c in s[2]]; b=[c.value for c in s[3]]; [setattr(s.cell(2,i),'value',v) for i,v in enumerate(b,1)]; [setattr(s.cell(3,i),'value',v) for i,v in enumerate(a,1)]");
  dialog = await upload(updated, "学生花名册");
  await expect(dialog.locator(".excel-summary")).toContainText("更新 1");
  await expect(dialog.locator(".excel-summary")).toContainText("无变化 1");
  await confirm(dialog);
  await expect(page.getByRole("row").filter({ hasText: "00079" })).toContainText("回导甲改名");
  dialog = await upload(exported, "学生花名册");
  await expect(dialog.locator(".excel-summary")).toContainText("冲突 1");
  await expect(dialog.getByRole("button", { name: "确认导入", exact: true })).toBeDisabled();
  await dialog.getByRole("button", { name: "关闭", exact: true }).click();
  const classId = await page.evaluate(() => localStorage.getItem("teacher.class"));
  const roster = (await (await page.request.get(`/api/classes/${classId}/students/`)).json()).results;
  expect(roster).toHaveLength(2);
  expect(roster.find((student: { student_number: string }) => student.student_number === "00079").version).toBe(2);

  await page.getByRole("menuitem", { name: "家长信息" }).click();
  await page.getByRole("button", { name: "新建批次", exact: true }).click();
  await page.getByLabel("批次名称", { exact: true }).fill("Excel回导批次");
  await page.getByRole("button", { name: "保存批次", exact: true }).click();
  await expect(page.getByText("Excel回导批次（0 条）").first()).toBeVisible();
  dialog = await upload(makeExcel(["学号", "填表人", "父亲手机号码", "是否独生子女？"], [["00079", "虚构家长", "00123456789", "否"]]), "家长信息");
  await expect(dialog).toContainText("Excel回导批次");
  await expect(dialog.locator(".excel-summary")).toContainText("新增 1");
  await confirm(dialog);
  await expect(page.locator('.el-table[aria-label="家长信息列表"] .el-table__body')).toContainText("虚构家长");
  const parents = await downloadBook();
  const parentUpdate = modifyExcel(parents, "h=[c.value for c in s[1]]; r=next(r for r in s.iter_rows(min_row=2) if r[0].value=='00079'); r[h.index('父亲手机号码')].value='00987654321'");
  dialog = await upload(parentUpdate, "家长信息");
  await expect(dialog).toContainText("00123456789 → 00987654321");
  await confirm(dialog);
  dialog = await upload(parentUpdate, "家长信息");
  await expect(dialog.locator(".excel-summary")).toContainText("冲突 1");
  await dialog.getByRole("button", { name: "关闭", exact: true }).click();
  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  await page.getByRole("button", { name: "导入 / 回导 Excel", exact: true }).click();
  const resetDialog = page.getByRole("dialog", { name: "学生花名册导入预览", exact: true });
  await resetDialog.getByRole("button", { name: "关闭", exact: true }).click();
  await expect(resetDialog).toBeHidden();
  await page.locator(".class-switch .el-select").click();
  await page.getByRole("option").filter({ hasNotText: "Excel验证班" }).first().click();
  await page.getByRole("button", { name: "导入 / 回导 Excel", exact: true }).click();
  await expect(resetDialog.locator(".excel-summary")).toHaveCount(0);
  await expect(resetDialog.getByRole("button", { name: "确认导入", exact: true })).toBeDisabled();
  await resetDialog.getByRole("button", { name: "关闭", exact: true }).click();
  await expect(resetDialog).toBeHidden();
  await page.getByRole("button", { name: "退出登录", exact: true }).click();
  await page.getByLabel("用户名", { exact: true }).fill("user");
  await page.getByLabel("密码", { exact: true }).fill("New-User-Password-852!");
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await page.getByRole("menuitem", { name: "学生花名册" }).click();
  await expect(page.getByRole("button", { name: "导入 / 回导 Excel", exact: true })).toHaveCount(0);
  const publicContent = await downloadBook();
  const headers = execFileSync(resolve("../.venv/Scripts/python.exe"), ["-c", "import sys,io,json; from openpyxl import load_workbook; w=load_workbook(io.BytesIO(sys.stdin.buffer.read())); print(json.dumps([c.value for c in w.active[1]]))"], { input: publicContent, encoding: "utf8" });
  expect(JSON.parse(headers)).toEqual(["学号", "姓名", "住宿安排"]);
});
