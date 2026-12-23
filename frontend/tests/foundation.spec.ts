import { expect, test } from "@playwright/test";

test("default login, class lifecycle, password changes and read-only account", async ({
  page,
}) => {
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
