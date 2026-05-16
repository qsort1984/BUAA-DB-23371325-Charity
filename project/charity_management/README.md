项目运行环境

• Python 版本: 3.9.23

• 核心依赖：
  ```txt
  django==4.1
  python-decouple==3.8
  pymysql==1.1.1
  mysqlclient==2.2.7
  ```

项目启动流程

1. 进入项目目录
   `cd /path/to/project`
   

2. 初始化数据库
   `python manage.py init_database`
   
   • 功能：创建数据表、触发器和索引

3. 生成初始数据（可选）
   `python manage.py init_basic_data`
   
   • 功能：生成模拟的初始化数据，便于开发和测试

4. 启动开发服务器
   `python manage.py runserver`
   

5. 数据库备份（可选）
   `python manage.py backup_database`


