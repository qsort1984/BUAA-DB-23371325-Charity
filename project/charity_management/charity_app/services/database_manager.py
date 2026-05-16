# charity_app/services/database_manager.py
from django.db import connection, DatabaseError
import logging
import subprocess
from django.core import management
import os
import subprocess
import os
from django.conf import settings

logger = logging.getLogger(__name__)


class CharityDatabaseManager:
    @staticmethod
    def execute_sql(sql, params=None, fetch=True):
        """
        执行SQL语句的通用方法
        """
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params or [])

                if fetch and sql.strip().upper().startswith('SELECT'):
                    columns = [col[0] for col in cursor.description]
                    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
                    return results
                else:
                    connection.commit()
                    if sql.strip().upper().startswith('INSERT'):
                        return cursor.lastrowid
                    return cursor.rowcount

        except DatabaseError as e:
            logger.error(f"数据库错误: {e}, SQL: {sql}")
            connection.rollback()
            raise
        except Exception as e:
            logger.error(f"执行SQL错误: {e}")
            connection.rollback()
            raise

    def initialize_database(self):
        """
        初始化数据库结构（仅创建表和索引）
        """
        logger.info("开始初始化数据库...")

        try:
            # 按顺序执行初始化
            self.create_tables()

            self.create_indexes()

            self.create_triggers()

            logger.info("数据库初始化完成!")
            return True

        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            return False

    def create_tables(self):
        """创建所有数据表"""
        # 获取表定义
        tables = self._get_table_definitions()

        # 定义正确的表创建顺序（从基础表到依赖表）
        table_order = [
            'Donor',  # 基础表
            'Beneficiary',  # 基础表
            'Project',  # 基础表
            'Material',  # 基础表
            'ProjectMaterial',  # 依赖Project和Material
            'Donation',  # 依赖Donor, Project, Material
            'Distribution',  # 依赖Project, Beneficiary, Material
            'DonationDistribution'  # 依赖Donation和Distribution
        ]

        try:
            # 第一步：禁用外键检查
            self.execute_sql("SET FOREIGN_KEY_CHECKS = 0", fetch=False)
            logger.info("已禁用外键检查")

            # 第二步：按逆序删除所有表
            logger.info("开始删除现有表...")
            for table_name in reversed(table_order):
                try:
                    drop_sql = f"DROP TABLE IF EXISTS {table_name}"
                    self.execute_sql(drop_sql, fetch=False)
                    logger.info(f"删除表 {table_name} 成功")
                except Exception as e:
                    logger.warning(f"删除表 {table_name} 时出现警告: {e}")

            # 第三步：按顺序创建新表
            logger.info("开始创建新表...")
            for table_name in table_order:
                if table_name in tables:
                    try:
                        create_sql = tables[table_name]
                        self.execute_sql(create_sql, fetch=False)
                        logger.info(f"创建表 {table_name} 成功")
                    except Exception as e:
                        logger.error(f"创建表 {table_name} 失败: {e}")
                        raise
                else:
                    logger.error(f"表 {table_name} 的定义未找到")
                    raise KeyError(f"表 {table_name} 的定义缺失")

            # 第四步：重新启用外键检查
            self.execute_sql("SET FOREIGN_KEY_CHECKS = 1", fetch=False)
            logger.info("已重新启用外键检查")

        except Exception as e:
            logger.error(f"表操作失败: {e}")
            # 确保重新启用外键检查
            try:
                self.execute_sql("SET FOREIGN_KEY_CHECKS = 1", fetch=False)
            except:
                pass
            raise

    def _get_table_definitions(self):
        """返回所有表定义SQL"""
        return {
            'Donor': """
                CREATE TABLE Donor (
                    donor_id INT PRIMARY KEY AUTO_INCREMENT,
                    donor_name VARCHAR(50) NOT NULL,
                    donor_contact VARCHAR(100),
                    is_anonymous BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'Beneficiary': """
                CREATE TABLE Beneficiary (
                    beneficiary_id INT PRIMARY KEY AUTO_INCREMENT,
                    beneficiary_name VARCHAR(50) NOT NULL,
                    beneficiary_region VARCHAR(100) NOT NULL,
                    difficulty_level VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'Project': """
                CREATE TABLE Project (
                    project_id INT PRIMARY KEY AUTO_INCREMENT,
                    project_name VARCHAR(100) NOT NULL,
                    project_description TEXT,
                    project_status ENUM('未开始','募捐中','发放中', '已结束') DEFAULT '未开始',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'Material': """
                CREATE TABLE Material (
                    material_id INT PRIMARY KEY AUTO_INCREMENT,
                    material_name VARCHAR(100) NOT NULL,
                    unit VARCHAR(10) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """,
            'ProjectMaterial': """
                CREATE TABLE ProjectMaterial (
                    project_id INT NOT NULL,
                    material_id INT NOT NULL,
                    stock_quantity DECIMAL(10,2) DEFAULT 0,
                    target_quantity DECIMAL(10,2) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (project_id, material_id),
                    FOREIGN KEY (project_id) REFERENCES Project(project_id),
                    FOREIGN KEY (material_id) REFERENCES Material(material_id)
                )
            """,
            'Donation': """
                CREATE TABLE Donation (
                    donation_id INT PRIMARY KEY AUTO_INCREMENT,
                    donation_time DATETIME NOT NULL,
                    donor_id INT NOT NULL,
                    project_id INT NOT NULL,
                    material_id INT NOT NULL,
                    quantity DECIMAL(10,2) NOT NULL,
                    batch_number VARCHAR(50),
                    status ENUM('待发放', '部分发放', '已发放') DEFAULT '待发放',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (donor_id) REFERENCES Donor(donor_id),
                    FOREIGN KEY (project_id) REFERENCES Project(project_id),
                    FOREIGN KEY (material_id) REFERENCES Material(material_id)
                )
            """,
            'Distribution': """
                CREATE TABLE Distribution (
                    distribution_id INT PRIMARY KEY AUTO_INCREMENT,
                    distribution_time DATETIME NOT NULL,
                    project_id INT NOT NULL,
                    beneficiary_id INT NOT NULL,
                    material_id INT NOT NULL,
                    quantity DECIMAL(10,2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (project_id) REFERENCES Project(project_id),
                    FOREIGN KEY (beneficiary_id) REFERENCES Beneficiary(beneficiary_id),
                    FOREIGN KEY (material_id) REFERENCES Material(material_id)
                )
            """,
            'DonationDistribution': """
                CREATE TABLE DonationDistribution (
                    link_id INT PRIMARY KEY AUTO_INCREMENT,
                    donation_id INT NOT NULL,
                    distribution_id INT NOT NULL,
                    linked_quantity DECIMAL(10,2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (donation_id) REFERENCES Donation(donation_id),
                    FOREIGN KEY (distribution_id) REFERENCES Distribution(distribution_id)
                )
            """
        }

    def create_triggers(self):
        """创建所有触发器"""
        triggers = self._get_trigger_definitions()

        logger.info("开始创建触发器...")

        for trigger_name, sql in triggers.items():
            try:
                # 删除已存在的触发器
                try:
                    drop_sql = f"DROP TRIGGER IF EXISTS {trigger_name}"
                    self.execute_sql(drop_sql, fetch=False)
                    logger.debug(f"删除触发器 {trigger_name}")
                except Exception as e:
                    logger.debug(f"删除触发器 {trigger_name} 失败: {e}")

                # 创建触发器
                self.execute_sql(sql, fetch=False)
                logger.info(f"创建触发器 {trigger_name} 成功")
            except Exception as e:
                logger.warning(f"创建触发器 {trigger_name} 失败: {e}")

    def _get_trigger_definitions(self):
        """返回所有触发器定义"""
        return {
            'trg_auto_update_project_status': """
                            CREATE TRIGGER trg_auto_update_project_status
            AFTER UPDATE ON ProjectMaterial
            FOR EACH ROW
            BEGIN
                DECLARE project_status_current VARCHAR(20);
                DECLARE material_count INT DEFAULT 0;
                DECLARE target_met_count INT DEFAULT 0;
                DECLARE zero_stock_count INT DEFAULT 0;
            
                -- 获取项目当前状态
                SELECT project_status INTO project_status_current
                FROM Project
                WHERE project_id = NEW.project_id;
            
                -- 获取项目的物资统计
                SELECT
                    COUNT(*),
                    SUM(CASE WHEN stock_quantity >= target_quantity AND target_quantity > 0 THEN 1 ELSE 0 END),
                    SUM(CASE WHEN stock_quantity = 0 THEN 1 ELSE 0 END)
                INTO material_count, target_met_count, zero_stock_count
                FROM ProjectMaterial
                WHERE project_id = NEW.project_id;
            
                -- 条件检查：确保项目有物资记录
                -- 如果 material_count = 0，直接返回，不做任何操作
                IF material_count > 0 THEN
                    -- 条件1：从募捐中切换到发放中（所有物资达到目标）
                    IF project_status_current = '募捐中' AND target_met_count = material_count THEN
                        UPDATE Project
                        SET project_status = '发放中'
                        WHERE project_id = NEW.project_id;
            
                    -- 条件2：从发放中切换到已结束（所有物资库存为0）
                    ELSEIF project_status_current = '发放中' AND zero_stock_count = material_count THEN
                        UPDATE Project
                        SET project_status = '已结束'
                        WHERE project_id = NEW.project_id;
                    END IF;
                END IF;
            END;
                
            """
        }
    def create_indexes(self):
        """创建所有索引"""
        indexes = self._get_index_definitions()

        for index_name, sql in indexes.items():
            try:
                # 删除已存在的索引（如果存在）
                try:
                    # 提取表名
                    table_name = sql.split(' ON ')[1].split('(')[0].strip()
                    drop_sql = f"DROP INDEX {index_name} ON {table_name}"
                    self.execute_sql(drop_sql, fetch=False)
                except Exception as e:
                    logger.debug(f"删除索引 {index_name} 失败（可能不存在）: {e}")

                # 创建索引
                self.execute_sql(sql, fetch=False)
                logger.info(f"创建索引 {index_name} 成功")
            except Exception as e:
                logger.warning(f"创建索引 {index_name} 失败: {e}")
                # 索引创建失败不影响主要功能，继续执行

    def _get_index_definitions(self):
        """返回所有索引定义"""
        return {
            'idx_donation_time': "CREATE INDEX idx_donation_time ON Donation(donation_time)",
            'idx_donation_status': "CREATE INDEX idx_donation_status ON Donation(status)",
            'idx_donation_project_material': "CREATE INDEX idx_donation_project_material ON Donation(project_id, material_id)",
            'idx_donation_batch': "CREATE INDEX idx_donation_batch ON Donation(batch_number)",
            'idx_distribution_time': "CREATE INDEX idx_distribution_time ON Distribution(distribution_time)",
            'idx_distribution_project_material': "CREATE INDEX idx_distribution_project_material ON Distribution(project_id, material_id)",
            'idx_donation_distribution_donation': "CREATE INDEX idx_donation_distribution_donation ON DonationDistribution(donation_id)",
            'idx_donation_distribution_distribution': "CREATE INDEX idx_donation_distribution_distribution ON DonationDistribution(distribution_id)",
            'idx_project_material_stock': "CREATE INDEX idx_project_material_stock ON ProjectMaterial(stock_quantity)",
            'idx_donor_name': "CREATE INDEX idx_donor_name ON Donor(donor_name)",
            'idx_beneficiary_region': "CREATE INDEX idx_beneficiary_region ON Beneficiary(beneficiary_region)",
            'idx_project_status': "CREATE INDEX idx_project_status ON Project(project_status)",
            'idx_material_name': "CREATE INDEX idx_material_name ON Material(material_name)"
        }





    def get_database_info(self):
        """获取数据库信息"""
        try:
            # 获取表信息
            tables_sql = """
                SELECT TABLE_NAME, TABLE_ROWS, CREATE_TIME, UPDATE_TIME 
                FROM INFORMATION_SCHEMA.TABLES 
                WHERE TABLE_SCHEMA = DATABASE()
            """
            tables = self.execute_sql(tables_sql)

            # 获取数据库大小
            size_sql = """
                SELECT 
                    ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) as size_mb
                FROM information_schema.TABLES 
                WHERE table_schema = DATABASE()
            """
            size_info = self.execute_sql(size_sql)

            return {
                'tables': tables,
                'database_size_mb': size_info[0]['size_mb'] if size_info else 0,
                'table_count': len(tables)
            }

        except Exception as e:
            logger.error(f"获取数据库信息失败: {e}")
            return {}

    def health_check(self):
        """数据库健康检查"""
        try:
            # 测试连接
            self.execute_sql("SELECT 1 as health_check")

            # 检查关键表是否存在
            critical_tables = ['Donor', 'Beneficiary', 'Project', 'Material', 'Donation', 'Distribution']
            for table in critical_tables:
                self.execute_sql(f"SELECT 1 FROM {table} LIMIT 1")

            return {
                'status': 'healthy',
                'message': '数据库连接正常，关键表存在'
            }

        except Exception as e:
            return {
                'status': 'unhealthy',
                'message': f'数据库健康检查失败: {str(e)}'
            }