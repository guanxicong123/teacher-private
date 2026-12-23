from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import initialize_accounts


class Command(BaseCommand):
    help = "交互式创建超级管理员与只读展示账号，仅首次可用。"

    def handle(self, *args, **options):
        admin_username = input("管理员用户名: ").strip()
        admin_password = getpass("管理员密码: ")
        if admin_password != getpass("再次输入管理员密码: "):
            raise CommandError("两次密码不同。")
        user_username = input("展示账号用户名: ").strip()
        user_password = getpass("展示账号密码: ")
        if user_password != getpass("再次输入展示账号密码: "):
            raise CommandError("两次密码不同。")
        try:
            initialize_accounts(
                admin_username, admin_password, user_username, user_password
            )
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("账号设置完成。"))
