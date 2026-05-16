# charity_app/management/commands/init_database.py
from django.core.management.base import BaseCommand
from charity_app.services.database_manager import CharityDatabaseManager


class Command(BaseCommand):
    help = '初始化慈善管理系统数据库'

    def handle(self, *args, **options):
        db_manager = CharityDatabaseManager()
        success = db_manager.initialize_database()

        if success:
            self.stdout.write(
                self.style.SUCCESS('数据库初始化成功!')
            )
        else:
            self.stdout.write(
                self.style.ERROR('数据库初始化失败!')
            )