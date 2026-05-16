# charity_app/management/commands/init_basic_data.py
from django.core.management.base import BaseCommand
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = '初始化基础测试数据：捐赠者、受助者、物资、项目'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=10,
            help='每个类型创建的数量（默认10）',
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='清除现有数据后再初始化',
        )

    def handle(self, *args, **options):
        try:
            count = options['count']
            clear_existing = options['clear']

            self.stdout.write(self.style.SUCCESS(f'开始初始化基础测试数据，每个表创建 {count} 条记录...'))

            if clear_existing:
                self.stdout.write('正在清除现有数据...')
                self.clear_existing_data()

            # 初始化四个基础表
            donor_count = self.init_donors(count)
            beneficiary_count = self.init_beneficiaries(count)
            material_count = self.init_materials(count)
            project_count = self.init_projects(count)

            self.stdout.write(self.style.SUCCESS(f'''
基础数据初始化完成！共创建：
  - {donor_count} 个捐赠者
  - {beneficiary_count} 个受助者  
  - {material_count} 个物资
  - {project_count} 个项目
            '''))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化失败: {str(e)}'))
            logger.error(f"初始化基础数据失败: {e}", exc_info=True)

    def clear_existing_data(self):
        """清除现有数据（按依赖顺序）"""
        tables = ['DonationDistribution', 'Distribution', 'Donation', 'ProjectMaterial',
                  'Project', 'Material', 'Beneficiary', 'Donor']

        with connection.cursor() as cursor:
            # 禁用外键检查
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")

            for table in tables:
                try:
                    cursor.execute(f"DELETE FROM {table}")
                    self.stdout.write(f'已清除 {table} 表数据')
                except Exception as e:
                    self.stdout.write(f'清除 {table} 表失败: {e}')

            # 重新启用外键检查
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

    def init_donors(self, count=10):
        """初始化捐赠者数据"""
        try:
            self.stdout.write(f'正在创建 {count} 个捐赠者...')

            # 捐赠者数据 - 符合表结构 (donor_name VARCHAR(50), donor_contact VARCHAR(100), is_anonymous BOOLEAN)
            donors = [
                # (姓名, 联系方式, 是否匿名)
                ('张三', '13800138001', 0),
                ('李四', '13800138002', 0),
                ('王五', '13800138003', 0),
                ('赵六', '13800138004', 0),
                ('钱七', '13800138005', 0),
                ('孙八', '13800138006', 0),
                ('周九', '13800138007', 0),
                ('吴十', '13800138008', 0),
                ('郑十一', '13800138009', 0),
                ('王十二', '13800138010', 0),
                ('匿名爱心人士', None, 1),
                ('阳光基金会', '400-123-4567', 0),
                ('爱心企业有限公司', '400-111-2222', 0),
                ('校友联合会', '021-88888888', 0),
                ('社区志愿服务队', '13000000000', 0),
            ]

            # 如果需要的数量超过预设数据，补充一些
            if count > len(donors):
                for i in range(len(donors), count):
                    name = f'捐赠者{i + 1:03d}'
                    contact = f'138{10000000 + i}'
                    donors.append((name, contact, 0))

            sql = """
                INSERT INTO Donor (donor_name, donor_contact, is_anonymous) 
                VALUES (%s, %s, %s)
            """

            inserted = 0
            with connection.cursor() as cursor:
                for i in range(min(count, len(donors))):
                    name, contact, anonymous = donors[i]
                    try:
                        cursor.execute(sql, [name, contact, anonymous])
                        inserted += 1
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f'创建捐赠者 "{name}" 失败: {str(e)}'))

            self.stdout.write(self.style.SUCCESS(f'成功创建 {inserted} 个捐赠者'))
            return inserted

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化捐赠者失败: {str(e)}'))
            return 0

    def init_beneficiaries(self, count=10):
        """初始化受助者数据"""
        try:
            self.stdout.write(f'正在创建 {count} 个受助者...')

            # 受助者数据 - 符合表结构 (beneficiary_name VARCHAR(50), beneficiary_region VARCHAR(100), difficulty_level VARCHAR(20))
            beneficiaries = []

            # 地区数据 (省份 + 城市)
            regions = [
                ('北京市', '朝阳区'),
                ('上海市', '浦东新区'),
                ('广东省', '广州市天河区'),
                ('广东省', '深圳市南山区'),
                ('浙江省', '杭州市西湖区'),
                ('四川省', '成都市锦江区'),
                ('湖北省', '武汉市武昌区'),
                ('陕西省', '西安市雁塔区'),
                ('重庆市', '渝中区'),
                ('江苏省', '南京市鼓楼区'),
                ('甘肃省', '陇南市武都区'),
                ('云南省', '昭通市昭阳区'),
                ('贵州省', '毕节市七星关区'),
                ('青海省', '玉树州玉树市'),
                ('新疆', '喀什地区喀什市'),
            ]

            # 困难程度
            difficulties = ['高', '中', '低']

            # 姓氏和名字
            surnames = ['张', '李', '王', '刘', '陈', '杨', '黄', '赵', '周', '吴']
            given_names = ['明', '强', '华', '伟', '芳', '英', '娜', '静', '建国', '小红']

            for i in range(count):
                # 生成姓名 (确保不超过50字符)
                if i < 10:  # 前10个用固定名字
                    names = [
                        '李小明', '王秀芳', '张建国', '刘婷婷', '陈伟',
                        '杨静', '黄强', '赵爱民', '周小花', '吴爱国'
                    ]
                    name = names[i] if i < len(names) else f'受助者{i + 1:03d}'
                else:
                    surname = surnames[i % len(surnames)]
                    given_name = given_names[i % len(given_names)]
                    name = f'{surname}{given_name}'

                # 选择地区 (确保不超过100字符)
                region_idx = i % len(regions)
                province, city = regions[region_idx]
                region = f'{province}{city}'
                if len(region) > 100:
                    region = region[:100]  # 截断到100字符

                # 选择困难程度 (确保不超过20字符)
                difficulty = difficulties[i % len(difficulties)]

                beneficiaries.append((name, region, difficulty))

            sql = """
                INSERT INTO Beneficiary (beneficiary_name, beneficiary_region, difficulty_level) 
                VALUES (%s, %s, %s)
            """

            inserted = 0
            with connection.cursor() as cursor:
                for name, region, difficulty in beneficiaries:
                    try:
                        cursor.execute(sql, [name, region, difficulty])
                        inserted += 1
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f'创建受助者 "{name}" 失败: {str(e)}'))

            self.stdout.write(self.style.SUCCESS(f'成功创建 {inserted} 个受助者'))
            return inserted

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化受助者失败: {str(e)}'))
            return 0

    def init_materials(self, count=10):
        """初始化物资数据"""
        try:
            self.stdout.write(f'正在创建 {count} 个物资...')

            # 物资数据 - 符合表结构 (material_name VARCHAR(100), unit VARCHAR(10))
            materials = [
                # (物资名称, 单位, 描述)
                ('大米', '公斤', '主食类，每袋25公斤'),
                ('面粉', '公斤', '主食类，每袋10公斤'),
                ('食用油', '升', '食用油，每桶5升'),
                ('纯净水', '箱', '瓶装水，每箱24瓶'),
                ('方便面', '箱', '速食食品，每箱24包'),
                ('棉被', '条', '冬季保暖，每条约2kg'),
                ('棉衣', '件', '冬季服装，各种尺码'),
                ('帐篷', '顶', '救灾帐篷，可住4-6人'),
                ('医药箱', '个', '基础医疗用品套装'),
                ('学习用品', '套', '书包、文具等学生用品'),
                ('体育器材', '套', '篮球、足球等体育用品'),
                ('电脑设备', '台', '二手电脑，用于教育'),
                ('图书', '册', '各类图书，用于图书馆'),
                ('轮椅', '辆', '残疾人辅助器具'),
                ('助听器', '个', '听力障碍辅助设备'),
            ]

            # 如果需要的数量超过预设数据，补充一些
            if count > len(materials):
                material_types = ['食品', '衣物', '日用品', '学习用品', '医疗用品', '电子设备']
                units = ['个', '件', '套', '箱', '公斤', '升', '台', '册']

                for i in range(len(materials), count):
                    material_type = material_types[i % len(material_types)]
                    unit = units[i % len(units)]
                    name = f'{material_type}{i + 1:03d}'
                    if len(name) > 100:
                        name = name[:100]  # 截断到100字符
                    materials.append((name, unit, f'{material_type}类物资'))

            sql = """
                INSERT INTO Material (material_name, unit) 
                VALUES (%s, %s)
            """

            inserted = 0
            with connection.cursor() as cursor:
                for i in range(min(count, len(materials))):
                    name, unit, _ = materials[i]
                    try:
                        cursor.execute(sql, [name, unit])
                        inserted += 1
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f'创建物资 "{name}" 失败: {str(e)}'))

            self.stdout.write(self.style.SUCCESS(f'成功创建 {inserted} 个物资'))
            return inserted

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化物资失败: {str(e)}'))
            return 0

    def init_projects(self, count=10):
        """初始化项目数据"""
        try:
            self.stdout.write(f'正在创建 {count} 个项目...')

            # 项目数据 - 符合表结构 (project_name VARCHAR(100), project_description TEXT, project_status ENUM)
            projects = [
                # (项目名称, 描述, 状态)
                ('西部助学计划', '为西部贫困地区学生提供学习用品和教育支持，帮助他们完成学业。', '未开始'),
                ('山区儿童营养改善', '改善山区儿童营养状况，提供营养餐和健康食品。', '未开始'),
                ('孤寡老人关怀', '为孤寡老人提供生活物资和医疗帮助，定期探访关怀。', '未开始'),
                ('灾区紧急救援', '为受灾地区提供紧急救援物资，包括食品、帐篷、医疗用品等。', '未开始'),
                ('残疾人就业支持', '帮助残疾人获得就业技能和机会，提供职业培训和就业指导。', '未开始'),
                ('乡村图书馆建设', '在乡村地区建设图书馆，提供图书和阅读空间。', '未开始'),
                ('冬季温暖行动', '为贫困地区提供冬季保暖物资，包括棉衣、棉被等。', '未开始'),
                ('医疗设备捐赠', '为基层医院捐赠医疗设备，提高医疗服务水平。', '未开始'),
                ('环保公益项目', '推动环境保护和可持续发展，开展环保宣传和实践活动。', '未开始'),
                ('留守儿童关爱', '关爱留守儿童，提供心理支持和教育资源，组织志愿者活动。', '未开始'),
                ('城市清洁行动', '组织志愿者进行城市清洁和垃圾分类宣传。', '未开始'),
                ('动物保护计划', '保护流浪动物，提供救助和领养服务。', '未开始'),
                ('传统文化传承', '保护和传承传统文化，开展非遗项目保护。', '未开始'),
                ('社区健康服务', '为社区居民提供健康检查和咨询服务。', '未开始'),
                ('青年创业支持', '支持青年创业，提供创业培训和资金支持。', '未开始'),
            ]

            # 状态选项
            status_options = ['未开始']

            # 如果需要的数量超过预设数据，补充一些
            if count > len(projects):
                project_types = ['助学', '扶贫', '医疗', '环保', '救灾', '养老', '助残', '儿童', '文化', '健康']

                for i in range(len(projects), count):
                    project_type = project_types[i % len(project_types)]
                    status = status_options[i % len(status_options)]
                    name = f'{project_type}公益项目{i + 1:03d}'
                    if len(name) > 100:
                        name = name[:100]  # 截断到100字符
                    description = f'这是一个{project_type}相关的公益项目，旨在帮助需要帮助的人群。'
                    projects.append((name, description, status))

            sql = """
                INSERT INTO Project (project_name, project_description, project_status) 
                VALUES (%s, %s, %s)
            """

            inserted = 0
            with connection.cursor() as cursor:
                for i in range(min(count, len(projects))):
                    name, description, status = projects[i]
                    try:
                        cursor.execute(sql, [name, description, status])
                        inserted += 1
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f'创建项目 "{name}" 失败: {str(e)}'))

            self.stdout.write(self.style.SUCCESS(f'成功创建 {inserted} 个项目'))
            return inserted

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'初始化项目失败: {str(e)}'))
            return 0